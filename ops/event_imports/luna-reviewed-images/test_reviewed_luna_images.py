import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from apps.events.models import Event
from apps.harvesting.models import Record, Revision, Run, Source
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

SPEC = importlib.util.spec_from_file_location(
    'reviewed_image_correction',
    Path(__file__).with_name('apply_reviewed_luna_images.py'),
)
correction = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(correction)
DATA_PATH = Path(__file__).with_name('luna-reviewed-images.sanitized.json')
CHECKSUM = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()
DATA = correction.load_batch(DATA_PATH, CHECKSUM)[0]


@override_settings(DEBUG=True, FRONTEND_ORIGIN=correction.ORIGIN)
class ReviewedImageCorrectionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.actor = get_user_model().objects.create_user(
            username='image-fixture-editor',
            email='image-fixture-editor@example.org',
            is_staff=True,
            is_superuser=True,
        )
        cls.denied = get_user_model().objects.create_user(
            username='image-fixture-denied',
            email='image-fixture-denied@example.org',
            is_staff=True,
        )
        cls.source = Source.objects.create(
            slug='luna-image-fixture',
            name='DEMO fuente para prueba aislada',
            base_url=correction.SOURCE_ORIGIN,
            allowed_formats=['jsonld'],
            authorization='DEMO autorización sintética para prueba temporal.',
        )
        run = Run.objects.create(
            source=cls.source,
            actor=cls.actor,
            format='jsonld',
            file_sha256='a' * 64,
            configuration_version=1,
            total=6,
            created=6,
        )
        for index, row in enumerate(DATA['images']):
            event = Event.objects.create(
                title='DEMO imagen fixture ' + str(index),
                summary='DEMO prueba aislada',
                description='DEMO descripción sintética para una prueba temporal.',
                created_by=cls.actor,
                starts_at=timezone.now(),
                time_zone='UTC',
                source_url=row['source_url'],
                external_organizer_name='DEMO organizador',
                attendance_mode=Event.ATTENDANCE_ONLINE,
                online_url='https://luna.alf4.org/',
                publication_status=Event.PUBLICATION_PUBLISHED,
            )
            external = row['external_id']
            if index % 2:
                external = external.removeprefix('urn:uuid:')
            record = Record.objects.create(
                source=cls.source,
                event=event,
                canonical_id=event.pk,
                external_id=external,
                latest_revision=1,
            )
            Revision.objects.create(
                record=record,
                run=run,
                number=1,
                action='upsert',
                state='accepted',
                configuration_version=1,
                payload={'fixture': 'DEMO'},
                payload_sha256='a' * 64,
            )

    def apply(self, *, actor=None, apply=False):
        # Functional behavior uses the isolated SQLite TestCase; database guards are
        # tested separately and never weakened in the delivered script.
        with (
            patch.object(correction, 'guard_settings'),
            patch.object(correction, 'guard_connected_database'),
        ):
            return correction.correct_images(
                DATA,
                CHECKSUM,
                actor_username=(actor or self.actor).username,
                source_slug=self.source.slug,
                apply=apply,
            )

    def test_target_guards_reject_production_sqlite_wrong_origin_host_or_port(self):
        correction.validate_target(
            'django.db.backends.postgresql',
            'radar_community_test',
            'https://test.radarcultural.mx',
            '127.0.0.1',
            '55433',
        )
        accepted = (
            'django.db.backends.postgresql',
            'radar_community_test',
            'https://test.radarcultural.mx',
            '127.0.0.1',
            '55433',
        )
        for index, invalid in (
            (0, 'django.db.backends.sqlite3'),
            (1, 'radar_community_prod'),
            (2, 'https://radarcultural.mx'),
            (3, 'remote.example.org'),
            (4, '5432'),
        ):
            values = list(accepted)
            values[index] = invalid
            with self.subTest(index=index), self.assertRaises(correction.CorrectionError):
                correction.validate_target(*values)

    def test_real_guard_rejects_sqlite_before_any_database_query(self):
        with CaptureQueriesContext(connection) as queries:
            with self.assertRaises(correction.CorrectionError):
                correction.correct_images(
                    DATA,
                    CHECKSUM,
                    actor_username=self.actor.username,
                    source_slug=self.source.slug,
                )
        self.assertEqual(len(queries), 0)

    def test_dry_run_rolls_back_images_timestamps_and_admin_audit(self):
        before = list(Event.objects.order_by('pk').values())
        counts = correction.table_counts()
        report = self.apply()
        self.assertEqual(report['mode'], 'dry_run_rolled_back')
        self.assertEqual(report['changed'], 6)
        self.assertEqual(list(Event.objects.order_by('pk').values()), before)
        self.assertEqual(correction.table_counts(), counts)
        self.assertEqual(LogEntry.objects.count(), 0)

    def test_apply_updates_only_reviewed_images_audits_and_is_idempotent(self):
        ids = list(Event.objects.order_by('pk').values_list('pk', flat=True))
        protected = correction.protected_snapshot(set(ids), self.source)
        report = self.apply(apply=True)
        self.assertEqual(report['changed'], 6)
        self.assertEqual(LogEntry.objects.count(), 6)
        self.assertEqual(correction.protected_snapshot(set(ids), self.source), protected)
        before_repeat = list(Event.objects.order_by('pk').values())
        second = self.apply(apply=True)
        self.assertEqual((second['changed'], second['skipped']), (0, 6))
        self.assertEqual(LogEntry.objects.count(), 6)
        self.assertEqual(list(Event.objects.order_by('pk').values()), before_repeat)
        for row in DATA['images']:
            event = Event.objects.get(source_url=row['source_url'])
            for field in correction.IMAGE_FIELDS:
                self.assertEqual(getattr(event, field), row[field])
        self.assertEqual(Event.objects.count(), 6)
        self.assertEqual(Source.objects.count(), 1)
        self.assertEqual(Record.objects.count(), 6)
        self.assertEqual(Revision.objects.count(), 6)

    def test_different_existing_image_aborts_all_and_never_overwrites(self):
        event = Event.objects.first()
        event.image_url = 'https://luna.alf4.org/media/events/images/999999.jpg'
        event.save(update_fields=('image_url',))
        before = list(Event.objects.order_by('pk').values())
        with self.assertRaises(correction.CorrectionError):
            self.apply(apply=True)
        self.assertEqual(list(Event.objects.order_by('pk').values()), before)
        self.assertEqual(LogEntry.objects.count(), 0)

    def test_original_external_identifier_cannot_be_remapped(self):
        record = Record.objects.first()
        record.external_id = 'urn:uuid:' + str(uuid4())
        record.save(update_fields=('external_id',))
        with self.assertRaises(correction.CorrectionError):
            self.apply(apply=True)
        self.assertFalse(Event.objects.exclude(image_url='').exists())
        self.assertEqual(LogEntry.objects.count(), 0)

    def test_active_staff_without_change_event_permission_is_denied(self):
        with self.assertRaises(correction.CorrectionError):
            self.apply(actor=self.denied, apply=True)
        self.assertFalse(Event.objects.exclude(image_url='').exists())

    def test_inactive_editor_is_denied(self):
        self.actor.is_active = False
        self.actor.save(update_fields=('is_active',))
        with self.assertRaises(correction.CorrectionError):
            self.apply(apply=True)

    def test_wrong_source_and_nonpublic_event_are_not_updated(self):
        self.source.base_url = 'https://other.example.org/'
        self.source.save(update_fields=('base_url',))
        with self.assertRaises(correction.CorrectionError):
            self.apply(apply=True)
        self.source.base_url = correction.SOURCE_ORIGIN
        self.source.save(update_fields=('base_url',))
        event = Event.objects.first()
        event.visibility_status = Event.VISIBILITY_HIDDEN
        event.save(update_fields=('visibility_status',))
        with self.assertRaises(Event.DoesNotExist):
            self.apply(apply=True)
        self.assertFalse(Event.objects.exclude(image_url='').exists())
        self.assertEqual(LogEntry.objects.count(), 0)

    def test_dataset_checksum_and_six_original_pairs_are_required(self):
        with self.assertRaises(correction.CorrectionError):
            correction.load_batch(DATA_PATH, '0' * 64)
        raw = json.loads(Path('/tmp/radar-image-review/luna-reviewed-images.json').read_text())
        altered = copy.deepcopy(raw)
        altered[0]['external_id'] = 'urn:uuid:' + str(uuid4())
        with self.assertRaises(correction.CorrectionError):
            correction.sanitize_reviews(altered)
        altered = copy.deepcopy(raw)
        altered[0]['image']['license'] = 'all-rights-reserved'
        with self.assertRaises(correction.CorrectionError):
            correction.sanitize_reviews(altered)

    def test_invalid_image_evidence_falls_back_to_canonical_source(self):
        raw = json.loads(Path('/tmp/radar-image-review/luna-reviewed-images.json').read_text())
        raw[0]['image']['url'] = 'http://localhost/private'
        output = correction.sanitize_reviews(raw)
        entry = next(row for row in output['images'] if row['source_url'] == raw[0]['source_url'])
        self.assertEqual(entry['image_source_url'], entry['source_url'])

    def test_cli_defaults_to_dry_run_and_never_creates_a_migration(self):
        arguments = [
            'apply_reviewed_luna_images.py',
            '--backend-root',
            str(Path.cwd() / 'backend'),
            '--images',
            str(DATA_PATH),
            '--expected-sha256',
            CHECKSUM,
            '--source-slug',
            self.source.slug,
            '--actor',
            self.actor.username,
        ]
        with (
            patch('sys.argv', arguments),
            patch.object(correction, 'correct_images', return_value={'ok': True}) as writer,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(correction.main(), 0)
        self.assertIs(writer.call_args.kwargs['apply'], False)

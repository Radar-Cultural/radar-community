import copy
import hashlib
import io
import json
import os
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.catalog.models import Place
from apps.events.models import Event

from .documents import bounded_json, digest, read_local_file
from .models import Record, Revision, Run, Source
from .services import HarvestConflict, collect, configure_source, review


@override_settings(HARVESTING_ENABLED=True)
class HarvestingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = get_user_model().objects.create_user(
            'harvest-editor', 'harvest-editor@example.org', is_staff=True, is_superuser=True
        )
        cls.other = get_user_model().objects.create_user(
            'harvest-other', 'harvest-other@example.org', is_staff=True
        )
        cls.rights = {
            'facts': {'id': 'CC0-1.0', 'evidence': 'https://culture.example.org/rights'},
            'description': {'id': 'CC0-1.0', 'evidence': 'https://culture.example.org/rights'},
        }
        cls.source = configure_source(
            actor=cls.editor,
            slug='cultural-test',
            name='Fuente ficticia para pruebas aisladas',
            base_url='https://culture.example.org/',
            formats=['jsonld', 'microdata', 'luna-v1'],
            rights=cls.rights,
            authorization='Autorización ficticia para pruebas aisladas únicamente.',
            time_zone='Europe/Paris',
            apply=True,
        )

    def event(self, suffix='one', **overrides):
        data = {
            '@context': 'https://schema.org',
            '@type': 'Event',
            '@id': 'https://culture.example.org/events/' + suffix,
            'url': 'https://culture.example.org/events/' + suffix,
            'name': 'DEMO prueba aislada ' + suffix,
            'description': 'Descripción ficticia para validar el recolector en una base temporal.',
            'startDate': '2030-06-10T18:00:00+02:00',
            'endDate': '2030-06-10T20:00:00+02:00',
            'eventAttendanceMode': 'https://schema.org/OnlineEventAttendanceMode',
            'organizer': {'@type': 'Organization', 'name': 'Organizador ficticio de prueba'},
            'location': {'@type': 'VirtualLocation', 'url': 'https://culture.example.org/live'},
            'isAccessibleForFree': True,
        }
        data.update(overrides)
        return data

    def collect(self, value, format='jsonld', apply=True, actor=None):
        content = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        return collect(
            actor=actor or self.editor,
            source_slug=self.source.slug,
            format=format,
            content=content,
            file_sha256=hashlib.sha256(content.encode()).hexdigest(),
            apply=apply,
        )

    def revision(self, value=None, **kwargs):
        report = self.collect(value or self.event(), **kwargs)
        return Revision.objects.get(pk=report['revisions'][0]['id'])

    def accept(self, proposal):
        return review(
            actor=self.editor,
            revision_id=proposal.pk,
            accept=True,
            reason='Fuente y derechos revisados en prueba aislada.',
        )

    def luna(self, node=None, *, identifier=None, revision=1, withdrawn=False):
        node = node or self.event()
        identifier = identifier or str(uuid4())
        item = {
            'source_id': identifier,
            'source_revision': revision,
            'status': 'withdrawn' if withdrawn else 'published',
            'updated_at': '2030-06-01T10:00:00Z',
            'time_zone': 'Europe/Paris',
        }
        if not withdrawn:
            item.update(
                event=node,
                content_sha256=digest(node),
                source_url=node['url'],
                verification_url='https://other.example.org/official',
                licenses={
                    'facts': {
                        'id': 'CC0-1.0',
                        'url': 'https://creativecommons.org/publicdomain/zero/1.0/',
                    },
                    'description': {
                        'id': 'CC0-1.0',
                        'url': 'https://creativecommons.org/publicdomain/zero/1.0/',
                    },
                    'image': None,
                },
                omitted_fields=['image'],
            )
        return {
            'version': 1,
            'source': {'id': 'luna', 'url': self.source.base_url, 'name': 'Luna'},
            'snapshot_revision': revision,
            'items': [item],
            'next': None,
        }

    def test_jsonld_dry_run_idempotent_review_and_public_surfaces(self):
        report = self.collect(self.event(), apply=False)
        self.assertEqual(report['created'], 1)
        self.assertFalse(Run.objects.exists())
        self.assertFalse(Record.objects.exists())
        proposal = self.revision()
        self.assertEqual(proposal.state, 'pending_review', proposal.errors)
        self.assertFalse(Event.objects.exists())
        duplicate = self.collect(self.event())
        self.assertEqual(duplicate['unchanged'], 1)
        self.assertEqual(Revision.objects.count(), 1)
        self.accept(proposal)
        event = Event.objects.public().get()
        self.assertEqual(event.pk, proposal.record.canonical_id)
        self.assertEqual(event.description_license, Event.DESCRIPTION_CC0)
        self.assertEqual(event.acceptances.count(), 1)
        for path in (
            f'/api/v1/events/{event.slug}/',
            f'/eventos/{event.slug}/',
            f'/api/v1/events/{event.slug}/schema/',
            f'/api/v1/events/{event.slug}/calendar.ics',
        ):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        # A later source update only changes the catalogue after another human decision.
        changed = self.event(
            name='DEMO función reprogramada',
            startDate='2030-06-11T18:00:00+02:00',
            endDate='2030-06-11T20:00:00+02:00',
            eventStatus='https://schema.org/EventRescheduled',
        )
        amendment = self.revision(changed)
        event.refresh_from_db()
        self.assertNotEqual(event.title, changed['name'])
        self.accept(amendment)
        event.refresh_from_db()
        self.assertEqual(event.title, changed['name'])
        self.assertEqual(event.date_changes.count(), 1)
        schema = self.client.get(f'/api/v1/events/{event.slug}/schema/').json()
        self.assertTrue(schema['previousStartDate'])
        self.assertEqual(Event.objects.count(), 1)

    def test_verified_source_publisher_preserves_real_organizer(self):
        from apps.accounts.models import OrganizationProfile

        publisher = OrganizationProfile.objects.create(
            official_name='DEMO publicadora de prueba',
            contact_email='publisher@example.test',
            website=self.source.base_url,
            is_verified=True,
        )
        self.source = configure_source(
            actor=self.editor,
            slug=self.source.slug,
            name=self.source.name,
            base_url=self.source.base_url,
            formats=self.source.allowed_formats,
            rights=self.rights,
            authorization=self.source.authorization,
            time_zone=self.source.time_zone,
            publisher=publisher,
            apply=True,
        )
        self.accept(self.revision())
        event = Event.objects.public().get()
        self.assertEqual(event.publisher_id, publisher.pk)
        self.assertEqual(event.external_organizer_name, 'Organizador ficticio de prueba')
        self.assertIsNone(event.organizer_id)
        publisher.is_verified = False
        publisher.save()
        proposal = self.revision(self.event(name='DEMO nueva revisión'))
        with self.assertRaises(PermissionDenied):
            self.accept(proposal)

    def test_urn_and_luna_receipt_reuse_the_same_canonical_event(self):
        identifier = str(uuid4())
        node = self.event(**{'@id': 'urn:uuid:' + identifier})
        original = self.revision(node)
        self.accept(original)
        canonical = original.record.canonical_id
        receipt = self.luna(node, identifier=identifier)
        self.accept(self.revision(receipt, format='luna-v1'))
        self.assertEqual(Record.objects.count(), 1)
        self.assertEqual(Event.objects.count(), 1)
        self.assertEqual(Event.objects.get().pk, canonical)
        self.assertEqual(self.collect(receipt, format='luna-v1')['unchanged'], 1)

    def test_luna_revision_checksum_retry_and_explicit_withdrawal(self):
        identifier = str(uuid4())
        document = self.luna(identifier=identifier)
        proposal = self.revision(document, format='luna-v1')
        self.accept(proposal)
        event = Event.objects.public().get()
        self.assertEqual(self.collect(document, format='luna-v1')['unchanged'], 1)
        tampered = copy.deepcopy(document)
        tampered['items'][0]['event']['name'] = 'Cambio sin nuevo hash'
        with self.assertRaises(ValidationError):
            self.collect(tampered, format='luna-v1')
        conflict = self.luna(
            self.event(name='Otra descripción del mismo ID'), identifier=identifier
        )
        with self.assertRaises(HarvestConflict):
            self.collect(conflict, format='luna-v1')
        empty_page = dict(document, items=[])
        self.collect(empty_page, format='luna-v1')
        self.assertTrue(Event.objects.public().exists())
        withdrawal = self.revision(
            self.luna(identifier=identifier, revision=2, withdrawn=True), format='luna-v1'
        )
        self.assertTrue(Event.objects.public().exists())
        self.accept(withdrawal)
        self.assertFalse(Event.objects.public().exists())
        event.refresh_from_db()
        self.assertEqual(event.pk, proposal.record.canonical_id)
        for path in (f'/eventos/{event.slug}/', f'/api/v1/events/{event.slug}/schema/'):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertNotContains(self.client.get('/api/v1/widgets/preview/'), event.title)
        self.assertEqual(Record.objects.count(), 1)

    def test_microdata_real_markup_ignores_scripts_and_fetches_nothing(self):
        markup = """<!doctype html><html><body>
        <article itemscope itemtype="https://schema.org/Event" itemid="https://culture.example.org/e/one">
        <h1 itemprop="name">DEMO función HTML</h1><a itemprop="url" href="/e/one">Ficha</a>
        <p itemprop="description">Descripción ficticia de prueba aislada.</p>
        <time itemprop="startDate" datetime="2030-06-10T18:00:00+02:00">18 horas</time>
        <link itemprop="eventAttendanceMode" href="https://schema.org/OnlineEventAttendanceMode">
        <meta itemprop="isAccessibleForFree" content="true">
        <div itemprop="organizer" itemscope itemtype="https://schema.org/Organization">
        <span itemprop="name">Organizador de prueba</span></div>
        <div itemprop="location" itemscope itemtype="https://schema.org/VirtualLocation">
        <a itemprop="url" href="https://culture.example.org/live">Directo</a></div>
        <script>fetch('http://127.0.0.1/private')</script></article></body></html>"""
        with (
            patch('socket.getaddrinfo', side_effect=AssertionError('No DNS allowed')),
            patch('urllib.request.urlopen', side_effect=AssertionError('No network allowed')),
        ):
            proposal = self.revision(markup, format='microdata')
        self.assertEqual(proposal.state, 'pending_review', proposal.errors)
        self.accept(proposal)
        self.assertEqual(Event.objects.public().get().title, 'DEMO función HTML')
        self.assertNotIn('127.0.0.1', json.dumps(proposal.payload))
        with self.assertRaises(ValidationError):
            self.collect(
                markup.replace('<h1 ', '<h1 itemref="http://127.0.0.1/private" '),
                format='microdata',
            )

    def test_graph_festival_functions_and_datafeed_keep_parent_identity(self):
        festival = self.event('festival', **{'@type': 'Festival'})
        function = self.event('function')
        festival['subEvent'] = [function]
        report = self.collect({'@context': 'https://schema.org', '@graph': [festival]})
        self.assertEqual(report['created'], 2)
        parent = Revision.objects.get(record__external_id=festival['@id'])
        child = Revision.objects.get(record__external_id=function['@id'])
        with self.assertRaises(HarvestConflict):
            self.accept(child)
        self.accept(parent)
        self.accept(child)
        self.assertEqual(
            Event.objects.get(pk=child.record.canonical_id).parent_id, parent.record.canonical_id
        )
        feed = {
            '@context': {
                '@vocab': 'https://schema.org/',
                'hydra': 'http://www.w3.org/ns/hydra/core#',
            },
            '@type': 'DataFeed',
            'dataFeedElement': [{'@type': 'DataFeedItem', 'item': self.event('two')}],
            'hydra:view': {'hydra:next': 'https://culture.example.org/export?page=2'},
        }
        self.assertEqual(self.collect(feed)['created'], 1)
        feed['hydra:view']['hydra:next'] = 'http://169.254.169.254/latest/meta-data'
        with self.assertRaises(ValidationError):
            self.collect(feed)

    def test_unknown_rights_and_omitted_luna_description_stay_private(self):
        self.source.rights = {}
        self.source.save(update_fields=('rights',))
        proposal = self.revision()
        self.assertEqual(proposal.state, 'quarantined')
        with self.assertRaises(ValidationError):
            self.accept(proposal)
        self.assertFalse(Event.objects.exists())
        document = self.luna()
        document['items'][0]['licenses']['description'] = None
        document['items'][0]['event'].pop('description')
        document['items'][0]['content_sha256'] = digest(document['items'][0]['event'])
        proposal = self.revision(document, format='luna-v1')
        self.assertEqual(proposal.state, 'quarantined')
        self.assertTrue(any('description' in error for error in proposal.errors))
        self.assertFalse(Event.objects.exists())

    def test_permitted_text_never_claims_cc0_and_unknown_media_is_omitted(self):
        self.source.rights['description']['id'] = 'permission-recorded'
        self.source.save(update_fields=('rights',))
        node = self.event(
            image={'@type': 'ImageObject', 'contentUrl': 'https://culture.example.org/image.jpg'}
        )
        proposal = self.revision(node)
        self.assertEqual(proposal.state, 'pending_review', proposal.errors)
        self.assertTrue(any('image' in warning for warning in proposal.warnings))
        self.accept(proposal)
        event = Event.objects.public().get()
        schema = self.client.get(f'/api/v1/events/{event.slug}/schema/').json()
        self.assertNotIn('image', schema)
        self.assertNotIn('license', schema['subjectOf'][1])
        self.assertEqual(event.description_license, Event.DESCRIPTION_PERMISSION)

    def test_local_files_reject_symlink_fifo_size_invalid_utf8_and_deep_json(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as directory:
            path = os.path.join(directory, 'source.json')
            with open(path, 'w') as stream:
                stream.write(json.dumps(self.event()))
            _content, checksum = read_local_file(path)
            self.assertEqual(len(checksum), 64)
            link = os.path.join(directory, 'link')
            os.symlink(path, link)
            with self.assertRaises(ValidationError):
                read_local_file(link)
            fifo = os.path.join(directory, 'fifo')
            os.mkfifo(fifo)
            with self.assertRaises(ValidationError):
                read_local_file(fifo)
            with open(path, 'wb') as stream:
                stream.write(b'x' * (2 * 1024 * 1024 + 1))
            with self.assertRaises(ValidationError):
                read_local_file(path)
            with open(path, 'wb') as stream:
                stream.write(b'\xff')
            with self.assertRaises(ValidationError):
                read_local_file(path)
        for value in ('{"name":1,"name":2}', '[' * 40 + '0' + ']' * 40, '{"bad":NaN}'):
            with self.assertRaises(ValidationError):
                bounded_json(value)

    def test_abuse_missing_zone_offsets_private_urls_and_controls_quarantine(self):
        for index, change in enumerate(
            (
                {'name': '<script>alert(1)</script>'},
                {'description': 'token ghp_' + 'A' * 30},
                {'name': 'nombre\x00oculto'},
                {'startDate': '2030-06-10T18:00:00'},
                {
                    'eventSchedule': {'scheduleTimezone': 'Europe/Paris'},
                    'startDate': '2030-06-10T18:00:00-06:00',
                },
                {'location': {'@type': 'VirtualLocation', 'url': 'http://127.0.0.1/internal'}},
                {'isAccessibleForFree': 'false'},
            )
        ):
            with self.subTest(change=change):
                proposal = self.revision(self.event(str(index), **change))
                self.assertEqual(proposal.state, 'quarantined', proposal.errors)
        self.assertFalse(Event.objects.exists())
        self.assertNotIn(
            'ghp_', json.dumps(list(Revision.objects.values_list('payload', flat=True)))
        )

    def test_permissions_disabled_flag_and_reject_remain_enforced(self):
        with self.assertRaises(PermissionDenied):
            self.collect(self.event(), actor=self.other)
        proposal = self.revision()
        with self.assertRaises(PermissionDenied):
            review(
                actor=self.other, revision_id=proposal.pk, accept=True, reason='Revisión probada'
            )
        self.other.user_permissions.add(
            Permission.objects.get(codename='review_revision', content_type__app_label='harvesting')
        )
        with self.assertRaises(PermissionDenied):
            review(
                actor=self.other, revision_id=proposal.pk, accept=True, reason='Revisión probada'
            )
        with override_settings(HARVESTING_ENABLED=False):
            self.assertEqual(self.collect(self.event('dry'), apply=False)['created'], 1)
            with self.assertRaises(PermissionDenied):
                self.collect(self.event('closed'))
            with self.assertRaises(PermissionDenied):
                self.accept(proposal)
            review(
                actor=self.editor,
                revision_id=proposal.pk,
                accept=False,
                reason='Rechazo documentado.',
            )
        self.editor.is_active = False
        self.editor.save(update_fields=('is_active',))
        with self.assertRaises(PermissionDenied):
            self.collect(self.event('inactive'))

    def test_editorial_conflict_pending_version_source_revocation_and_moderation(self):
        proposal = self.revision()
        with self.assertRaises(HarvestConflict):
            self.collect(self.event(name='Una revisión todavía pendiente'))
        self.accept(proposal)
        amendment = self.revision(self.event(name='Enmienda de la fuente'))
        event = Event.objects.get()
        event.summary = 'Resumen corregido por otro editor.'
        event.save()
        with self.assertRaises(HarvestConflict):
            self.accept(amendment)
        event.refresh_from_db()
        self.assertNotEqual(event.title, 'Enmienda de la fuente')
        review(
            actor=self.editor,
            revision_id=amendment.pk,
            accept=False,
            reason='Conflicto documentado.',
        )
        amendment = self.revision(self.event(name='Nueva enmienda completa'))
        event.visibility_status = Event.VISIBILITY_REMOVED
        event.save()
        with self.assertRaises((HarvestConflict, PermissionDenied)):
            self.accept(amendment)
        self.source.is_active = False
        self.source.save(update_fields=('is_active',))
        with self.assertRaises(PermissionDenied):
            self.collect(self.event('no'))

    def test_source_isolation_reconfiguration_and_atomic_failure(self):
        plan = configure_source(
            actor=self.editor,
            slug='plan-only',
            name='Otra fuente de prueba',
            base_url='https://other.example.org/',
            formats=['jsonld'],
            rights={},
            authorization='Autorización ficticia de prueba local.',
        )
        self.assertFalse(Source.objects.filter(slug=plan.slug).exists())
        with self.assertRaises(ValidationError):
            self.collect(
                [self.event(), self.event('other', **{'@id': 'https://evil.example.org/id'})]
            )
        self.assertFalse(Record.objects.exists())
        self.assertFalse(Run.objects.exists())
        proposal = self.revision()
        configure_source(
            actor=self.editor,
            slug=self.source.slug,
            name=self.source.name,
            base_url=self.source.base_url,
            formats=['jsonld'],
            rights=self.rights,
            authorization=self.source.authorization,
            apply=True,
        )
        with self.assertRaises(HarvestConflict):
            self.accept(proposal)

    def test_hundred_records_are_bounded_private_and_limited(self):
        with CaptureQueriesContext(connection) as queries:
            report = self.collect([self.event(str(index)) for index in range(100)])
        self.assertEqual(report['created'], 100)
        self.assertEqual(Revision.objects.count(), 100)
        self.assertEqual(Event.objects.count(), 0)
        # Prevent unbounded per-event scans while leaving room for DB-specific transactions.
        self.assertLess(len(queries), 1500)
        with self.assertRaises(ValidationError):
            self.collect([self.event('overflow' + str(index)) for index in range(101)])
        with self.assertRaises(ValidationError):
            self.collect(self.event('dailyquota'))
        self.assertEqual(Record.objects.count(), 100)

    def test_physical_venue_reused_and_multitier_offers_preserved(self):
        location = {
            '@type': 'Place',
            'name': 'DEMO sala de pruebas',
            'address': {
                'streetAddress': 'Calle de pruebas 1',
                'addressLocality': 'París',
                'addressCountry': 'FR',
            },
            'geo': {'latitude': '48.850000', 'longitude': '2.350000'},
        }
        node = self.event(
            location=location,
            eventAttendanceMode='https://schema.org/OfflineEventAttendanceMode',
            isAccessibleForFree=False,
            offers=[
                {'@type': 'Offer', 'name': 'General', 'price': '20.00', 'priceCurrency': 'EUR'},
                {'@type': 'Offer', 'name': 'Reducida', 'price': '10.00', 'priceCurrency': 'EUR'},
            ],
        )
        self.accept(self.revision(node))
        self.accept(
            self.revision(
                self.event(
                    'second',
                    location=location,
                    eventAttendanceMode='https://schema.org/OfflineEventAttendanceMode',
                )
            )
        )
        self.assertEqual(Place.objects.count(), 1)
        event = Event.objects.get(title=node['name'])
        self.assertEqual(len(event.admission_options), 2)
        self.assertEqual(event.place.country_code, 'FR')

    def test_admin_decision_requires_csrf_and_never_exposes_public_editorial_payload(self):
        proposal = self.revision()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.editor)
        path = f'/admin/harvesting/revision/{proposal.pk}/change/'
        self.assertEqual(client.get(path).status_code, 200)
        data = {
            'decision': 'accept',
            'reason': 'Revisión editorial desde Admin.',
            '_save': 'Guardar',
        }
        self.assertEqual(client.post(path, data).status_code, 403)
        data['csrfmiddlewaretoken'] = client.cookies['csrftoken'].value
        self.assertEqual(client.post(path, data).status_code, 302)
        proposal.refresh_from_db()
        self.assertEqual(proposal.state, 'accepted')
        client.force_login(self.other)
        self.assertEqual(client.get(path).status_code, 403)
        event = Event.objects.public().get()
        payload = self.client.get(f'/api/v1/events/{event.slug}/').content.decode()
        for key in ('payload_sha256', 'review_note', 'authorization', 'configured_by'):
            self.assertNotIn(key, payload)

    def test_retention_is_explicit_bounded_and_preserves_identity_audit(self):
        proposal = self.revision()
        review(
            actor=self.editor,
            revision_id=proposal.pk,
            accept=False,
            reason='Rechazo de prueba documentado.',
        )
        Revision.objects.filter(pk=proposal.pk).update(
            reviewed_at=timezone.now() - timedelta(days=181)
        )
        call_command('purge_harvest_revisions', actor=self.editor.username, stdout=io.StringIO())
        proposal.refresh_from_db()
        self.assertTrue(proposal.payload)
        call_command(
            'purge_harvest_revisions', actor=self.editor.username, apply=True, stdout=io.StringIO()
        )
        proposal.refresh_from_db()
        self.assertEqual(proposal.payload, {})
        self.assertTrue(proposal.payload_sha256)
        self.assertIsNotNone(proposal.purged_at)
        self.assertTrue(Record.objects.filter(pk=proposal.record_id).exists())
        self.assertEqual(self.collect(self.event())['unchanged'], 1)

    def test_management_cli_defaults_to_plan_and_uses_actual_file_digest(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as directory:
            path = os.path.join(directory, 'test.json')
            with open(path, 'w') as stream:
                stream.write(json.dumps(self.event()))
            output = io.StringIO()
            call_command(
                'harvest_events',
                actor=self.editor.username,
                source=self.source.slug,
                format='jsonld',
                file=path,
                stdout=output,
            )
            self.assertFalse(json.loads(output.getvalue())['applied'])
            self.assertFalse(Run.objects.exists())
            output = io.StringIO()
            call_command(
                'harvest_events',
                actor=self.editor.username,
                source=self.source.slug,
                format='jsonld',
                file=path,
                apply=True,
                stdout=output,
            )
            self.assertTrue(json.loads(output.getvalue())['applied'])
            self.assertEqual(Run.objects.get().file_sha256, read_local_file(path)[1])

    def test_reference_dag_expansion_budget_and_cycles_fail_before_catalog_lock(self):
        graph = [self.event(location={'@id': 'node-0'})]
        for index in range(9):
            graph.append(
                {
                    '@id': f'node-{index}',
                    **{f'branch-{branch}': {'@id': f'node-{index + 1}'} for branch in range(4)},
                }
            )
        graph.append({'@id': 'node-9', 'name': 'leaf'})
        with patch('apps.harvesting.services.lock_event_writes') as catalog_lock:
            with self.assertRaises(ValidationError):
                self.collect({'@graph': graph})
            catalog_lock.assert_not_called()
        self.assertFalse(Run.objects.exists())
        self.assertFalse(Revision.objects.exists())
        cycle = {'@graph': [self.event(location={'@id': self.event()['@id']})]}
        with self.assertRaises(ValidationError):
            self.collect(cycle)
        # Byte budget is independent from reference count and depth.
        large_leaf = {'@id': 'leaf', 'name': 'x' * 100_000}
        branches = {f'branch-{index}': {'@id': 'leaf'} for index in range(25)}
        with self.assertRaises(ValidationError):
            self.collect({'@graph': [self.event(location=branches), large_leaf]})

    def test_source_changed_between_parse_and_lock_conflicts(self):
        from . import services

        original = services._normalize_items

        def change_source(*args):
            result = original(*args)
            source = Source.objects.get(pk=self.source.pk)
            source.configuration_version += 1
            source.save(update_fields=('configuration_version',))
            return result

        with patch('apps.harvesting.services._normalize_items', side_effect=change_source):
            with self.assertRaises(HarvestConflict):
                self.collect(self.event())
        self.assertFalse(Run.objects.exists())

    def test_semantic_contradictions_and_conflicting_graph_entities_are_rejected(self):
        for index, changes in enumerate(
            (
                {'eventStatus': 'https://foreign.example.org/EventCancelled'},
                {
                    'isAccessibleForFree': True,
                    'offers': {'name': 'General', 'price': '25', 'priceCurrency': 'EUR'},
                },
            )
        ):
            proposal = self.revision(self.event('contradiction' + str(index), **changes))
            self.assertEqual(proposal.state, 'quarantined', proposal.errors)
        graph = {
            '@graph': [
                self.event(location={'@id': 'venue'}),
                {
                    '@id': 'venue',
                    '@type': 'VirtualLocation',
                    'url': 'https://culture.example.org/first',
                },
                {
                    '@id': 'venue',
                    '@type': 'VirtualLocation',
                    'url': 'https://culture.example.org/second',
                },
            ]
        }
        with self.assertRaises(ValidationError):
            self.collect(graph)
        node = self.event(
            subEvent=[{'name': 'Programa interno', 'startDate': '2030-06-10T19:00:00+02:00'}]
        )
        proposal = self.revision(self.luna(node), format='luna-v1')
        self.assertTrue(any('subEvent' in error for error in proposal.errors))
        self.assertEqual(proposal.state, 'quarantined')

    def test_luna_requires_per_record_iana_and_generic_uses_verified_source_zone(self):
        document = self.luna()
        document['items'][0]['time_zone'] = 'Invalid/Zone'
        proposal = self.revision(document, format='luna-v1')
        self.assertEqual(proposal.state, 'quarantined')
        self.source.time_zone = ''
        self.source.save(update_fields=('time_zone',))
        proposal = self.revision(self.event('zone-missing'))
        self.assertEqual(proposal.state, 'quarantined')

    def test_upstream_receipt_survives_reauthorization_and_local_renormalization(self):
        document = self.luna()
        first = self.revision(document, format='luna-v1')
        configure_source(
            actor=self.editor,
            slug=self.source.slug,
            name=self.source.name,
            base_url=self.source.base_url,
            formats=['luna-v1'],
            rights={},
            authorization='Otra autorización documental revisada sin cambiar fuente.',
            apply=True,
        )
        with self.assertRaises(HarvestConflict):
            self.collect(document, format='luna-v1')
        review(
            actor=self.editor,
            revision_id=first.pk,
            accept=False,
            reason='Reautorización local de la misma revisión remota.',
        )
        second = self.revision(document, format='luna-v1')
        self.assertEqual(second.number, 2)
        self.assertEqual(second.upstream_revision, first.upstream_revision)
        self.assertEqual(second.upstream_sha256, first.upstream_sha256)
        self.accept(second)
        tampered = copy.deepcopy(document)
        tampered['items'][0]['verification_url'] = 'https://other.example.org/changed'
        with self.assertRaises(HarvestConflict):
            self.collect(tampered, format='luna-v1')

    def test_secret_urls_are_not_persisted_or_published(self):
        for index, field in enumerate(('source', 'online', 'offer', 'image')):
            secret = 'https://culture.example.org/private?api_key=' + 'ghp_' + 'X' * 24
            node = self.event('secret' + str(index))
            if field == 'source':
                node['url'] = secret
            elif field == 'online':
                node['location']['url'] = secret
            elif field == 'offer':
                node['isAccessibleForFree'] = False
                node['offers'] = {
                    'name': 'General',
                    'price': '10',
                    'priceCurrency': 'EUR',
                    'url': secret,
                }
            else:
                node['image'] = {
                    'contentUrl': secret,
                    'creditText': 'Prueba',
                    'acquireLicensePage': 'https://culture.example.org/image',
                }
            proposal = self.revision(node)
            self.assertNotIn('ghp_', json.dumps(proposal.payload))
            if field != 'image':
                self.assertEqual(proposal.state, 'quarantined')
        self.assertFalse(Event.objects.exists())

    def test_unexpanded_metadata_branches_share_output_budget(self):
        for metadata in (
            {'superEvent': {'unmapped': 'x' * 30_000}},
            {
                '@context': {
                    '@vocab': 'https://schema.org/',
                    'hydra': 'https://foreign.example.org/' + 'x' * 30_000,
                }
            },
        ):
            helper = {'@id': 'shared', **metadata}
            graph = {'@graph': [self.event(location=[{'@id': 'shared'}] * 100), helper]}
            with patch('apps.harvesting.services.lock_event_writes') as catalog_lock:
                with self.assertRaises(ValidationError):
                    self.collect(graph)
                catalog_lock.assert_not_called()
        self.assertFalse(Run.objects.exists())

    def test_microdata_amplification_is_bounded_during_extraction(self):
        names = ' '.join(f'x{index}' for index in range(20))
        markup = '<article itemscope itemtype="https://schema.org/Event" itemid="https://culture.example.org/id">'
        markup += (f'<span itemprop="{names}">' * 6) + 'x' * 30_000 + '</span>' * 6 + '</article>'
        with patch('apps.harvesting.services.lock_event_writes') as catalog_lock:
            with self.assertRaises(ValidationError):
                self.collect(markup, format='microdata')
            catalog_lock.assert_not_called()
        # A single property per frame also consumes a shared budget when text has many owners.
        nested = '<article itemscope itemtype="https://schema.org/Event" itemid="https://culture.example.org/id">'
        nested += '<span itemprop="name">' * 28 + 'x' * 100_000 + '</span>' * 28 + '</article>'
        with self.assertRaises(ValidationError):
            self.collect(nested, format='microdata')
        self.assertFalse(Run.objects.exists())

    def test_actual_luna_producer_json_and_microdata_interoperate_without_duplicates(self):
        fixtures = Path(__file__).with_name('fixtures')
        source = configure_source(
            actor=self.editor,
            slug='luna-producer-fixture',
            name='Luna DEMO sintético aislado',
            base_url='https://luna.alf4.org/',
            formats=['luna-v1', 'microdata'],
            rights={
                field: {
                    'id': 'CC0-1.0',
                    'evidence': 'Aceptación SINTÉTICA del productor de pruebas.',
                }
                for field in ('facts', 'description')
            },
            authorization='Autorización SINTÉTICA para probar contrato entre aplicaciones.',
            time_zone='America/Mexico_City',
            apply=True,
        )
        original_source = self.source
        self.source = source
        try:
            content = (fixtures / 'luna-v1-structured.json').read_text()
            first = self.revision(content, format='luna-v1')
            self.assertEqual(first.state, 'pending_review', first.errors)
            self.accept(first)
            record = Record.objects.get(source=source)
            event = Event.objects.public().get(pk=record.canonical_id)
            self.assertEqual(event.place.country_code, 'MX')
            self.assertEqual(event.time_zone, 'America/Mexico_City')
            self.assertTrue(event.links)
            self.assertEqual(self.collect(content, format='luna-v1')['unchanged'], 1)
            html = (fixtures / 'luna-v1-structured.html').read_text()
            second = self.revision(html, format='microdata')
            self.assertEqual(second.state, 'pending_review', second.errors)
            self.assertEqual(second.record_id, first.record_id)
            self.accept(second)
            self.assertEqual(Record.objects.filter(source=source).count(), 1)
            self.assertEqual(Event.objects.count(), 1)
            payload = self.client.get(f'/api/v1/events/{event.slug}/schema/').json()
            self.assertEqual(payload['location']['address']['addressCountry'], 'MX')
            self.assertTrue(payload['isAccessibleForFree'])
            unknown = self.revision(
                (fixtures / 'luna-v1-country-unknown.json').read_text(), format='luna-v1'
            )
            self.assertEqual(unknown.state, 'quarantined')
            self.assertTrue(any('addressCountry' in message for message in unknown.errors))
            self.assertEqual(Event.objects.count(), 1)
        finally:
            self.source = original_source

    def program_event(self, suffix='program', **overrides):
        node = self.event(suffix)
        node.pop('endDate')
        node['subEvent'] = [
            {
                '@type': 'Event',
                'name': 'DEMO primera sesión',
                'startDate': '2030-06-10T18:00:00+02:00',
                'endDate': '2030-06-10T19:00:00+02:00',
            },
            {
                '@type': 'Event',
                'name': 'DEMO segunda sesión futura',
                'startDate': '2030-06-11T18:00:00+02:00',
                'endDate': '2030-06-11T19:00:00+02:00',
            },
        ]
        node.update(overrides)
        return node

    def test_basic_program_survives_review_and_discovery_after_first_session(self):
        proposal = self.revision(self.program_event())
        self.assertEqual(proposal.state, 'pending_review', proposal.errors)
        self.accept(proposal)
        event = Event.objects.public().get()
        self.assertEqual(event.schedule_items.count(), 2)
        response = self.client.get(f'/api/v1/events/{event.slug}/').json()
        self.assertEqual(
            [item['title'] for item in response['schedule']],
            ['DEMO primera sesión', 'DEMO segunda sesión futura'],
        )
        schema = self.client.get(f'/api/v1/events/{event.slug}/schema/').json()
        self.assertEqual(len(schema['subEvent']), 2)
        between = parse_datetime('2030-06-11T10:00:00+02:00')
        with patch('apps.api.discovery.timezone.now', return_value=between):
            response = self.client.get('/api/v1/events/discover/?mode=random')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn(str(event.pk), [item['id'] for item in response.json()['results']])

    def test_program_omission_preserves_rows_and_rejects_new_incompatible_bounds(self):
        node = self.program_event()
        self.accept(self.revision(node))
        event = Event.objects.public().get()
        original = list(event.schedule_items.values_list('pk', flat=True))
        without_program = copy.deepcopy(node)
        without_program.pop('subEvent')
        without_program['name'] = 'DEMO sólo cambia el título'
        self.accept(self.revision(without_program))
        self.assertEqual(list(event.schedule_items.values_list('pk', flat=True)), original)
        bounded = dict(without_program, endDate='2030-06-10T20:00:00+02:00')
        amendment = self.revision(bounded)
        with self.assertRaises(ValidationError):
            self.accept(amendment)
        event.refresh_from_db()
        self.assertIsNone(event.ends_at)
        self.assertTrue(Event.objects.public().filter(pk=event.pk).exists())
        self.assertEqual(event.schedule_items.count(), 2)

    def test_program_editorial_changes_are_protected_from_update_and_explicit_clear(self):
        node = self.program_event()
        self.accept(self.revision(node))
        event = Event.objects.public().get()
        edited = event.schedule_items.get(position=0)
        edited.title = 'Actividad corregida por una persona editora'
        edited.save()
        manual = event.schedule_items.create(
            title='Actividad editorial independiente',
            starts_at=parse_datetime('2030-06-12T18:00:00+02:00'),
            position=99,
        )
        cleared = dict(node, subEvent=[])
        self.accept(self.revision(cleared))
        self.assertEqual(event.schedule_items.count(), 2)
        self.assertTrue(event.schedule_items.filter(pk=manual.pk).exists())
        edited.refresh_from_db()
        self.assertEqual(edited.title, 'Actividad corregida por una persona editora')
        conflict = self.revision(node)
        with self.assertRaises(HarvestConflict):
            self.accept(conflict)
        self.assertEqual(event.schedule_items.count(), 2)
        self.assertTrue(Event.objects.public().filter(pk=event.pk).exists())

    def test_source_program_updates_keep_ids_and_binding_survives_payload_retention(self):
        node = self.program_event()
        self.accept(self.revision(node))
        event = Event.objects.public().get()
        first_id = event.schedule_items.get(position=0).pk
        changed = copy.deepcopy(node)
        changed['subEvent'] = [dict(node['subEvent'][0], name='Sesión actualizada de la fuente')]
        amendment = self.revision(changed)
        self.accept(amendment)
        self.assertEqual(event.schedule_items.count(), 1)
        self.assertEqual(event.schedule_items.get().pk, first_id)
        Revision.objects.filter(pk=amendment.pk).update(
            reviewed_at=timezone.now() - timedelta(days=181)
        )
        call_command(
            'purge_harvest_revisions', actor=self.editor.username, apply=True, stdout=io.StringIO()
        )
        amendment.refresh_from_db()
        self.assertEqual(set(amendment.payload), {'applied_schedule'})
        self.assertNotIn('title', json.dumps(amendment.payload))
        changed['subEvent'][0]['name'] = 'Otra actualización revisada'
        self.accept(self.revision(changed))
        self.assertEqual(event.schedule_items.get().pk, first_id)
        self.assertEqual(event.schedule_items.get().title, 'Otra actualización revisada')

    def test_identical_source_program_preserves_editorial_place_and_changed_row_conflicts(self):
        from .services import _program_hash

        node = self.program_event('venue-preserve')
        initial = self.revision(node)
        self.accept(initial)
        event = Event.objects.public().get()
        item = event.schedule_items.get(position=0)
        room = Place.objects.create(
            name='FICTICIA · Sala verificada por edición', country_code='FR'
        )
        item.place = room
        item.verify_place('https://example.test/venue-evidence')
        item.save()
        item.refresh_from_db()
        self.assertTrue(item.has_verified_place)
        initial.refresh_from_db()
        original_binding = next(
            binding for binding in initial.payload['applied_schedule'] if binding['id'] == item.pk
        )
        # The source-owned hash predates the venue field and must stay readable.
        self.assertEqual(original_binding['sha256'], _program_hash(item))

        same_program = copy.deepcopy(node)
        same_program['description'] = 'Descripción fuente actualizada sin cambiar las sesiones.'
        self.accept(self.revision(same_program))
        item.refresh_from_db()
        self.assertEqual(item.title, node['subEvent'][0]['name'])
        self.assertEqual(item.place_id, room.pk)
        self.assertEqual(item.place_source_url, 'https://example.test/venue-evidence')
        self.assertTrue(item.has_verified_place)

        changed = copy.deepcopy(same_program)
        changed['subEvent'][0]['name'] = 'DEMO sesión cambiada por la fuente'
        with self.assertRaises(HarvestConflict):
            self.accept(self.revision(changed))
        item.refresh_from_db()
        self.assertEqual(item.title, node['subEvent'][0]['name'])
        self.assertEqual(item.place_id, room.pk)
        self.assertTrue(item.has_verified_place)

    def test_source_cannot_silently_delete_schedule_with_verified_place(self):
        node = self.program_event('venue-delete')
        self.accept(self.revision(node))
        event = Event.objects.public().get()
        item = event.schedule_items.get(position=0)
        room = Place.objects.create(name='FICTICIA · Sala protegida', country_code='FR')
        item.place = room
        item.verify_place('https://example.test/venue-evidence')
        item.save()
        baseline_ids = list(event.schedule_items.order_by('position').values_list('pk', flat=True))

        changed = copy.deepcopy(node)
        changed['name'] = 'DEMO cambio que debe revertirse junto con el conflicto'
        changed['subEvent'] = changed['subEvent'][1:]
        proposal = self.revision(changed)
        with self.assertRaises(HarvestConflict):
            self.accept(proposal)
        event.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(event.title, node['name'])
        self.assertEqual(
            list(event.schedule_items.order_by('position').values_list('pk', flat=True)),
            baseline_ids,
        )
        self.assertEqual(item.place_id, room.pk)
        self.assertTrue(item.has_verified_place)

    def test_source_cannot_clear_whole_program_with_verified_place(self):
        node = self.program_event('venue-clear')
        self.accept(self.revision(node))
        event = Event.objects.public().get()
        item = event.schedule_items.get(position=0)
        room = Place.objects.create(name='FICTICIA · Sala del programa', country_code='FR')
        item.place = room
        item.verify_place('https://example.test/venue-evidence')
        item.save()

        changed = copy.deepcopy(node)
        changed['subEvent'] = []
        with self.assertRaises(HarvestConflict):
            self.accept(self.revision(changed))
        self.assertEqual(event.schedule_items.count(), 2)
        item.refresh_from_db()
        self.assertEqual(item.place_id, room.pk)

    def test_unrepresentable_program_is_quarantined_instead_of_losing_availability(self):
        changes = [
            {'location': {'@type': 'VirtualLocation', 'url': 'https://other.example.org/venue'}},
            {'offers': {'name': 'Otra entrada', 'price': '25', 'priceCurrency': 'EUR'}},
            {'eventStatus': 'https://schema.org/EventCancelled'},
            {'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode'},
            {'url': 'https://culture.example.org/independent'},
            {'eventSchedule': {'repeatFrequency': 'P1W'}},
        ]
        for index, change in enumerate(changes):
            node = self.program_event('unsupported' + str(index))
            node['subEvent'][1].update(change)
            proposal = self.revision(node)
            self.assertEqual(proposal.state, 'quarantined', proposal.errors)
        for suffix, change in (
            ('many', {'subEvent': self.program_event()['subEvent'][:1] * 101}),
            ('bounds', {'endDate': '2030-06-10T19:00:00+02:00'}),
            ('recurrence', {'eventSchedule': {'repeatFrequency': 'P1W'}}),
        ):
            proposal = self.revision(self.program_event(suffix, **change))
            self.assertEqual(proposal.state, 'quarantined', proposal.errors)
        self.assertFalse(Event.objects.exists())

    def test_actual_luna_two_session_program_survives_json_html_and_future_discovery(self):
        fixtures = Path(__file__).with_name('fixtures')
        source = configure_source(
            actor=self.editor,
            slug='luna-program-fixture',
            name='Luna programa DEMO sintético',
            base_url='https://luna.alf4.org/',
            formats=['luna-v1', 'microdata'],
            rights={
                field: {
                    'id': 'CC0-1.0',
                    'evidence': 'Aceptación SINTÉTICA del productor de pruebas.',
                }
                for field in ('facts', 'description')
            },
            authorization='Autorización SINTÉTICA de dos sesiones para probar el productor.',
            time_zone='America/Mexico_City',
            apply=True,
        )
        original_source = self.source
        self.source = source
        try:
            document = (fixtures / 'luna-v1-program.json').read_text()
            proposal = self.revision(document, format='luna-v1')
            self.assertEqual(proposal.state, 'pending_review', proposal.errors)
            self.accept(proposal)
            event = Event.objects.public().get()
            program = list(event.schedule_items.all())
            self.assertEqual(len(program), 2)
            original_ids = [item.pk for item in program]
            payload = self.client.get(f'/api/v1/events/{event.slug}/').json()
            self.assertEqual(
                [item['title'] for item in payload['schedule']],
                ['DEMO Actividad sintética uno', 'DEMO Actividad sintética dos'],
            )
            between = program[0].ends_at + (program[1].starts_at - program[0].ends_at) / 2
            with patch('apps.api.discovery.timezone.now', return_value=between):
                feed = self.client.get('/api/v1/events/discover/?mode=random').json()
                widget = self.client.get('/api/v1/widgets/preview/')
            self.assertIn(str(event.pk), [item['id'] for item in feed['results']])
            self.assertContains(widget, event.title)
            html = (fixtures / 'luna-v1-program.html').read_text()
            proposal = self.revision(html, format='microdata')
            self.assertEqual(proposal.state, 'pending_review', proposal.errors)
            self.accept(proposal)
            self.assertEqual(list(event.schedule_items.values_list('pk', flat=True)), original_ids)
            self.assertEqual(Event.objects.count(), 1)
            self.assertEqual(Record.objects.filter(source=source).count(), 1)
            schema = self.client.get(f'/api/v1/events/{event.slug}/schema/').json()
            self.assertEqual(
                [item['name'] for item in schema['subEvent']],
                ['DEMO Actividad sintética uno', 'DEMO Actividad sintética dos'],
            )
        finally:
            self.source = original_source

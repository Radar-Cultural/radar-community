"""Regression coverage for editorial schedule venues and legacy rows."""

from datetime import timedelta

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import RequestFactory, TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.models import OrganizationProfile, User
from apps.catalog.models import ExternalIdentity, Place
from apps.events.admin import EventScheduleForm
from apps.events.models import Event, EventScheduleItem
from apps.events.services.public_query import public_event_queryset
from apps.events.services.semantic import build_event_schema
from apps.integrations.models import EventBinding, SiteChange, SiteIntegration


class ScheduleLocationLifecycleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('schedule-lifecycle', 'schedule@example.test')
        self.parent_place = Place.objects.create(
            name='FICTICIO · Complejo', country_code='MX', address='Calle ficticia 1'
        )
        self.room = Place.objects.create(
            name='FICTICIA · Sala',
            kind=Place.KIND_ROOM,
            parent=self.parent_place,
            country_code='MX',
            address='Calle ficticia 2',
        )
        self.event = Event.objects.create(
            title='FICTICIA · Temporada',
            summary='Prueba local',
            description='Prueba local',
            starts_at=timezone.now() + timedelta(days=3),
            ends_at=timezone.now() + timedelta(days=8),
            time_zone='America/Mexico_City',
            place=self.parent_place,
            external_organizer_name='Organizador ficticio',
            source_url='https://example.test/programa',
            created_by=self.user,
            publication_status=Event.PUBLICATION_PUBLISHED,
        )

    def make_item(self, position=0, verified=True):
        item = EventScheduleItem(
            event=self.event,
            title=f'FICTICIA · Sesión {position}',
            starts_at=self.event.starts_at + timedelta(hours=position),
            position=position,
            place=self.room,
        )
        if verified:
            item.verify_place('https://example.test/sala')
        item.full_clean()
        item.save()
        return item

    def test_admin_form_verifies_and_unrelated_edit_preserves_evidence(self):
        item = self.make_item(verified=False)
        data = {
            'title': item.title,
            'starts_at': item.starts_at.isoformat(),
            'ends_at': '',
            'position': item.position,
            'place': str(self.room.pk),
            'place_source_url': 'https://example.test/sala',
            'verify_location': 'on',
        }
        form = EventScheduleForm(data, instance=item)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        item.refresh_from_db()
        self.assertTrue(item.has_verified_place)
        verified_at = item.place_verified_at

        # A title edit in the same Admin inline must not clear the verified venue.
        data['title'] = 'FICTICIA · Sesión corregida'
        form = EventScheduleForm(data, instance=item)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        item.refresh_from_db()
        self.assertTrue(item.has_verified_place)
        self.assertEqual(item.place_source_url, 'https://example.test/sala')
        self.assertGreaterEqual(item.place_verified_at, verified_at)

    def test_admin_change_page_shows_schedule_verification_controls(self):
        self.make_item(verified=False)
        self.user.is_staff = True
        self.user.is_superuser = True
        self.user.save(update_fields=('is_staff', 'is_superuser'))
        self.client.force_login(self.user)
        page = self.client.get(f'/admin/events/event/{self.event.pk}/change/')
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'name="schedule_items-0-place"')
        self.assertContains(page, 'name="schedule_items-0-place_source_url"')
        self.assertContains(page, 'name="schedule_items-0-verify_location"')
        self.assertContains(page, 'Confirmo la sede y sus datos contra la fuente')

    def test_explicit_verification_survives_partial_place_save(self):
        item = EventScheduleItem.objects.create(
            event=self.event,
            title='FICTICIA · Sesión parcial',
            starts_at=self.event.starts_at,
            position=0,
        )
        item.place = self.room
        item.verify_place('https://example.test/sala')
        item.save(update_fields={'place'})
        item.refresh_from_db()
        self.assertEqual(item.place_id, self.room.pk)
        self.assertEqual(item.place_source_url, 'https://example.test/sala')
        self.assertIsNotNone(item.place_verified_at)
        self.assertTrue(item.has_verified_place)

    def test_partial_save_cannot_pair_old_place_with_new_verification(self):
        item = self.make_item()
        other = Place.objects.create(
            name='FICTICIA · Otra sala', kind=Place.KIND_ROOM, country_code='MX'
        )
        item.place = other
        item.verify_place('https://example.test/other-room')
        item.title = 'FICTICIA · Cambio de título y sala'
        item.save(update_fields={'title'})
        item.refresh_from_db()
        self.assertEqual(item.place_id, other.pk)
        self.assertEqual(item.place_source_url, 'https://example.test/other-room')
        self.assertTrue(item.has_verified_place)

    def test_schedule_only_place_edits_advance_public_cursor_and_site_revision(self):
        item = self.make_item()
        organization = OrganizationProfile.objects.create(
            official_name='FICTICIA · Organización', contact_email='org@example.test'
        )
        integration = SiteIntegration.objects.create(
            organization=organization,
            created_by=self.user,
            name='Sitio ficticio',
            domain='example.test',
            challenge='fixture-challenge',
        )
        binding = EventBinding.objects.create(
            integration=integration, origin_id='fixture', event=self.event
        )
        old_cursor = timezone.now() - timedelta(days=1)
        Event.objects.filter(pk=self.event.pk).update(updated_at=old_cursor)
        old_revision = binding.radar_revision

        self.room.name = 'FICTICIA · Sala renombrada'
        self.room.save()
        self.event.refresh_from_db()
        binding.refresh_from_db()
        self.assertGreater(self.event.updated_at, old_cursor)
        self.assertGreater(binding.radar_revision, old_revision)
        self.assertTrue(SiteChange.objects.filter(binding=binding).exists())
        self.assertTrue(
            Event.objects.public().filter(pk=self.event.pk, updated_at__gt=old_cursor).exists()
        )
        item.refresh_from_db()
        self.assertFalse(item.has_verified_place)

        Event.objects.filter(pk=self.event.pk).update(updated_at=old_cursor)
        old_revision = binding.radar_revision
        identity = ExternalIdentity.objects.create(
            place=self.room,
            qid='Q123456',
            source_url='https://example.test/place-identity',
        )
        identity.review_notes = 'Cambio editorial ficticio'
        identity.save()
        self.event.refresh_from_db()
        binding.refresh_from_db()
        self.assertGreater(self.event.updated_at, old_cursor)
        self.assertGreater(binding.radar_revision, old_revision)

    def test_schema_queries_do_not_grow_with_verified_schedule_places(self):
        request = RequestFactory().get('/')

        def schema_query_count():
            with CaptureQueriesContext(connection) as queries:
                event = public_event_queryset().get(pk=self.event.pk)
                build_event_schema(event, request)
            return len(queries)

        self.make_item(0)
        one = schema_query_count()
        for position in range(1, 9):
            self.make_item(position)
        many = schema_query_count()
        self.assertLessEqual(many, one + 2, (one, many))


class ScheduleLocationMigrationTests(TransactionTestCase):
    """A pre-existing program survives the additive migration without a venue."""

    def test_legacy_item_keeps_pk_and_fragment_without_inheriting_parent_place(self):
        user = User.objects.create_user('migration-editor', 'migration@example.test')
        parent_place = Place.objects.create(name='FICTICIO · Padre', country_code='MX')
        event = Event.objects.create(
            title='FICTICIA · Migración',
            summary='Prueba local',
            description='Prueba local',
            starts_at=timezone.now() + timedelta(days=3),
            time_zone='America/Mexico_City',
            place=parent_place,
            external_organizer_name='Organizador ficticio',
            source_url='https://example.test/programa',
            created_by=user,
            publication_status=Event.PUBLICATION_PUBLISHED,
        )
        before = ('events', '0008_event_publisher')
        after = ('events', '0009_schedule_place_verification')
        executor = MigrationExecutor(connection)
        executor.migrate([before])
        try:
            old_apps = executor.loader.project_state([before]).apps
            OldItem = old_apps.get_model('events', 'EventScheduleItem')
            old_item = OldItem.objects.create(
                event_id=event.pk,
                title='FICTICIA · Sesión heredada',
                starts_at=event.starts_at,
                position=0,
            )
            old_pk = old_item.pk
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate([after])

        item = EventScheduleItem.objects.get(pk=old_pk)
        self.assertEqual(item.event_id, event.pk)
        self.assertIsNone(item.place_id)
        self.assertEqual(item.place_source_url, '')
        self.assertIsNone(item.place_verified_at)
        self.assertFalse(item.has_verified_place)
        event = public_event_queryset().get(pk=event.pk)
        schema = build_event_schema(event, RequestFactory().get('/'))
        self.assertEqual(schema['subEvent'][0]['@id'], schema['url'] + f'#schedule-{old_pk}')
        self.assertNotIn('location', schema['subEvent'][0])

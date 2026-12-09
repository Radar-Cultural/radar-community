"""Local fixtures only; no production imports or claims of Google eligibility."""

import json
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Place
from apps.events.models import Event, EventScheduleItem
from apps.events.services.public_query import public_event_queryset
from apps.events.services.semantic import build_event_schema


@override_settings(
    ALLOWED_HOSTS=['testserver'],
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class ScheduleLocationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('location-fixture', 'fixture@example.test')
        self.parent_place = Place.objects.create(
            name='Complejo Cultural Universitario',
            country_code='MX',
            address='Dirección FICTICIA del padre, no heredar',
            latitude='19.000000',
            longitude='-98.000000',
        )
        # The real case confirms the room name, not an invented street or coordinate.
        self.room = Place.objects.create(
            name='Sala Sinfónica',
            kind=Place.KIND_ROOM,
            parent=self.parent_place,
            country_code='MX',
        )
        self.other_room = Place.objects.create(
            name='FICTICIA · Sala distinta',
            kind=Place.KIND_ROOM,
            address='Calle de prueba 12',
            locality='Localidad de prueba',
            region='Región de prueba',
            country_code='MX',
            postal_code='00000',
        )
        self.event = self.make_event('Temporada de prueba', event_kind=Event.KIND_SERIES)
        self.request = RequestFactory().get('/')

    def make_event(self, title, **extra):
        fields = dict(
            title=title,
            summary='Fixture local',
            description='Prueba aislada',
            created_by=self.user,
            place=self.parent_place,
            starts_at=timezone.now() + timedelta(days=1),
            ends_at=timezone.now() + timedelta(days=7),
            time_zone='America/Mexico_City',
            external_organizer_name='FICTICIO · Organizador local',
            source_url='https://example.test/programa',
            publication_status=Event.PUBLICATION_PUBLISHED,
        )
        fields.update(extra)
        return Event.objects.create(**fields)

    def item(self, title, position, place=None, verified=True):
        item = EventScheduleItem(
            event=self.event,
            title=title,
            position=position,
            starts_at=self.event.starts_at + timedelta(hours=position),
            place=place,
        )
        if place and verified:
            item.verify_place('https://www.complejocultural.buap.mx/34181/34181/')
        item.full_clean()
        item.save()
        return item

    def schema(self):
        event = public_event_queryset().get(pk=self.event.pk)
        return build_event_schema(event, self.request)

    def test_simple_event_keeps_its_own_location_identity_and_url(self):
        self.event.event_kind = Event.KIND_OCCURRENCE
        self.event.save()
        data = self.schema()
        self.assertEqual(data['location']['name'], self.parent_place.name)
        self.assertEqual(data['@id'], f'urn:uuid:{self.event.pk}')
        self.assertEqual(data['url'], f'http://testserver/eventos/{self.event.slug}/')
        self.assertNotIn('subEvent', data)

    def test_program_two_venues_and_missing_venue_keep_ids_without_inheritance(self):
        first = self.item('Diálogos y Danzas', 0, self.room)
        second = self.item('FICTICIA · Otra función', 1, self.other_room)
        missing = self.item('FICTICIA · Sede pendiente', 2)
        data = self.schema()
        a, b, c = data['subEvent']
        self.assertEqual(a['location']['name'], 'Sala Sinfónica')
        self.assertNotIn('geo', a['location'])
        self.assertNotIn('streetAddress', a['location']['address'])
        self.assertEqual(b['location']['address']['streetAddress'], 'Calle de prueba 12')
        self.assertNotIn('location', c)
        for node, item in zip((a, b, c), (first, second, missing), strict=True):
            self.assertEqual(node['@id'], data['url'] + f'#schedule-{item.pk}')
            self.assertEqual(node['url'], data['url'])
        self.assertEqual(data['location']['name'], self.parent_place.name)
        first.refresh_from_db()
        self.assertEqual(first.place_id, self.room.pk)
        self.assertTrue(first.has_verified_place)

    def test_selected_but_unverified_place_is_not_published_as_location(self):
        item = self.item('FICTICIA · Sin verificar', 0, self.room, verified=False)
        self.assertNotIn('location', self.schema()['subEvent'][0])
        self.assertFalse(item.has_verified_place)
        self.assertEqual(item.structured_data_warnings, ['google_location_unverified'])

    def test_place_change_or_edit_requires_fresh_verification(self):
        item = self.item('Diálogos y Danzas', 0, self.room)
        self.room.name = 'Sala con cambio editorial pendiente'
        self.room.save()
        item.refresh_from_db()
        self.assertFalse(item.has_verified_place)
        self.assertNotIn('location', self.schema()['subEvent'][0])
        item.verify_place('https://example.test/sala-revisada')
        item.save()
        self.assertTrue(item.has_verified_place)
        item.place = self.other_room
        item.save()
        item.refresh_from_db()
        self.assertFalse(item.has_verified_place)

    def test_verification_requires_physical_active_place_and_evidence(self):
        item = EventScheduleItem(event=self.event, title='Prueba', starts_at=self.event.starts_at)
        for source in ('', 'javascript:alert(1)', 'https://example.test/programa'):
            with self.assertRaises(ValidationError):
                item.verify_place(source)
        item.place = self.room
        self.room.is_active = False
        with self.assertRaises(ValidationError):
            item.verify_place('https://example.test/programa')
        self.room.is_active = True
        self.room.kind = Place.KIND_ONLINE
        with self.assertRaises(ValidationError):
            item.verify_place('https://example.test/programa')

    def test_api_html_schema_rdf_exports_widget_and_calendar(self):
        self.item('Diálogos y Danzas', 0, self.room)
        self.item('FICTICIA · Otra sala', 1, self.other_room)
        self.item('FICTICIA · Sin sede', 2)
        root = f'/api/v1/events/{self.event.slug}/'
        response = self.client.get(root)
        self.assertEqual(response.status_code, 200)
        program = response.json()['schedule']
        self.assertEqual(program[0]['place']['name'], 'Sala Sinfónica')
        self.assertEqual(
            program[0]['structured_data_warnings'], ['google_location_address_missing']
        )
        self.assertIsNone(program[2]['place'])
        self.assertNotIn('place_source_url', program[0])
        self.assertNotIn('place_verified_at', program[0])
        page = self.client.get(f'/eventos/{self.event.slug}/')
        self.assertContains(page, 'Sala Sinfónica')
        self.assertContains(page, 'Sede por confirmar')
        payload = (
            page.content.decode()
            .split('<script type="application/ld+json">', 1)[1]
            .split('</script>', 1)[0]
        )
        self.assertEqual(json.loads(payload)['subEvent'][0]['location']['name'], 'Sala Sinfónica')
        self.assertContains(page, 'itemprop="location"')
        self.assertEqual(
            self.client.get(root + 'schema/').json()['subEvent'][0]['location']['name'],
            'Sala Sinfónica',
        )
        self.assertContains(self.client.get(root + 'schema.rdf'), 'Sala Sinfónica')
        export = self.client.get('/api/v1/exports/events.jsonld')
        self.assertContains(export, 'Sala Sinfónica')
        simple = self.make_event('FICTICIA · Evento simple del widget')
        program_item = EventScheduleItem(
            event=simple,
            title='FICTICIA · Programa del evento simple',
            starts_at=simple.starts_at,
            place=self.room,
        )
        program_item.verify_place('https://example.test/sala')
        program_item.save()
        widget = self.client.get('/api/v1/widgets/preview/')
        self.assertContains(widget, simple.title)
        self.assertContains(widget, self.parent_place.name)
        self.assertNotContains(widget, 'Sala Sinfónica')
        calendar = self.client.get(root + 'calendar.ics')
        self.assertEqual(calendar.status_code, 200)
        self.assertEqual(calendar.content.count(b'BEGIN:VEVENT'), 0)  # Series: children only.
        simple_calendar = self.client.get(f'/api/v1/events/{simple.slug}/calendar.ics')
        self.assertEqual(simple_calendar.content.count(b'BEGIN:VEVENT'), 1)
        self.assertContains(simple_calendar, f'UID:{simple.pk}@radarcultural.mx')
        self.assertContains(simple_calendar, 'LOCATION:Complejo Cultural Universitario')
        self.assertNotContains(simple_calendar, 'Sala Sinfónica')

    def test_real_event_children_keep_distinct_canonical_leaf_pages(self):
        a = self.make_event('FICTICIA · Función A', parent=self.event, place=self.room)
        b = self.make_event('FICTICIA · Función B', parent=self.event, place=self.other_room)
        children = self.schema()['subEvent']
        self.assertEqual(
            {v['url'] for v in children},
            {
                f'http://testserver/eventos/{a.slug}/',
                f'http://testserver/eventos/{b.slug}/',
            },
        )
        for child in (a, b):
            page = self.client.get(f'/eventos/{child.slug}/')
            self.assertContains(
                page, f'rel="canonical" href="http://testserver/eventos/{child.slug}/"'
            )
            schema = self.client.get(f'/api/v1/events/{child.slug}/schema/').json()
            self.assertEqual(schema['location']['name'], child.place.name)
            self.assertEqual(schema['@id'], f'urn:uuid:{child.pk}')

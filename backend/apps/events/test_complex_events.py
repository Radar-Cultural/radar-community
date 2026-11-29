from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Place
from apps.events.models import CreativeWork, Event


class ComplexEventsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='editor', email='editor@example.test')
        cls.place = Place.objects.create(name='Foro de pruebas', country_code='MX')
        cls.category = Category.objects.create(name='Escénicas')

    def setUp(self):
        self.client = APIClient()

    def event(self, title='Función de prueba', **fields):
        values = dict(
            title=title,
            summary='Prueba',
            description='Información de prueba',
            created_by=self.user,
            starts_at=timezone.now() + timedelta(days=10),
            time_zone='America/Mexico_City',
            place=self.place,
            external_organizer_name='Colectivo de prueba',
            source_url='https://example.test/fuente',
            publication_status=Event.PUBLICATION_PUBLISHED,
        )
        values.update(fields)
        event = Event(**values)
        event.full_clean()
        event.save()
        event.categories.add(self.category)
        return event

    def test_festival_multisite_functions_keep_their_own_time_and_offers(self):
        parent = self.event('Festival', event_kind=Event.KIND_FESTIVAL, place=None)
        a = self.event('Función Puebla', parent=parent)
        other = Place.objects.create(name='Salle de test', country_code='FR')
        b = self.event(
            'Función París',
            parent=parent,
            place=other,
            time_zone='Europe/Paris',
            admission_type=Event.ADMISSION_PAID,
            admission_options=[
                {
                    'name': 'General',
                    'price': '15',
                    'price_currency': 'EUR',
                    'availability': 'SoldOut',
                }
            ],
        )
        response = self.client.get(f'/api/v1/events/{parent.slug}/occurrences/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 2)
        results = {item['id']: item for item in response.json()['results']}
        self.assertEqual(results[str(a.pk)]['place']['country_code'], 'MX')
        self.assertEqual(results[str(b.pk)]['admission_options'][0]['availability'], 'SoldOut')
        response = self.client.get('/api/v1/events/', {'place': str(other.pk)})
        self.assertEqual([item['id'] for item in response.json()['results']], [str(b.pk)])
        self.assertEqual(self.client.get('/api/v1/events/').json()['count'], 2)
        self.assertEqual(
            self.client.get('/api/v1/events/', {'event_kind': 'festival'}).json()['count'], 1
        )

    def test_ancestor_withdrawal_hides_descendants_on_all_public_surfaces(self):
        parent = self.event('Serie', event_kind=Event.KIND_SERIES)
        child = self.event(parent=parent)
        parent.visibility_status = Event.VISIBILITY_REMOVED
        parent.save()
        for path in (
            f'/api/v1/events/{child.slug}/',
            f'/api/v1/events/{child.slug}/schema/',
            f'/api/v1/events/{child.slug}/calendar.ics',
            f'/eventos/{child.slug}/',
        ):
            self.assertEqual(self.client.get(path).status_code, 404, path)
        self.assertEqual(self.client.get('/api/v1/events/').json()['count'], 0)

    def test_cycle_and_depth_rejected_including_subtree_moves(self):
        a = self.event('Serie A', event_kind=Event.KIND_SERIES)
        b = self.event('Serie B', parent=a, event_kind=Event.KIND_SERIES)
        a.parent = b
        with self.assertRaises(ValidationError):
            a.save()
        a.refresh_from_db()
        b.refresh_from_db()
        c = self.event('Serie C', parent=b, event_kind=Event.KIND_SERIES)
        d = self.event('Serie D', parent=c, event_kind=Event.KIND_SERIES)
        with self.assertRaises(ValidationError):
            self.event('Quinto nivel', parent=d)
        x = self.event('Serie X', event_kind=Event.KIND_SERIES)
        b.parent = x
        b.save()
        x.parent = a
        with self.assertRaises(ValidationError):
            x.save()

    def test_occurrence_cannot_group_other_occurrences(self):
        parent = self.event()
        with self.assertRaises(ValidationError):
            self.event('Hijo inválido', parent=parent)

    def test_reschedule_history_and_schema_preserve_dates(self):
        event = self.event()
        original = event.starts_at
        event.starts_at += timedelta(days=1)
        event.event_status = Event.STATUS_RESCHEDULED
        event.save()
        event.save()
        self.assertEqual(event.date_changes.count(), 1)
        schema = self.client.get(f'/api/v1/events/{event.slug}/schema/').json()
        self.assertEqual(
            schema['previousStartDate'][0],
            original.astimezone(__import__('zoneinfo').ZoneInfo(event.time_zone)).isoformat(),
        )

        page = self.client.get(f'/eventos/{event.slug}/')
        self.assertContains(page, 'Fechas anteriores')

    def test_schema_relations_do_not_expose_unpublished_work_or_children(self):
        parent = self.event('Producción', event_kind=Event.KIND_SERIES)
        work = CreativeWork.objects.create(
            title='Obra de prueba', source_url='https://example.test/obra'
        )
        child = self.event(parent=parent, work=work)
        hidden = self.event('Borrador', parent=parent, publication_status=Event.PUBLICATION_DRAFT)
        schema = self.client.get(f'/api/v1/events/{parent.slug}/schema/').json()
        self.assertEqual(schema['@type'], 'EventSeries')
        self.assertNotIn('offers', schema)
        self.assertNotIn(str(hidden.pk), str(schema))
        schema = self.client.get(f'/api/v1/events/{child.slug}/schema/').json()
        self.assertNotIn('workPerformed', schema)
        self.assertEqual(schema['superEvent']['@id'], f'urn:uuid:{parent.pk}')
        work.is_public = True
        work.save()
        self.assertEqual(
            self.client.get(f'/api/v1/events/{child.slug}/schema/').json()['workPerformed'][
                '@type'
            ],
            'CreativeWork',
        )

    def test_series_calendar_exports_functions_not_aggregate_dates(self):
        parent = self.event('Gira', event_kind=Event.KIND_SERIES)
        child = self.event(parent=parent)
        body = self.client.get(f'/api/v1/events/{parent.slug}/calendar.ics').content.decode()
        self.assertIn(f'UID:{child.pk}@radarcultural.mx', body)
        self.assertNotIn(f'UID:{parent.pk}@radarcultural.mx', body)
        self.assertEqual(body.count('BEGIN:VEVENT'), 1)

    def test_draft_cannot_attach_to_another_persons_series(self):
        parent = self.event('Serie', event_kind=Event.KIND_SERIES)
        other = User.objects.create_user(
            username='other', email='other@example.test', is_organizer=True
        )
        self.client.force_authenticate(other)
        response = self.client.post(
            '/api/v1/me/events/',
            {
                'parent_id': str(parent.pk),
                'title': 'Intento',
                'summary': 'Prueba',
                'description': 'Prueba',
                'starts_at': (timezone.now() + timedelta(days=5)).isoformat(),
                'attendance_mode': Event.ATTENDANCE_ONLINE,
                'online_url': 'https://example.test/online',
                'time_zone': 'UTC',
                'source_url': 'https://example.test/fuente',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('parent_id', response.json()['errors'])

    def test_related_public_attribution_and_identity_changes_advance_sync_cursor(self):
        from apps.accounts.models import OrganizationProfile
        from apps.catalog.models import ExternalIdentity
        from apps.events.models import Performer

        work = CreativeWork.objects.create(
            title='Obra de prueba', source_url='https://example.test'
        )
        performer = Performer.objects.create(
            name='Artista de prueba', source_url='https://example.test'
        )
        publisher = OrganizationProfile.objects.create(official_name='Publicadora de prueba')
        event = self.event(work=work, publisher=publisher)
        other = self.event('Otra función')
        event.performers.add(performer)
        identity = ExternalIdentity.objects.create(
            place=self.place, qid='Q123', source_url='https://example.test/source'
        )
        old = timezone.now() - timedelta(days=1)
        actions = [
            lambda: work.save(),
            lambda: performer.save(),
            lambda: publisher.save(),
            lambda: event.performers.clear(),
            lambda: event.performers.add(performer),
            lambda: identity.save(),
        ]
        for action in actions:
            Event.objects.filter(pk=event.pk).update(updated_at=old)
            action()
            event.refresh_from_db()
            self.assertGreater(event.updated_at, old)
        # Retargeting removes the old public reference too; both events must sync.
        identity.place = None
        identity.event = other
        Event.objects.filter(pk__in=[event.pk, other.pk]).update(updated_at=old)
        identity.save()
        self.assertEqual(
            Event.objects.filter(pk__in=[event.pk, other.pk], updated_at__gt=old).count(), 2
        )

    def test_stale_parent_instance_cannot_create_cycle_after_another_write(self):
        a = self.event('Serie A', event_kind=Event.KIND_SERIES)
        b = self.event('Serie B', event_kind=Event.KIND_SERIES)
        stale_b = Event.objects.get(pk=b.pk)
        b.parent = a
        b.save()
        a.parent = stale_b
        with self.assertRaises(ValidationError):
            a.save()
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertIsNone(a.parent_id)
        self.assertEqual(b.parent_id, a.pk)

    def test_tour_multipart_production_recurrence_and_multiple_ticket_tiers(self):
        from apps.events.models import EventScheduleItem

        work = CreativeWork.objects.create(
            title='Obra ficticia para verificar una gira',
            source_url='https://example.test/obra',
            is_public=True,
        )
        tour = self.event('Gira de prueba', event_kind=Event.KIND_SERIES, work=work)
        production = self.event(
            'Producción en dos partes', event_kind=Event.KIND_SERIES, parent=tour, work=work
        )
        paris = Place.objects.create(name='Sala de prueba de París', country_code='FR')
        tokyo = Place.objects.create(name='Sala de prueba de Tokio', country_code='JP')
        tiers = [
            {
                'name': 'General',
                'price': '20.00',
                'price_currency': 'EUR',
                'availability': 'InStock',
                'url': 'https://example.test/general',
            },
            {
                'name': 'Estudiantes',
                'price': '10.00',
                'price_currency': 'EUR',
                'availability': 'SoldOut',
                'url': 'https://example.test/estudiantes',
            },
        ]
        first = self.event(
            'Primera parte',
            parent=production,
            place=paris,
            time_zone='Europe/Paris',
            work=work,
            admission_type=Event.ADMISSION_PAID,
            admission_options=tiers,
        )
        second = self.event(
            'Segunda parte', parent=production, place=tokyo, time_zone='Asia/Tokyo', work=work
        )
        EventScheduleItem.objects.create(
            event=first,
            title='Conversación interna',
            starts_at=first.starts_at,
        )
        body = self.client.get(f'/api/v1/events/{tour.slug}/occurrences/').json()
        self.assertCountEqual(
            [item['id'] for item in body['results']], [str(first.pk), str(second.pk)]
        )
        schema = self.client.get(f'/api/v1/events/{first.slug}/schema/').json()
        self.assertEqual(schema['workPerformed']['name'], work.title)
        self.assertEqual([offer['price'] for offer in schema['offers']], ['20.00', '10.00'])
        self.assertEqual(schema['offers'][1]['availability'], 'https://schema.org/SoldOut')
        self.assertEqual(len(schema['subEvent']), 1)
        calendar = self.client.get(f'/api/v1/events/{tour.slug}/calendar.ics').content.decode()
        self.assertEqual(calendar.count('BEGIN:VEVENT'), 2)
        self.assertNotIn('UID:Conversación interna', calendar)
        recurring = self.event('Serie semanal', event_kind=Event.KIND_SERIES)
        functions = [
            self.event(
                f'Semana {week}',
                parent=recurring,
                starts_at=first.starts_at + timedelta(days=7 * week),
            )
            for week in range(3)
        ]
        response = self.client.get(f'/api/v1/events/{recurring.slug}/occurrences/')
        self.assertEqual(
            [item['id'] for item in response.json()['results']],
            [str(event.pk) for event in functions],
        )
        by_place = self.client.get('/api/v1/events/', {'place': str(tokyo.pk)}).json()
        self.assertEqual([item['id'] for item in by_place['results']], [str(second.pk)])

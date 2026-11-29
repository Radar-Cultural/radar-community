from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Place
from apps.events.models import Event


class NearbyFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = User.objects.create_user('nearby-editor', 'nearby@example.test')
        cls.category = Category.objects.create(name='Danza de prueba')
        cls.near = Place.objects.create(name='Cerca', country_code='MX', latitude=19, longitude=-98)
        far = Place.objects.create(name='Lejos', country_code='MX', latitude=19.1, longitude=-98)
        cls.events = []
        for title, place, days in [('Cercano posterior', cls.near, 3), ('Lejano anterior', far, 1)]:
            event = Event.objects.create(
                title=title,
                summary='Prueba de filtros',
                description='Prueba de filtros',
                created_by=user,
                starts_at=timezone.now() + timedelta(days=days),
                time_zone='UTC',
                place=place,
                external_organizer_name='Organizador de prueba',
                source_url='https://example.test/fuente',
                publication_status=Event.PUBLICATION_PUBLISHED,
            )
            cls.events.append(event)
        cls.events[0].categories.add(cls.category)

    def setUp(self):
        self.client = APIClient()
        self.query = {'lat': 19, 'lon': -98, 'radius_km': 50}

    def test_distance_and_time_are_independent_orders(self):
        by_date = self.client.get('/api/v1/events/nearby/', self.query)
        self.assertEqual(by_date.status_code, 200)
        self.assertEqual(by_date.json()['results'][0]['id'], str(self.events[1].pk))
        by_distance = self.client.get(
            '/api/v1/events/nearby/', {**self.query, 'proximity_order': 'distance'}
        )
        self.assertEqual(by_distance.status_code, 200)
        self.assertEqual(by_distance.json()['results'][0]['id'], str(self.events[0].pk))

    def test_category_search_and_modality_filter_before_pagination(self):
        for filters in [
            {'category': self.category.slug},
            {'q': 'Cercano'},
        ]:
            body = self.client.get('/api/v1/events/nearby/', {**self.query, **filters}).json()
            self.assertEqual(body['count'], 1)
            self.assertEqual(body['results'][0]['id'], str(self.events[0].pk))
        response = self.client.get(
            '/api/v1/events/nearby/',
            {**self.query, 'attendance_mode': 'OnlineEventAttendanceMode'},
        )
        self.assertEqual(response.json()['count'], 0)

    def test_invalid_order_rejected_and_private_events_stay_private(self):
        self.assertEqual(
            self.client.get(
                '/api/v1/events/nearby/', {**self.query, 'proximity_order': 'id'}
            ).status_code,
            400,
        )
        self.events[0].publication_status = Event.PUBLICATION_DRAFT
        self.events[0].save()
        response = self.client.get('/api/v1/events/nearby/', {**self.query, 'q': 'Cercano'})
        self.assertEqual(response.json()['count'], 0)

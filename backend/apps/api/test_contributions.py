from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings

from apps.catalog.models import Category
from apps.events.models import Event


@override_settings(COMMUNITY_CONTRIBUTIONS_ENABLED=True)
class ContributionFlowTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.author = user_model.objects.create_user(
            username='difusora', email='difusora@example.org', password='ClaveLarga2026!'
        )
        self.author.is_organizer = True
        self.author.save()
        self.other = user_model.objects.create_user(
            username='otra', email='otra@example.org', password='ClaveLarga2026!'
        )
        self.other.is_organizer = True
        self.other.save()
        self.category = Category.objects.create(name='Música')
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.author)
        self.csrf = self.client.get('/api/v1/auth/csrf/').json()['csrfToken']

    def post(self, path, payload):
        return self.client.post(
            path, payload, content_type='application/json', HTTP_X_CSRFTOKEN=self.csrf
        )

    def test_worldwide_draft_is_private_and_requires_editorial_review(self):
        payload = {
            'title': 'Concierto de prueba',
            'summary': 'Evento de prueba local',
            'description': 'Descripción verificable para una prueba local.',
            'starts_at': '2027-04-10T19:00:00+02:00',
            'time_zone': 'Europe/Paris',
            'attendance_mode': Event.ATTENDANCE_OFFLINE,
            'place': {
                'name': 'Sala de prueba',
                'address': '10 Rue de la Paix',
                'locality': 'Paris',
                'region': 'Île-de-France',
                'country_code': 'FR',
                'latitude': 48.8685,
                'longitude': 2.3305,
            },
            'source_url': 'https://example.org/concierto',
            'category_ids': [str(self.category.pk)],
        }
        response = self.post('/api/v1/me/events/', payload)
        self.assertEqual(response.status_code, 201, response.content)
        event_id = response.json()['id']
        event = Event.objects.get(pk=event_id)
        self.assertEqual(event.place.country_code, 'FR')
        self.assertEqual(event.publication_status, Event.PUBLICATION_DRAFT)
        self.assertEqual(self.client.get('/api/v1/events/').json()['count'], 0)
        self.assertEqual(self.client.get('/api/v1/places/').json()['count'], 0)

        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f'/api/v1/me/events/{event_id}/').status_code, 404)
        self.assertEqual(self.client.get('/api/v1/me/events/').json()['count'], 0)
        self.client.force_login(self.author)
        self.csrf = self.client.get('/api/v1/auth/csrf/').json()['csrfToken']
        denied = self.post(f'/api/v1/me/events/{event_id}/submit/', {})
        self.assertEqual(denied.status_code, 400)
        submitted = self.post(
            f'/api/v1/me/events/{event_id}/submit/',
            {'confirms_accuracy': True, 'confirms_rights': True},
        )
        self.assertEqual(submitted.status_code, 200, submitted.content)
        self.assertEqual(submitted.json()['publication_status'], Event.PUBLICATION_REVIEW)
        self.assertEqual(self.client.get('/api/v1/events/').json()['count'], 0)
        self.assertEqual(self.client.get('/api/v1/places/').json()['count'], 0)
        self.assertEqual(event.publication_decisions.count(), 1)

    def test_online_event_requires_url_and_csrf(self):
        payload = {
            'title': 'Charla en línea de prueba',
            'summary': 'Evento de prueba local',
            'description': 'Descripción verificable para una prueba local.',
            'starts_at': '2027-04-10T19:00:00+02:00',
            'time_zone': 'Europe/Paris',
            'attendance_mode': Event.ATTENDANCE_ONLINE,
            'source_url': 'https://example.org/charla',
        }
        self.assertEqual(self.post('/api/v1/me/events/', payload).status_code, 400)
        payload['online_url'] = 'https://example.org/live'
        denied = self.client.post('/api/v1/me/events/', payload, content_type='application/json')
        self.assertEqual(denied.status_code, 403)
        created = self.post('/api/v1/me/events/', payload)
        self.assertEqual(created.status_code, 201, created.content)
        self.assertIsNone(created.json()['place'])

from datetime import timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from django.core import signing
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import DiscoveryPreferences, DiscoverySnapshot, User
from apps.api.discovery import SALT, TTL
from apps.catalog.models import Category, Place
from apps.events.models import Event, EventScheduleItem


class DiscoveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('a', 'a@example.test')
        cls.other = User.objects.create_user('b', 'b@example.test')
        cls.category = Category.objects.create(name='Teatro')
        cls.place = Place.objects.create(name='Foro', country_code='MX')
        cls.events = []
        for index in range(12):
            event = Event.objects.create(
                title=f'Función {index}',
                summary='Prueba',
                description='Prueba',
                created_by=cls.user,
                starts_at=timezone.now() + timedelta(days=10),
                time_zone='UTC',
                place=cls.place,
                external_organizer_name=f'Organizador {index % 4}',
                source_url='https://example.test/fuente',
                publication_status=Event.PUBLICATION_PUBLISHED,
            )
            if index == 7:
                event.categories.add(cls.category)
            cls.events.append(event)

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def next_page(self, client, url):
        parsed = urlsplit(url)
        return client.get(parsed.path + '?' + parsed.query)

    def test_guest_pages_are_stable_and_have_no_duplicates(self):
        first = self.client.get('/api/v1/events/discover/?page_size=4')
        self.assertEqual(first.status_code, 200)
        body = first.json()
        self.assertEqual(body['mode'], 'random')
        self.assertEqual(body['count'], 12)
        self.assertEqual(first['Cache-Control'], 'no-store')
        seen = [event['id'] for event in body['results']]
        next_url = body['next']
        repeated_pages = [self.next_page(self.client, next_url) for _ in range(2)]
        self.assertTrue(all(response.status_code == 200 for response in repeated_pages))
        left, right = [response.json() for response in repeated_pages]
        # Timestamped signatures may change across seconds; compare their verified meaning.
        left_next, right_next = [urlsplit(page.pop('next')) for page in (left, right)]
        self.assertEqual(left, right)
        self.assertEqual(left_next._replace(query=''), right_next._replace(query=''))
        self.assertEqual(
            signing.loads(parse_qs(left_next.query)['cursor'][0], salt=SALT, max_age=TTL),
            signing.loads(parse_qs(right_next.query)['cursor'][0], salt=SALT, max_age=TTL),
        )
        while next_url:
            body = self.next_page(self.client, next_url).json()
            seen += [event['id'] for event in body['results']]
            next_url = body['next']
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(set(seen), {str(event.pk) for event in self.events})
        self.assertIsNone(DiscoverySnapshot.objects.get().owner_id)
        self.assertNotIn('Set-Cookie', first)

    def test_expired_and_tampered_cursor_rejected(self):
        response = self.client.get('/api/v1/events/discover/?page_size=2').json()
        self.assertEqual(self.next_page(self.client, response['next'] + 'bad').status_code, 400)
        DiscoverySnapshot.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.next_page(self.client, response['next']).status_code, 400)

    def test_withdrawal_is_rechecked_between_pages(self):
        first = self.client.get('/api/v1/events/discover/?page_size=2').json()
        snapshot = DiscoverySnapshot.objects.get()
        withdrawn = snapshot.payload['pages'][1][0]
        Event.objects.filter(pk=withdrawn).update(visibility_status=Event.VISIBILITY_REMOVED)
        response = self.next_page(self.client, first['next']).json()
        self.assertNotIn(withdrawn, [item['id'] for item in response['results']])

    def test_preferences_change_order_and_remain_private(self):
        self.client.force_authenticate(self.user)
        response = self.client.patch(
            '/api/v1/me/preferences/',
            {'enabled': True, 'category_ids': [str(self.category.pk)]},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        feed = self.client.get('/api/v1/events/discover/?page_size=4').json()
        self.assertEqual(feed['mode'], 'personalized')
        self.assertEqual(feed['results'][0]['id'], str(self.events[7].pk))
        self.assertIn('categoría cultural', feed['results'][0]['recommendation_reason'])
        anonymous = APIClient()
        self.assertEqual(anonymous.get('/api/v1/me/preferences/').status_code, 403)
        self.assertEqual(self.next_page(anonymous, feed['next']).status_code, 403)
        anonymous.force_authenticate(self.other)
        self.assertEqual(anonymous.get('/api/v1/me/preferences/').json()['category_ids'], [])
        self.assertEqual(self.next_page(anonymous, feed['next']).status_code, 403)
        self.assertEqual(self.client.delete('/api/v1/me/preferences/').status_code, 204)
        self.assertFalse(DiscoveryPreferences.objects.filter(user=self.user).exists())
        self.assertFalse(DiscoverySnapshot.objects.filter(owner=self.user).exists())

    def test_random_mode_and_empty_profiles_use_broad_exploration(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get('/api/v1/events/discover/').json()['mode'], 'random')
        self.client.patch(
            '/api/v1/me/preferences/', {'enabled': True, 'languages': ['en']}, format='json'
        )
        self.assertEqual(self.client.get('/api/v1/events/discover/').json()['mode'], 'random')

    @patch('apps.api.discovery.uuid4', return_value=UUID('ae04149c-b4e5-4c71-87b9-40dbffdc771a'))
    def test_reserved_exploration_slots_use_nonmatching_functions(self, _seed):
        random_page = self.client.get('/api/v1/events/discover/?page_size=50').json()
        preferred_ids = [item['id'] for item in random_page['results'][:8]]
        Event.categories.through.objects.all().delete()
        for event in Event.objects.filter(pk__in=preferred_ids):
            event.categories.add(self.category)
        self.client.force_authenticate(self.user)
        self.client.patch(
            '/api/v1/me/preferences/',
            {'enabled': True, 'category_ids': [str(self.category.pk)]},
            format='json',
        )
        personalized = self.client.get('/api/v1/events/discover/?page_size=50').json()
        self.assertEqual(personalized['mode'], 'personalized')
        self.assertEqual(len(personalized['results']), 12)
        for index in (4, 9):
            self.assertNotIn(personalized['results'][index]['id'], preferred_ids)
            self.assertIn(
                'Exploración aleatoria', personalized['results'][index]['recommendation_reason']
            )

    def test_language_tag_preferences_match_without_case_sensitivity(self):
        self.events[7].language_code = 'es-MX'
        self.events[7].save(update_fields=['language_code', 'updated_at'])
        self.client.force_authenticate(self.user)
        response = self.client.patch(
            '/api/v1/me/preferences/',
            {'enabled': True, 'languages': ['ES-mx']},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        feed = self.client.get('/api/v1/events/discover/?page_size=4').json()
        self.assertEqual(feed['mode'], 'personalized')
        self.assertEqual(feed['results'][0]['id'], str(self.events[7].pk))
        self.assertIn('idioma', feed['results'][0]['recommendation_reason'])

    def test_browser_session_can_enable_disable_export_and_delete_own_preferences(self):
        self.user.set_password('ContraseñaFicticiaDePrueba2026!')
        self.user.save(update_fields=['password'])
        browser = Client(enforce_csrf_checks=True)
        self.assertEqual(browser.get('/api/v1/me/preferences/').status_code, 403)
        csrf = browser.get('/api/v1/auth/csrf/').json()['csrfToken']
        credentials = {'email': self.user.email, 'password': 'ContraseñaFicticiaDePrueba2026!'}
        self.assertEqual(
            browser.post(
                '/api/v1/auth/login/', credentials, content_type='application/json'
            ).status_code,
            403,
        )
        self.assertEqual(
            browser.post(
                '/api/v1/auth/login/',
                credentials,
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            ).status_code,
            200,
        )
        csrf = browser.get('/api/v1/auth/csrf/').json()['csrfToken']
        saved = browser.patch(
            '/api/v1/me/preferences/',
            {'enabled': True, 'category_ids': [str(self.category.pk)]},
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved['Cache-Control'], 'no-store')
        self.assertEqual(browser.get('/api/v1/me/preferences/').json(), saved.json())
        feed = browser.get('/api/v1/events/discover/?page_size=4').json()
        self.assertEqual(feed['mode'], 'personalized')
        self.assertEqual(feed['results'][0]['id'], str(self.events[7].pk))
        random_feed = browser.get('/api/v1/events/discover/?mode=random').json()
        self.assertEqual(random_feed['mode'], 'random')
        self.assertTrue(
            all(
                'Exploración aleatoria' in e['recommendation_reason']
                for e in random_feed['results']
            )
        )
        disabled = browser.patch(
            '/api/v1/me/preferences/',
            {'enabled': False},
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(disabled.status_code, 200)
        self.assertFalse(disabled.json()['enabled'])
        self.assertEqual(disabled.json()['category_ids'], [str(self.category.pk)])
        self.assertEqual(self.next_page(browser, feed['next']).status_code, 400)
        self.assertEqual(browser.get('/api/v1/events/discover/').json()['mode'], 'random')
        self.assertEqual(
            browser.delete('/api/v1/me/preferences/', HTTP_X_CSRFTOKEN=csrf).status_code, 204
        )
        self.assertEqual(browser.get('/api/v1/me/preferences/').json()['category_ids'], [])
        self.assertEqual(browser.get('/api/v1/events/discover/').json()['mode'], 'random')
        self.assertEqual(
            browser.post('/api/v1/auth/logout/', HTTP_X_CSRFTOKEN=csrf).status_code, 204
        )
        self.assertEqual(browser.get('/api/v1/me/preferences/').status_code, 403)

    def test_filters_and_eligibility_apply_to_snapshot(self):
        cancelled = self.events[0]
        cancelled.event_status = Event.STATUS_CANCELLED
        cancelled.save()
        response = self.client.get('/api/v1/events/discover/?category=' + self.category.slug)
        self.assertEqual(
            [item['id'] for item in response.json()['results']], [str(self.events[7].pk)]
        )
        for event in self.events[1:]:
            event.publication_status = Event.PUBLICATION_DRAFT
            event.save()
        self.assertEqual(self.client.get('/api/v1/events/discover/').json()['results'], [])

    def test_ongoing_function_with_future_internal_program_remains_discoverable(self):
        event = self.events[0]
        event.starts_at = timezone.now() - timedelta(days=1)
        event.ends_at = None
        event.save()
        for position in range(2):
            EventScheduleItem.objects.create(
                event=event,
                title=f'Actividad interna {position}',
                starts_at=timezone.now() + timedelta(hours=position + 1),
                position=position,
            )
        response = self.client.get('/api/v1/events/discover/?page_size=50')
        self.assertEqual(response.status_code, 200)
        identifiers = [item['id'] for item in response.json()['results']]
        self.assertEqual(response.json()['count'], 12)
        self.assertEqual(identifiers.count(str(event.pk)), 1)
        event.schedule_items.update(starts_at=timezone.now() - timedelta(hours=1))
        response = self.client.get('/api/v1/events/discover/?page_size=50')
        self.assertEqual(response.json()['count'], 11)
        self.assertNotIn(str(event.pk), [item['id'] for item in response.json()['results']])

    def test_diversity_quotas_defer_rather_than_discard_events(self):
        Event.objects.update(external_organizer_name='Una organización')
        response = self.client.get('/api/v1/events/discover/?page_size=20').json()
        self.assertEqual(len(response['results']), 3)
        self.assertIsNotNone(response['next'])

    @patch('apps.api.discovery.MAX_CANDIDATES', 3)
    def test_candidate_work_is_bounded_and_reported(self):
        body = self.client.get('/api/v1/events/discover/').json()
        self.assertEqual(body['count'], 3)
        self.assertTrue(body['sampled'])

    def test_preference_writes_require_csrf_and_reject_unknown_owner_fields(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(
            client.patch('/api/v1/me/preferences/', {'enabled': True}, format='json').status_code,
            403,
        )
        self.client.force_authenticate(self.user)
        self.assertEqual(
            self.client.patch(
                '/api/v1/me/preferences/', {'user': str(self.other.pk)}, format='json'
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.get('/api/v1/events/discover/?page_size=100000').status_code, 400
        )

    def test_two_guest_sessions_get_independent_mixes(self):
        first = self.client.get('/api/v1/events/discover/').json()
        second = APIClient().get('/api/v1/events/discover/').json()
        self.assertNotEqual(
            [r['id'] for r in first['results']], [r['id'] for r in second['results']]
        )

    def test_page_queries_are_bounded(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/v1/events/discover/')
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(queries), 30)

    def test_expired_snapshots_are_physically_purged(self):
        self.client.get('/api/v1/events/discover/')
        DiscoverySnapshot.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        from io import StringIO

        call_command('purge_discovery_snapshots', stdout=StringIO())
        self.assertFalse(DiscoverySnapshot.objects.exists())

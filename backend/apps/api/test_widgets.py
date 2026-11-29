from datetime import timedelta
from urllib.parse import urlsplit

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Place
from apps.events.models import Event


class PublicWidgetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('widget-editor', 'widget@example.test')
        cls.category = Category.objects.create(name='Teatro')
        for index in range(15):
            event = Event.objects.create(
                title=f'Función pública {index}',
                summary='Prueba',
                description='Prueba',
                starts_at=timezone.now() + timedelta(days=2),
                time_zone='Europe/Paris',
                created_by=cls.user,
                external_organizer_name='Organizador público',
                attendance_mode=Event.ATTENDANCE_ONLINE,
                online_url='https://example.test/online',
                source_url='https://example.test/source',
                publication_status=Event.PUBLICATION_PUBLISHED
                if index < 14
                else Event.PUBLICATION_DRAFT,
            )
            event.categories.add(cls.category)
            if index == 0:
                cls.event = event

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_config_returns_validated_safe_iframe(self):
        response = self.client.get(
            '/api/v1/widgets/config/', {'category': self.category.slug, 'layout': 'grid'}
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.json()['config']['limit'], 6)
        code = response.json()['embed_code']
        self.assertIn('sandbox="allow-popups allow-popups-to-escape-sandbox"', code)
        self.assertIn('&amp;', code)
        parsed = urlsplit(response.json()['embed_url'])
        preview = self.client.get(parsed.path + '?' + parsed.query)
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(len(preview.data['events']), 6)
        self.assertNotIn('Set-Cookie', preview)

    def test_only_public_current_functions_are_visible_and_attributed(self):
        response = self.client.get('/api/v1/widgets/preview/?limit=12')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['events']), 12)
        self.assertNotContains(response, 'Función pública 14')
        self.assertContains(response, 'Organizador público')
        self.assertContains(response, 'Fuente original')
        self.assertContains(response, 'Europe/Paris')
        self.assertNotIn('created_by', response.content.decode())

    def test_withdrawn_events_disappear_on_reload_without_cache(self):
        self.event.visibility_status = Event.VISIBILITY_REMOVED
        self.event.save()
        response = self.client.get('/api/v1/widgets/preview/')
        self.assertNotContains(response, 'Función pública 0')
        self.assertEqual(response['Cache-Control'], 'no-store')

    def test_only_widget_allows_framing(self):
        response = self.client.get('/api/v1/widgets/preview/')
        self.assertNotIn('X-Frame-Options', response)
        self.assertIn('frame-ancestors *', response['Content-Security-Policy'])
        self.assertIn("default-src 'none'", response['Content-Security-Policy'])
        self.assertEqual(self.client.get('/esquema/')['X-Frame-Options'], 'DENY')
        self.assertEqual(self.client.post('/api/v1/widgets/config/', {}).status_code, 405)

    def test_configuration_limits_and_escaping(self):
        for params in (
            {'limit': 1000},
            {'days': 999},
            {'layout': '<script>'},
            {'q': 'a' * 121},
            {'user': 'private'},
            {'images': 'wrong'},
        ):
            self.assertEqual(
                self.client.get('/api/v1/widgets/config/', params).status_code, 400, params
            )
        self.assertEqual(self.client.get('/api/v1/widgets/preview/?limit=1000').status_code, 400)
        self.event.title = '<script>alert(1)</script>'
        self.event.save()
        response = self.client.get('/api/v1/widgets/preview/')
        self.assertNotContains(response, '<script>alert(1)</script>')
        self.assertContains(response, '&lt;script&gt;alert(1)&lt;/script&gt;')

    def test_empty_state_and_options_are_usable(self):
        response = self.client.get('/api/v1/widgets/preview/?q=sin-coincidencias')
        self.assertContains(response, 'No hay eventos publicados')
        self.assertEqual(self.client.options('/api/v1/widgets/config/').status_code, 200)

    def test_selected_functions_preserve_order_and_recheck_publication(self):
        events = list(Event.objects.order_by('title'))
        first, second = events[2], events[1]
        draft = Event.objects.get(publication_status=Event.PUBLICATION_DRAFT)
        ids = ','.join(str(event.pk) for event in [first, draft, second])
        response = self.client.get('/api/v1/widgets/preview/', {'event_ids': ids})
        self.assertEqual(
            [item['id'] for item in response.data['events']], [str(first.pk), str(second.pk)]
        )
        first.visibility_status = Event.VISIBILITY_REMOVED
        first.save()
        response = self.client.get('/api/v1/widgets/preview/', {'event_ids': ids})
        self.assertEqual([item['id'] for item in response.data['events']], [str(second.pk)])
        for value in (
            'invalid',
            f'{second.pk},{second.pk}',
            ','.join(str(event.pk) for event in events[:13]),
        ):
            self.assertEqual(
                self.client.get('/api/v1/widgets/config/', {'event_ids': value}).status_code, 400
            )

    def test_django_studio_builds_matching_preview_and_code_without_private_events(self):
        response = self.client.get('/widgets/')
        self.assertContains(response, '<h1>Comparte la cultura</h1>', html=True)
        self.assertContains(response, 'Actualizar vista previa')
        self.assertNotContains(response, 'Función pública 14')
        response = self.client.get(
            '/widgets/', {'event_ids': [str(self.event.pk)], 'q': '', 'limit': 1, 'layout': 'grid'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['config']['event_ids'], [str(self.event.pk)])
        self.assertIn(str(self.event.pk), response.context['embed_url'])
        self.assertEqual(response['X-Frame-Options'], 'DENY')
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertEqual(self.client.get('/widgets/?limit=999').status_code, 400)
        place = Place.objects.create(name='Sala de prueba seleccionable', country_code='FR')
        self.event.place = place
        self.event.attendance_mode = Event.ATTENDANCE_OFFLINE
        self.event.save()
        response = self.client.get(
            '/widgets/',
            {
                'place': str(place.pk),
                'attendance_mode': Event.ATTENDANCE_OFFLINE,
                'category': self.category.slug,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['config']['place'], str(place.pk))
        self.assertContains(response, f'value="{place.pk}" selected')
        self.assertEqual(len(response.context['event_choices']), 1)

    def test_public_list_selection_remains_paginated_and_hides_private_events(self):
        private = Event.objects.get(title='Función pública 14')
        response = self.client.get(
            '/api/v1/events/', {'event_ids': f'{self.event.pk},{private.pk}', 'page_size': 1}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(self.event.pk))
        self.event.visibility_status = Event.VISIBILITY_REMOVED
        self.event.save()
        response = self.client.get('/api/v1/events/', {'event_ids': str(self.event.pk)})
        self.assertEqual(response.data['results'], [])

    def test_public_list_selection_rejects_invalid_or_duplicate_ids(self):
        for value in (
            'invalid',
            f'{self.event.pk},{self.event.pk}',
            ','.join([str(self.event.pk)] * 13),
        ):
            response = self.client.get('/api/v1/events/', {'event_ids': value})
            self.assertEqual(response.status_code, 400)

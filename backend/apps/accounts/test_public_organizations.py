"""Public identity, role-correct agenda and withdrawal gates, using isolated test fixtures."""

import json
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from zoneinfo import ZoneInfo

import yaml
from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import include, path
from django.utils import timezone
from jsonschema import Draft202012Validator
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import OrganizationMembership, OrganizationProfile, User
from apps.accounts.public_organizations import public_website
from apps.catalog.models import ExternalIdentity
from apps.catalog.services.wikidata import review
from apps.events.models import Event, EventScheduleItem
from radar_api.urls import core_patterns


class PrefixURLs:
    urlpatterns = [path('backend/', include(core_patterns))]


class PublicOrganizationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('private-fixture-owner', 'private-fixture@example.test')
        cls.org = OrganizationProfile.objects.create(
            official_name='FICTICIA · Organización A',
            description='Biografía pública',
            contact_email='private-contact@example.test',
            is_verified=True,
            website='https://example.test/official',
        )
        cls.other = OrganizationProfile.objects.create(
            official_name='FICTICIA · Organización B',
            contact_email='private-other@example.test',
            is_verified=True,
        )
        cls.hidden = OrganizationProfile.objects.create(
            official_name='FICTICIA · Organización pendiente',
            contact_email='private-hidden@example.test',
        )
        OrganizationMembership.objects.create(organization=cls.org, user=cls.user, role='admin')
        cls.organized = cls.event('FICTICIA · Organiza', organizer=cls.org, publisher=cls.other)
        cls.shared = cls.event('FICTICIA · Difunde', organizer=cls.other, publisher=cls.org)
        cls.both = cls.event('FICTICIA · Ambos', organizer=cls.org, publisher=cls.org)
        cls.unrelated = cls.event('FICTICIA · Ajeno', organizer=cls.other, publisher=cls.other)
        cls.past = cls.event(
            'FICTICIA · Pasado', organizer=cls.org, starts_at=timezone.now() - timedelta(days=3)
        )
        cls.ongoing = cls.event(
            'FICTICIA · En curso',
            organizer=cls.org,
            starts_at=timezone.now() - timedelta(days=2),
            ends_at=timezone.now() + timedelta(hours=1),
        )
        cls.program = cls.event(
            'FICTICIA · Programa futuro',
            organizer=cls.org,
            starts_at=timezone.now() - timedelta(days=2),
        )
        EventScheduleItem.objects.create(
            event=cls.program,
            title='FICTICIA · Sesión futura',
            starts_at=timezone.now() + timedelta(days=1),
        )
        cls.draft = cls.event(
            'FICTICIA · Privado', organizer=cls.org, publication_status=Event.PUBLICATION_DRAFT
        )
        cls.removed = cls.event(
            'FICTICIA · Retirado', organizer=cls.org, visibility_status=Event.VISIBILITY_REMOVED
        )
        cls.parent = cls.event(
            'FICTICIA · Serie privada',
            organizer=cls.org,
            event_kind=Event.KIND_SERIES,
            publication_status=Event.PUBLICATION_DRAFT,
        )
        cls.child = cls.event('FICTICIA · Hijo privado', organizer=cls.org, parent=cls.parent)
        cls.cancelled = cls.event(
            'FICTICIA · Cancelado', organizer=cls.org, event_status=Event.STATUS_CANCELLED
        )
        cls.series = cls.event(
            'FICTICIA · Serie pública', organizer=cls.org, event_kind=Event.KIND_SERIES
        )
        cls.spec = yaml.safe_load((settings.BASE_DIR / 'openapi.yaml').read_text())

    @classmethod
    def event(cls, title, **values):
        defaults = dict(
            title=title,
            summary='Resumen de prueba',
            description='Descripción de prueba',
            starts_at=timezone.now() + timedelta(days=3),
            time_zone='Europe/Paris',
            created_by=cls.user,
            publication_status=Event.PUBLICATION_PUBLISHED,
            source_url='https://example.test/event',
            attendance_mode=Event.ATTENDANCE_ONLINE,
            online_url='https://example.test/online',
        )
        return Event.objects.create(**(defaults | values))

    def setUp(self):
        cache.clear()
        self.api = APIClient()
        self.base = f'/api/v1/organizations/{self.org.slug}/'
        self.page = f'/organizaciones/{self.org.slug}/'

    def test_empty_biography_has_page_metadata_without_inventing_schema_description(self):
        response = self.client.get(f'/organizaciones/{self.other.slug}/')
        self.assertContains(response, 'Consulta la programación pública de esta organización')
        self.assertNotContains(response, '<meta name="description" content="">')
        schema = self.api.get(f'/api/v1/organizations/{self.other.slug}/schema/').json()
        self.assertNotIn('description', schema)

    def ids(self, **query):
        response = self.api.get(self.base + 'events/', query)
        self.assertEqual(response.status_code, 200, response.content)
        return [item['id'] for item in response.json()['results']]

    def test_roles_do_not_duplicate_or_assign_unrelated_events(self):
        organized = self.ids(role='organizer')
        shared = self.ids(role='publisher')
        combined = self.ids()
        self.assertIn(str(self.organized.pk), organized)
        self.assertNotIn(str(self.shared.pk), organized)
        self.assertEqual(set(shared), {str(self.shared.pk), str(self.both.pk)})
        self.assertEqual(set(combined), set(organized) | set(shared))
        self.assertEqual(combined.count(str(self.both.pk)), 1)
        self.assertNotIn(str(self.unrelated.pk), combined)
        self.assertIn(str(self.cancelled.pk), combined)

    def test_upcoming_and_past_are_complementary_for_ongoing_and_internal_program(self):
        future = set(self.ids())
        past = set(self.ids(period='past'))
        self.assertIn(str(self.ongoing.pk), future)
        self.assertIn(str(self.program.pk), future)
        self.assertNotIn(str(self.past.pk), future)
        self.assertEqual(past, {str(self.past.pk)})
        self.assertFalse(future & past)
        self.assertEqual(set(self.ids(period='all')), future | past)

    def test_search_filters_events_instead_of_organization_name(self):
        self.assertEqual(self.ids(q='Difunde'), [str(self.shared.pk)])
        self.assertEqual(self.ids(q='NO_MATCH'), [])

    def test_nonpublic_events_and_ancestors_are_absent_even_with_owner_session(self):
        anonymous = self.api.get(self.base + 'events/').json()
        self.api.force_authenticate(self.user)
        self.assertEqual(self.api.get(self.base + 'events/').json(), anonymous)
        for event in (self.draft, self.removed, self.child):
            self.assertNotIn(str(event.pk), json.dumps(anonymous))
        self.assertEqual(self.ids(event_kind='series'), [str(self.series.pk)])

    def test_invalid_queries_and_missing_pages_fail(self):
        for query in (
            {'role': 'owner'},
            {'period': 'future'},
            {'event_kind': 'fake'},
            {'q': 'x' * 121},
        ):
            with self.subTest(query=query):
                self.assertEqual(self.api.get(self.base + 'events/', query).status_code, 400)
                self.assertEqual(self.client.get(self.page, query).status_code, 400)
        for query in ({'page': '999999'}, {'page': '0'}, {'page': 'nan'}):
            self.assertEqual(self.api.get(self.base + 'events/', query).status_code, 404)
            self.assertEqual(self.client.get(self.page, query).status_code, 404)

    def test_pagination_is_stable_and_retains_filters(self):
        first = self.api.get(
            self.base + 'events/', {'period': 'all', 'role': 'organizer', 'page_size': 1}
        ).json()
        self.assertIsNotNone(first['next'])
        self.assertIn('role=organizer', first['next'])
        second = self.api.get(first['next']).json()
        self.assertNotEqual(first['results'][0]['id'], second['results'][0]['id'])
        initial_count = self.api.get(self.base + 'events/').json()['count']
        for index in range(105):
            self.event(f'FICTICIA · Límite {index}', organizer=self.org)
        oversized = self.api.get(self.base + 'events/', {'page_size': 10000}).json()
        self.assertEqual(oversized['count'], initial_count + 105)
        self.assertEqual(len(oversized['results']), 100)
        self.assertIsNotNone(oversized['next'])

    def test_private_fields_do_not_appear_in_any_public_representation(self):
        responses = [
            self.api.get(self.base),
            self.api.get(self.base + 'events/'),
            self.api.get(self.base + 'schema/'),
            self.client.get(self.page),
        ]
        for response in responses:
            self.assertEqual(response.status_code, 200)
            for private in (
                'private-contact@example.test',
                'private-fixture@example.test',
                'private-fixture-owner',
                'created_by',
                'verified_email_digest',
                'membership_id',
            ):
                self.assertNotIn(private, response.content.decode())
            self.assertEqual(response['Cache-Control'], 'no-store')

    def test_unverified_and_revoked_profiles_disappear_everywhere(self):
        for org in (self.hidden, self.org):
            if org == self.org:
                org.is_verified = False
                org.save(update_fields=['is_verified', 'updated_at'])
            for route in (
                f'/api/v1/organizations/{org.slug}/',
                f'/api/v1/organizations/{org.slug}/events/',
                f'/api/v1/organizations/{org.slug}/schema/',
                f'/organizaciones/{org.slug}/',
                f'/og/organizations/{org.slug}.png',
            ):
                missing = self.client.get(route)
                self.assertEqual(missing.status_code, 404, route)
                self.assertEqual(missing['Cache-Control'], 'no-store')
            self.assertNotContains(self.client.get('/sitemap-organizations.xml'), org.slug)
        self.assertNotIn(self.org.slug, json.dumps(self.api.get('/api/v1/organizations/').json()))

    def test_public_urls_and_jsonld_match_authoritative_contract(self):
        body = self.api.get(self.base).json()
        schema = self.spec['components']['schemas']['Organization']
        self.assertEqual(list(Draft202012Validator(schema).iter_errors(body)), [])
        self.assertTrue(body['public_url'].endswith(self.page))
        self.assertTrue(body['events_url'].endswith(self.base + 'events/'))
        linked = self.api.get(body['schema_url'])
        self.assertEqual(linked['Content-Type'], 'application/ld+json')
        self.assertEqual(
            list(
                Draft202012Validator(
                    self.spec['components']['schemas']['OrganizationSchema']
                ).iter_errors(linked.json())
            ),
            [],
        )
        self.assertEqual(linked.json()['@id'], f'urn:uuid:{self.org.pk}')
        self.assertEqual(linked.json()['sameAs'], [])
        page_schema = self.spec['paths']['/organizations/{slug}/events/']['get']['responses'][
            '200'
        ]['content']['application/json']['schema']
        validation = Draft202012Validator(
            {'allOf': [page_schema], 'components': self.spec['components']}
        )
        self.assertEqual(list(validation.iter_errors(self.api.get(body['events_url']).json())), [])
        event = self.api.get(f'/api/v1/events/{self.both.slug}/').json()
        self.assertEqual(event['organizer']['public_url'], body['public_url'])
        self.assertEqual(event['publisher']['public_url'], body['public_url'])

    def test_html_is_usable_without_javascript_and_metadata_is_canonical(self):
        page = self.client.get(self.page)
        self.assertContains(page, self.organized.title)
        self.assertContains(page, 'name="role"')
        self.assertContains(page, 'type="application/ld+json"')
        self.assertContains(page, self.org.official_name)
        self.assertContains(page, 'http://testserver' + self.page)
        origin_date = self.organized.starts_at.astimezone(ZoneInfo('Europe/Paris'))
        self.assertContains(page, origin_date.isoformat())
        self.assertContains(page, origin_date.tzname())
        self.assertContains(page, 'index, follow, max-image-preview:large')
        self.assertContains(
            self.client.get(self.page, {'role': 'publisher'}), 'content="noindex, follow"'
        )
        empty = self.client.get(self.page, {'q': 'NO_MATCH'})
        self.assertContains(empty, 'No hay programación para estos filtros')
        self.assertContains(empty, '0 resultados')
        self.assertContains(self.client.get(f'/eventos/{self.both.slug}/'), self.page)

    def test_html_and_script_escape_source_and_disallow_unsafe_website(self):
        self.org.description = '</script><script>alert(11)</script><img src=x onerror=alert(11)>'
        self.org.website = 'javascript:alert(11)'
        self.org.save()
        page = self.client.get(self.page)
        self.assertNotContains(page, '<script>alert(11)</script>')
        self.assertNotContains(page, 'href="javascript:')
        self.assertContains(page, '&lt;script&gt;alert(11)&lt;/script&gt;')
        self.assertEqual(
            json.loads(page.context['schema_json'])['description'], self.org.description
        )
        self.assertIsNone(self.api.get(self.base).json()['website'])
        for url in (
            'javascript:alert(1)',
            'ftp://example.test/file',
            'https://user:pass@example.test/',
            'https://example.test/\npath',
            '',
        ):
            self.assertIsNone(public_website(url))
        self.assertEqual(
            public_website('https://example.test/path?q=1'), 'https://example.test/path?q=1'
        )

    def test_public_surface_rejects_writes(self):
        before = (
            OrganizationProfile.objects.count(),
            Event.objects.count(),
            OrganizationMembership.objects.count(),
        )
        for method in ('post', 'patch', 'put', 'delete'):
            for route in (self.base, self.base + 'events/', self.base + 'schema/', self.page):
                self.assertEqual(
                    getattr(self.api, method)(route, {}, format='json').status_code, 405
                )
        self.assertEqual(
            (
                OrganizationProfile.objects.count(),
                Event.objects.count(),
                OrganizationMembership.objects.count(),
            ),
            before,
        )

    def test_og_is_real_png_and_withdrawal_is_rechecked(self):
        response = self.client.get(f'/og/organizations/{self.org.slug}.png')
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertEqual(Image.open(BytesIO(response.content)).size, (1200, 630))
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.org.is_verified = False
        self.org.save()
        self.assertEqual(self.client.get(f'/og/organizations/{self.org.slug}.png').status_code, 404)

    def test_public_queries_do_not_grow_per_row(self):
        def query_count(path):
            with CaptureQueriesContext(connection) as context:
                self.assertEqual(self.api.get(path).status_code, 200)
            return len(context)

        for index in range(15):
            self.event(f'FICTICIA · Extra {index}', organizer=self.org, publisher=self.org)
            OrganizationProfile.objects.create(
                official_name=f'FICTICIA · Lista {index}', is_verified=True
            )
        self.assertLessEqual(
            query_count(self.base + 'events/?page_size=20')
            - query_count(self.base + 'events/?page_size=1'),
            1,
        )
        self.assertLessEqual(
            query_count('/api/v1/organizations/?page_size=20')
            - query_count('/api/v1/organizations/?page_size=1'),
            1,
        )

    @override_settings(ROOT_URLCONF=PrefixURLs, BACKEND_PATH_PREFIX='/backend')
    def test_urls_and_resources_preserve_backend_prefix(self):
        response = self.api.get('/backend' + self.base)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        for key in ('public_url', 'events_url', 'schema_url'):
            self.assertIn('http://testserver/backend/', body[key])
            self.assertEqual(self.client.get(body[key]).status_code, 200)

    def test_native_profile_languages_are_available(self):
        for language, expected in (
            ('en', 'Verified organization'),
            ('fr', 'Organisation vérifiée'),
            ('pt', 'Organização verificada'),
        ):
            response = self.client.get(self.page, HTTP_ACCEPT_LANGUAGE=language)
            self.assertContains(response, expected)
            self.assertEqual(response['Content-Language'], language)

    def test_group_with_public_future_function_is_upcoming_but_hidden_child_is_not(self):
        group = self.event(
            'FICTICIA · Grupo con futuro',
            organizer=self.org,
            event_kind=Event.KIND_SERIES,
            starts_at=timezone.now() - timedelta(days=20),
        )
        child = self.event('FICTICIA · Función futura', organizer=self.org, parent=group)
        self.assertIn(str(group.pk), self.ids(event_kind='series'))
        self.assertNotIn(str(group.pk), self.ids(event_kind='series', period='past'))
        child.visibility_status = Event.VISIBILITY_REMOVED
        child.save()
        self.assertNotIn(str(group.pk), self.ids(event_kind='series'))
        self.assertIn(str(group.pk), self.ids(event_kind='series', period='past'))

    @patch('apps.catalog.services.wikidata.item', return_value={'id': 'Q123'})
    def test_wikidata_candidate_is_private_until_review_and_withdrawal_is_immediate(self, provider):
        editor = User.objects.create_superuser(
            'ficticio-editor-identidad', 'editor-identidad@example.test', 'unused-test-password'
        )
        identity = ExternalIdentity.objects.create(
            organization=self.org, qid='Q123', source_url='https://example.test/identity'
        )

        def graph():
            return self.api.get(self.base + 'schema/').json()

        stable_id = graph()['@id']
        self.assertEqual(graph()['sameAs'], [])
        self.assertNotContains(self.client.get(self.page), 'https://www.wikidata.org/wiki/Q123')
        review(identity, actor=editor, state='verified', notes='SIMULATED provider; fixture only')
        self.assertEqual(graph()['sameAs'], ['https://www.wikidata.org/wiki/Q123'])
        self.assertContains(self.client.get(self.page), 'https://www.wikidata.org/wiki/Q123')
        self.assertEqual(graph()['@id'], stable_id)
        review(identity, actor=editor, state='withdrawn')
        self.assertEqual(graph()['sameAs'], [])
        self.assertNotContains(self.client.get(self.page), 'https://www.wikidata.org/wiki/Q123')
        self.assertTrue(provider.called)

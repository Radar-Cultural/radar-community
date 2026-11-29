from datetime import timedelta
from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import urlsplit

import yaml
from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from jsonschema import Draft202012Validator, FormatChecker

from apps.accounts.models import User
from apps.events.models import Event


class MicrodataReader(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.scopes = []
        self.values = []
        self.feed(html)

    def handle_starttag(self, tag, attributes):
        data = dict(attributes)
        if 'itemscope' in data:
            self.scopes.append(data)
        if 'itemprop' in data:
            self.values.append((data['itemprop'], data.get('content', data.get('href'))))


class PublicExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('file-editor', 'file-editor@example.test')
        cls.spec = yaml.safe_load((settings.BASE_DIR / 'openapi.yaml').read_text())

    def setUp(self):
        cache.clear()

    def event(self, title='DEMO · Archivo de prueba', **extra):
        fields = {
            'title': title,
            'summary': 'Prueba aislada',
            'description': 'Descripción de prueba',
            'created_by': self.user,
            'starts_at': timezone.now() + timedelta(days=3),
            'time_zone': 'Europe/Paris',
            'external_organizer_name': 'Organización ficticia',
            'source_url': 'https://example.test/fuente',
            'attendance_mode': Event.ATTENDANCE_ONLINE,
            'online_url': 'https://example.test/visita',
            'publication_status': Event.PUBLICATION_PUBLISHED,
        }
        fields.update(extra)
        return Event.objects.create(**fields)

    def download(self, query=None, path='/api/v1/exports/events.jsonld'):
        response = self.client.get(path, query or {})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        errors = list(
            Draft202012Validator(
                {
                    '$ref': '#/components/schemas/PublicEventExportPage',
                    'components': self.spec['components'],
                },
                format_checker=FormatChecker(),
            ).iter_errors(body)
        )
        self.assertEqual(errors, [], '\n'.join(error.message for error in errors))
        self.assertEqual(response['Content-Type'], 'application/ld+json')
        self.assertIn('attachment;', response['Content-Disposition'])
        self.assertEqual(response['Cache-Control'], 'no-store')
        return body

    def test_pages_include_groupings_once_and_match_canonical_identity(self):
        parent = self.event('DEMO · Serie', event_kind=Event.KIND_SERIES)
        child = self.event(parent=parent)
        page = self.download({'page_size': 1})
        exported = [page['dataFeedElement'][0]['item']]
        ids = [page['dataFeedElement'][0]['item']['@id']]
        next_url = page['hydra:view']['hydra:next']
        self.assertIsNotNone(next_url)
        parsed = urlsplit(next_url)
        page = self.download(path=parsed.path + '?' + parsed.query)
        exported.append(page['dataFeedElement'][0]['item'])
        ids += [page['dataFeedElement'][0]['item']['@id']]
        self.assertCountEqual(ids, [f'urn:uuid:{parent.pk}', f'urn:uuid:{child.pk}'])
        self.assertIsNone(page['hydra:view']['hydra:next'])
        for event in (parent, child):
            canonical = self.client.get(f'/api/v1/events/{event.slug}/schema/').json()
            item = next(value for value in exported if value['@id'] == canonical['@id'])
            self.assertEqual(item, canonical)

    def test_hidden_ancestors_and_withdrawals_never_leak_into_files(self):
        parent = self.event(event_kind=Event.KIND_SERIES)
        self.event(parent=parent)
        self.event(publication_status=Event.PUBLICATION_DRAFT)
        self.assertEqual(len(self.download()['dataFeedElement']), 2)
        parent.publication_status = Event.PUBLICATION_ARCHIVED
        parent.save()
        self.assertEqual(self.download()['dataFeedElement'], [])

    def test_permissions_are_per_component_without_an_assumed_global_license(self):
        event = self.event(
            description_license=Event.DESCRIPTION_PERMISSION,
            image_url='https://example.test/protected.jpg',
            include_image_in_open_data=False,
        )
        body = self.download()
        self.assertNotIn('license', body)
        item = body['dataFeedElement'][0]['item']
        self.assertNotIn('image', item)
        self.assertNotIn('license', item['subjectOf'][1])
        self.assertEqual(item['subjectOf'][0]['url'], event.source_url)
        self.assertNotIn('created_by', str(body))
        self.assertNotIn(self.user.email, str(body))

    def test_invalid_or_duplicate_parameters_and_cursors_fail_bounded(self):
        for query in (
            'page_size=0',
            'page_size=51',
            'page_size=-1',
            'page_size=1.2',
            'page_size=99999999999999999',
            'page_size=1&page_size=2',
            'cursor=bad',
            'q=secret',
        ):
            with self.subTest(query=query):
                response = self.client.get('/api/v1/exports/events.jsonld?' + query)
                self.assertEqual(response.status_code, 400)

    def test_cursor_is_size_origin_and_expiry_bound(self):
        for index in range(2):
            self.event(f'DEMO · Archivo {index}')
        page = self.download({'page_size': 1})
        parsed = urlsplit(page['hydra:view']['hydra:next'])
        path = parsed.path + '?' + parsed.query
        self.assertEqual(self.client.get(path + '&page_size=2').status_code, 400)
        self.assertEqual(self.client.get(path, HTTP_HOST='localhost').status_code, 400)
        with patch('django.core.signing.time.time', return_value=timezone.now().timestamp() + 3601):
            self.assertEqual(self.client.get(path).status_code, 400)

    def test_empty_file_is_valid_and_read_only(self):
        self.assertEqual(self.download()['dataFeedElement'], [])
        self.assertEqual(self.client.post('/api/v1/exports/events.jsonld', {}).status_code, 405)

    def test_microdata_matches_public_jsonld_and_escapes_active_text(self):
        event = self.event(title='DEMO · <img src=x onerror=alert(1)>')
        response = self.client.get(f'/eventos/{event.slug}/')
        schema = self.client.get(f'/api/v1/events/{event.slug}/schema/').json()
        reader = MicrodataReader(response.content.decode())
        root = reader.scopes[0]
        self.assertEqual(root['itemid'], schema['@id'])
        self.assertEqual(root['itemtype'], 'https://schema.org/' + schema['@type'])
        self.assertIn(('name', schema['name']), reader.values)
        self.assertIn(('startDate', schema['startDate']), reader.values)
        self.assertIn(('eventStatus', schema['eventStatus']), reader.values)
        self.assertContains(
            response, '<a href="https://creativecommons.org/publicdomain/zero/1.0/"'
        )
        self.assertNotContains(response, '<img src=x onerror=alert(1)>')
        event.publication_status = Event.PUBLICATION_DRAFT
        event.save()
        self.assertEqual(self.client.get(f'/eventos/{event.slug}/').status_code, 404)

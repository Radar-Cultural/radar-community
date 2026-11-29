from unittest.mock import patch

from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import ExternalIdentity, Place
from apps.catalog.services.wikidata import ProviderUnavailable, item, review, search, verified_urls


class WikidataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = User.objects.create_superuser(
            'editor', 'editor@example.test', 'unused-test-password'
        )
        cls.user = User.objects.create_user('visitor', 'visitor@example.test')
        cls.place = Place.objects.create(
            name='Foro para pruebas', country_code='MX', wikidata_id='Q999'
        )

    def setUp(self):
        cache.clear()

    def identity(self, **fields):
        values = dict(place=self.place, qid='Q123', source_url='https://example.test/identidad')
        values.update(fields)
        return ExternalIdentity.objects.create(**values)

    def test_legacy_and_suggested_identifiers_are_not_published(self):
        self.identity()
        self.assertEqual(self.place.authority_url, '')
        self.assertEqual(verified_urls(self.place), [])
        self.assertIsNone(APIClient().get(f'/api/v1/places/{self.place.pk}/').json()['same_as'])

    @patch('apps.catalog.services.wikidata.item', return_value={'id': 'Q123'})
    def test_only_editor_can_verify_and_withdraw_an_exact_match(self, mocked):
        identity = self.identity()
        with self.assertRaises(PermissionDenied):
            review(identity, actor=self.user, state='verified')
        self.assertEqual(mocked.call_count, 0)
        review(
            identity, actor=self.editor, state='verified', notes='Fuente e identidad contrastadas.'
        )
        self.assertEqual(verified_urls(self.place), ['https://www.wikidata.org/wiki/Q123'])
        self.assertEqual(identity.decisions.count(), 1)
        review(identity, actor=self.editor, state='withdrawn')
        self.assertEqual(verified_urls(self.place), [])
        self.assertEqual(identity.decisions.count(), 2)

    @patch('apps.catalog.services.wikidata.item', return_value={'id': 'Q123'})
    def test_editing_qid_or_source_requires_new_verification(self, mocked):
        identity = self.identity()
        review(identity, actor=self.editor, state='verified', notes='Identidad contrastada.')
        identity.qid = 'Q456'
        identity.save()
        self.assertEqual(identity.state, 'suggested')
        self.assertEqual(verified_urls(self.place), [])
        self.assertIsNone(identity.reviewed_at)

    def test_only_one_target_can_be_linked(self):
        identity = ExternalIdentity(qid='Q123', source_url='https://example.test/source')
        with self.assertRaises(ValidationError):
            identity.full_clean()

    @patch(
        'apps.catalog.services.wikidata._get',
        return_value={'entities': {'Q123': {'id': 'Q123', 'missing': True}}},
    )
    def test_missing_or_redirected_qid_is_not_verified(self, mocked):
        with self.assertRaises(ValidationError):
            item('Q123')
        mocked.return_value = {'entities': {'Q123': {'id': 'Q456'}}}
        with self.assertRaises(ValidationError):
            item('Q123')
        with self.assertRaises(ValidationError):
            item('https://evil.example.test')
        self.assertEqual(mocked.call_count, 2)

    @patch('apps.catalog.services.wikidata._get')
    def test_ambiguous_search_results_remain_candidates_and_are_cached(self, mocked):
        mocked.side_effect = [
            {'search': [{'id': 'Q123', 'label': 'Foro'}, {'id': 'Q456', 'label': 'Foro'}]},
            {'entities': {}},
        ]
        candidates = search('Foro')
        self.assertEqual(len(candidates), 2)
        self.assertFalse(any(candidate['verified'] for candidate in candidates))
        self.assertEqual(ExternalIdentity.objects.count(), 0)
        self.assertEqual(search('Foro'), candidates)
        self.assertEqual(mocked.call_count, 2)

    @patch('apps.catalog.services.wikidata._get', side_effect=ProviderUnavailable)
    def test_search_is_editorial_and_provider_failure_is_safe(self, mocked):
        client = APIClient()
        path = '/api/v1/editorial/wikidata/search/?q=Foro'
        self.assertEqual(client.get(path).status_code, 403)
        client.force_authenticate(self.user)
        self.assertEqual(client.get(path).status_code, 403)
        self.assertEqual(mocked.call_count, 0)
        client.force_authenticate(self.editor)
        self.assertEqual(client.get(path).status_code, 503)
        self.assertEqual(ExternalIdentity.objects.count(), 0)

    @patch('apps.catalog.services.wikidata._get')
    def test_malformed_provider_shapes_fail_without_publishing_or_caching(self, mocked):
        client = APIClient()
        client.force_authenticate(self.editor)
        responses = [
            [{'search': None}],
            [{'search': {}}],
            [{'search': [None]}],
            [{'search': [{'id': 'Q123'}]}, {'entities': []}],
            [{'search': [{'id': 'Q123'}]}, {'entities': {'Q123': {'claims': None}}}],
            [
                {'search': [{'id': 'Q123'}]},
                {'entities': {'Q123': {'claims': {'P31': [None]}}}},
            ],
        ]
        for payloads in responses:
            with self.subTest(payloads=payloads):
                cache.clear()
                mocked.side_effect = payloads
                response = client.get('/api/v1/editorial/wikidata/search/?q=Foro')
                self.assertEqual(response.status_code, 503)
                self.assertEqual(ExternalIdentity.objects.count(), 0)
        mocked.side_effect = None
        for payload in ({'entities': []}, {'entities': {'Q123': []}}):
            mocked.return_value = payload
            with self.assertRaises(ProviderUnavailable):
                item('Q123')

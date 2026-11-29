from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings


@override_settings(
    PUBLIC_ACCOUNTS_ENABLED=True,
    COMMUNITY_CONTRIBUTIONS_ENABLED=True,
    LEGAL_CONTROLLER_NAME='DEMO responsable para pruebas aisladas',
    LEGAL_CONTROLLER_ADDRESS='DEMO domicilio para pruebas aisladas',
    LEGAL_CONTACT_EMAIL='privacy@example.test',
)
class AccountFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(enforce_csrf_checks=True)

    def csrf(self):
        response = self.client.get('/api/v1/auth/csrf/')
        self.assertEqual(response.status_code, 200)
        return response.json()['csrfToken']

    def test_registration_login_organizer_and_logout_require_csrf(self):
        csrf = self.csrf()
        payload = {
            'username': 'maria',
            'email': 'MARIA@example.org',
            'password': 'UnaFraseLargaYUnica2026!',
            'public_name': 'María',
            'accept_terms': True,
            'privacy_acknowledged': True,
            'terms_version': settings.PUBLICATION_TERMS_VERSION,
            'privacy_version': settings.PRIVACY_NOTICE_VERSION,
        }
        denied = self.client.post(
            '/api/v1/auth/register/', payload, content_type='application/json'
        )
        self.assertEqual(denied.status_code, 403)

        response = self.client.post(
            '/api/v1/auth/register/',
            payload,
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['email'], 'maria@example.org')
        self.assertFalse(response.json()['is_organizer'])
        self.assertEqual(get_user_model().objects.count(), 1)

        me = self.client.get('/api/v1/auth/me/')
        self.assertEqual(me.status_code, 200)
        fresh_csrf = self.csrf()
        response = self.client.post('/api/v1/auth/organizer/', HTTP_X_CSRFTOKEN=fresh_csrf)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['is_organizer'])
        response = self.client.post('/api/v1/auth/logout/', HTTP_X_CSRFTOKEN=fresh_csrf)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get('/api/v1/auth/me/').status_code, 403)

        csrf = self.csrf()
        response = self.client.post(
            '/api/v1/auth/login/',
            {'email': 'maria@example.org', 'password': payload['password']},
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['is_organizer'])

    def test_consent_is_required_and_versions_are_recorded(self):
        payload = {
            'username': 'consent-test',
            'email': 'consent@example.test',
            'password': 'UnaFraseLargaDistinta2026!',
            'accept_terms': False,
            'privacy_acknowledged': True,
            'terms_version': settings.PUBLICATION_TERMS_VERSION,
            'privacy_version': settings.PRIVACY_NOTICE_VERSION,
        }
        csrf = self.csrf()
        self.assertEqual(
            self.client.post(
                '/api/v1/auth/register/',
                payload,
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            ).status_code,
            400,
        )
        self.assertFalse(get_user_model().objects.exists())
        payload['accept_terms'] = True
        payload['privacy_version'] = 'obsolete'
        self.assertEqual(
            self.client.post(
                '/api/v1/auth/register/',
                payload,
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            ).status_code,
            400,
        )
        payload['privacy_version'] = settings.PRIVACY_NOTICE_VERSION
        response = self.client.post(
            '/api/v1/auth/register/',
            payload,
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get()
        self.assertEqual(user.terms_version, settings.PUBLICATION_TERMS_VERSION)
        self.assertIsNotNone(user.terms_accepted_at)
        self.assertEqual(user.privacy_version, settings.PRIVACY_NOTICE_VERSION)
        self.assertIsNotNone(user.privacy_acknowledged_at)

    @override_settings(DEBUG=False, LEGAL_CONTROLLER_ADDRESS='')
    def test_incomplete_legal_profile_closes_registration_and_contributions(self):
        response = self.client.get('/api/v1/auth/capabilities/')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['registration_enabled'])
        self.assertFalse(response.json()['contributions_enabled'])
        self.assertIsNone(response.json()['legal'])
        csrf = self.csrf()
        response = self.client.post(
            '/api/v1/auth/register/', {}, content_type='application/json', HTTP_X_CSRFTOKEN=csrf
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(get_user_model().objects.exists())

    @override_settings(PUBLIC_ACCOUNTS_ENABLED=False)
    def test_registration_is_closed_without_legal_publication(self):
        csrf = self.csrf()
        response = self.client.post(
            '/api/v1/auth/register/',
            {'username': 'maria', 'email': 'maria@example.org', 'password': 'long-password-2026'},
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_username_validation_and_duplicate_race_return_safe_errors(self):
        csrf = self.csrf()
        payload = {
            'username': 'nombre inválido con espacios',
            'email': 'safe@example.test',
            'password': 'FraseFicticiaLarga2026!',
            'accept_terms': True,
            'privacy_acknowledged': True,
            'terms_version': settings.PUBLICATION_TERMS_VERSION,
            'privacy_version': settings.PRIVACY_NOTICE_VERSION,
        }
        response = self.client.post(
            '/api/v1/auth/register/',
            payload,
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(get_user_model().objects.exists())
        payload['username'] = 'valid-user'
        with patch('apps.api.auth_views.User.objects.create_user', side_effect=IntegrityError):
            response = self.client.post(
                '/api/v1/auth/register/',
                payload,
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(get_user_model().objects.exists())
        self.assertEqual(self.client.get('/api/v1/auth/me/').status_code, 403)

    def test_database_rejects_case_variant_duplicates(self):
        User = get_user_model()
        User.objects.create_user(username='CaseUser', email='case@example.test')
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username='caseuser', email='different@example.test')
        self.assertEqual(User.objects.count(), 1)

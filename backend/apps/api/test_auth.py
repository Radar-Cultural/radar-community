from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings


@override_settings(PUBLIC_ACCOUNTS_ENABLED=True, COMMUNITY_CONTRIBUTIONS_ENABLED=True)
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

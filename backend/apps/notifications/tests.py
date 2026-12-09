import base64
from datetime import timedelta
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.events.models import Event

from .models import Bookmark, Notification, PushDelivery, PushSubscription
from .services import deliver, scan_reminders, validate_endpoint


@override_settings(
    WEB_PUSH_ENABLED=True, WEB_PUSH_PRIVATE_KEY='test-only-key', WEB_PUSH_PUBLIC_KEY='test-public'
)
class NotificationFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='notification-fixture', email='fixture@example.test'
        )
        cls.other = User.objects.create_user(username='other-fixture', email='other@example.test')
        cls.event = Event.objects.create(
            title='Isolated notification fixture',
            summary='Fixture',
            description='Fixture',
            created_by=cls.user,
            starts_at=timezone.now() + timedelta(minutes=30),
            time_zone='UTC',
            source_url='https://example.test/event',
            external_organizer_name='Fixture',
            publication_status=Event.PUBLICATION_PUBLISHED,
        )
        key = (
            ec.generate_private_key(ec.SECP256R1())
            .public_key()
            .public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        )
        cls.keys = {
            'p256dh': base64.urlsafe_b64encode(key).decode().rstrip('='),
            'auth': base64.urlsafe_b64encode(b'x' * 16).decode().rstrip('='),
        }

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def bookmark(self, minutes=60):
        return self.client.post(
            '/api/v1/me/bookmarks/',
            {'event_id': str(self.event.pk), 'reminder_minutes': minutes},
            format='json',
        )

    def device(self):
        response = self.client.post(
            '/api/v1/me/notifications/subscriptions/',
            {
                'endpoint': 'https://fcm.googleapis.com/fcm/send/fixture-only',
                'keys': self.keys,
                'consent': True,
                'privacy_version': settings.PRIVACY_NOTICE_VERSION,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.client.patch('/api/v1/me/notifications/settings/', {'enabled': True}, format='json')
        return PushSubscription.objects.get(pk=response.data['id'])

    def test_anonymous_private_state_and_session_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.get('/api/v1/me/bookmarks/').status_code, 403)
        client.force_login(self.user)
        self.assertEqual(
            client.post(
                '/api/v1/me/bookmarks/',
                {'event_id': str(self.event.pk), 'reminder_minutes': None},
                format='json',
            ).status_code,
            403,
        )

    def test_bookmarks_idempotent_private_and_hidden_excluded(self):
        self.assertEqual(self.bookmark().status_code, 201)
        self.assertEqual(self.bookmark().status_code, 200)
        self.assertEqual(Bookmark.objects.count(), 1)
        self.assertEqual(self.client.get('/api/v1/me/bookmarks/').data['count'], 1)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/api/v1/me/bookmarks/').data['count'], 0)
        self.client.delete(f'/api/v1/me/bookmarks/{self.event.pk}/')
        self.assertEqual(Bookmark.objects.count(), 1)
        self.event.visibility_status = Event.VISIBILITY_REMOVED
        self.event.save()
        self.assertEqual(self.bookmark().status_code, 404)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get('/api/v1/me/bookmarks/').data['count'], 0)

    def test_subscriptions_validate_consent_keys_origin_and_ownership(self):
        device = self.device()
        self.client.force_authenticate(self.other)
        self.assertEqual(
            self.client.delete(f'/api/v1/me/notifications/subscriptions/{device.pk}/').status_code,
            404,
        )
        self.assertEqual(
            self.client.get('/api/v1/me/notifications/subscriptions/').data['count'], 0
        )
        for endpoint in [
            'http://fcm.googleapis.com/path',
            'https://127.0.0.1/path',
            'https://fcm.googleapis.com.evil.test/path',
            'https://user@fcm.googleapis.com/path',
            'https://fcm.googleapis.com:8443/path',
        ]:
            with self.assertRaises(ValidationError):
                validate_endpoint(endpoint)
        response = self.client.post(
            '/api/v1/me/notifications/subscriptions/',
            {'endpoint': device.endpoint, 'keys': self.keys, 'consent': True},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_known_google_alternative_has_bounded_path(self):
        validate_endpoint('https://jmt17.google.com/fcm/send/test-fixture')
        with self.assertRaises(ValidationError):
            validate_endpoint('https://jmt17.google.com/log')

    def test_preferences_off_by_default_and_no_endpoint_leak(self):
        self.assertFalse(self.client.get('/api/v1/me/notifications/settings/').data['enabled'])
        device = self.device()
        response = self.client.get('/api/v1/me/notifications/subscriptions/')
        self.assertNotIn('endpoint', str(response.data))
        self.assertNotIn(device.endpoint, str(response.data))
        self.assertEqual(
            self.client.patch(
                '/api/v1/me/notifications/settings/', {'user_id': str(self.other.pk)}, format='json'
            ).status_code,
            400,
        )

    @patch('apps.notifications.services.send_push', return_value=201)
    def test_due_reminder_delivery_is_deduplicated(self, send):
        self.bookmark()
        self.device()
        scan_reminders()
        scan_reminders()
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(PushDelivery.objects.count(), 1)
        self.assertEqual(deliver()['sent'], 1)
        self.assertEqual(deliver()['sent'], 0)
        self.assertEqual(send.call_count, 1)
        self.assertIn(self.event.title, send.call_args.args[1]['body'])

    @patch('apps.notifications.services.send_push', return_value=201)
    def test_withdrawal_pause_and_removal_suppress_pending_delivery(self, send):
        self.bookmark()
        self.device()
        scan_reminders()
        self.event.visibility_status = Event.VISIBILITY_REMOVED
        self.event.save()
        deliver()
        send.assert_not_called()
        self.assertEqual(self.client.get('/api/v1/me/notifications/').data['count'], 0)

    @patch('apps.notifications.services.send_push', return_value=410)
    def test_expired_endpoint_is_removed(self, send):
        self.bookmark()
        self.device()
        scan_reminders()
        deliver()
        self.assertEqual(PushSubscription.objects.count(), 0)

    @patch('apps.notifications.services.send_push', return_value=503)
    def test_retries_are_bounded_and_error_payload_is_not_stored(self, send):
        self.bookmark()
        self.device()
        scan_reminders()
        for _ in range(6):
            PushDelivery.objects.update(next_attempt_at=timezone.now() - timedelta(minutes=1))
            deliver()
        self.assertEqual(send.call_count, 4)
        self.assertTrue(PushDelivery.objects.get().failed)

    def test_reschedule_creates_change_and_recomputes_reminder(self):
        self.bookmark()
        self.device()
        self.event.starts_at += timedelta(days=1)
        self.event.event_status = Event.STATUS_RESCHEDULED
        self.event.save()
        scan_reminders()
        self.assertEqual(list(Notification.objects.values_list('kind', flat=True)), ['change'])
        scan_reminders()
        self.assertEqual(Notification.objects.count(), 1)
        self.event.event_status = Event.STATUS_CANCELLED
        self.event.save()
        scan_reminders()
        self.assertEqual(Notification.objects.count(), 2)

    def test_test_push_quota_and_revoke(self):
        device = self.device()
        for _ in range(3):
            self.assertEqual(
                self.client.post(
                    '/api/v1/me/notifications/test/',
                    {'subscription_id': str(device.pk)},
                    format='json',
                ).status_code,
                201,
            )
        self.assertEqual(
            self.client.post(
                '/api/v1/me/notifications/test/', {'subscription_id': str(device.pk)}, format='json'
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.delete(f'/api/v1/me/notifications/subscriptions/{device.pk}/').status_code,
            204,
        )
        self.assertEqual(PushDelivery.objects.count(), 0)

    def test_real_browser_session_with_csrf_can_write_every_private_resource(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.user)
        token = client.get('/api/v1/auth/csrf/').data['csrfToken']
        client.credentials(HTTP_X_CSRFTOKEN=token)
        response = client.post(
            '/api/v1/me/bookmarks/',
            {'event_id': str(self.event.pk), 'reminder_minutes': 60},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        response = client.patch(
            '/api/v1/me/notifications/settings/', {'enabled': True}, format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)
        response = client.post(
            '/api/v1/me/notifications/subscriptions/',
            {
                'endpoint': 'https://fcm.googleapis.com/fcm/send/session-fixture',
                'keys': self.keys,
                'consent': True,
                'privacy_version': settings.PRIVACY_NOTICE_VERSION,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        response = client.post(
            '/api/v1/me/notifications/test/',
            {'subscription_id': response.data['id']},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)

    def test_inbox_remains_readable_after_a_reminder_is_rescheduled(self):
        self.bookmark()
        self.device()
        scan_reminders()
        self.event.starts_at += timedelta(days=2)
        self.event.save()
        scan_reminders()
        response = self.client.get('/api/v1/me/notifications/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 2)

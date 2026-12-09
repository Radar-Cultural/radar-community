"""Mailboxes/provider are explicit doubles, never real emails or passwords."""

import hashlib
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import (
    AccountChallenge,
    AccountDelivery,
    AccountSecurityQuota,
    DiscoveryPreferences,
    InvitationDelivery,
    MailDailyBudget,
    OrganizationMembership,
    OrganizationProfile,
    User,
)
from apps.accounts.services import account_security as security
from apps.accounts.services import mail, teams
from apps.accounts.test_invitation_mail import MAIL_SETTINGS
from apps.notifications.models import (
    Notification,
    NotificationSettings,
    PushDelivery,
    PushSubscription,
)

SETTINGS = {
    **MAIL_SETTINGS,
    'ACCOUNT_SECURITY_ENABLED': True,
    'PASSWORD_HASHERS': ['django.contrib.auth.hashers.MD5PasswordHasher'],
}
PASSWORD = 'Ficticia_ClaveSegura!8392'
NEW_PASSWORD = 'OtraClaveParaPrueba!4782'
PREFIX = '/api/v1/auth/'


def mailbox(delivery):
    payload = json.loads(mail.configuration().decrypt(delivery.encrypted_payload.encode()))
    token = re.search(r'#(?:verify|reset)=([A-Za-z0-9_-]{43})', payload['text'])
    return token[1] if token else None, payload


def person():
    return User.objects.create_user('security-person', 'security@example.test', PASSWORD)


@override_settings(**SETTINGS)
class AccountSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = person()
        cls.other = User.objects.create_user('security-other', 'other@example.test', PASSWORD)

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def challenge(self, purpose='reset', *, email=None, actor=None, language='es'):
        before = list(AccountDelivery.objects.values_list('pk', flat=True))
        security.request_challenge(
            email=email or self.user.email,
            purpose=purpose,
            actor=actor or (self.user if purpose == 'verify' else None),
            language=language,
        )
        delivery = AccountDelivery.objects.exclude(pk__in=before).get()
        token, payload = mailbox(delivery)
        return delivery.challenge, token, payload

    def reset(self, token, **data):
        return self.client.post(
            PREFIX + 'password-reset/confirm/',
            {
                'token': token,
                'new_password': NEW_PASSWORD,
                'password_confirmation': NEW_PASSWORD,
                **data,
            },
            format='json',
        )

    def test_requests_are_uniform_and_never_return_a_token(self):
        inactive = User.objects.create_user(
            'inactive-security', 'inactive@example.test', PASSWORD, is_active=False
        )
        unusable = User.objects.create_user('unusable-security', 'unusable@example.test')
        responses = []
        for email in [self.user.email, 'unknown@example.test', inactive.email, unusable.email]:
            response = self.client.post(
                PREFIX + 'password-reset/request/', {'email': email}, format='json'
            )
            self.assertEqual(response.status_code, 202)
            self.assertEqual(set(response.data), {'detail'})
            self.assertIn('no-store', response['Cache-Control'])
            responses.append(response.data)
        self.assertTrue(all(value == responses[0] for value in responses))
        self.assertEqual(AccountChallenge.objects.count(), 4)
        self.assertEqual(AccountChallenge.objects.filter(user__isnull=True).count(), 3)
        self.assertEqual(AccountDelivery.objects.count(), 4)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_opaque_encrypted_proofs_are_bound_to_instance_and_language(self):
        item, token, payload = self.challenge(language='fr')
        self.assertEqual(len(token), 43)
        self.assertEqual(item.token_hash, hashlib.sha256(token.encode()).hexdigest())
        delivery = AccountDelivery.objects.get(challenge=item)
        self.assertNotIn(token, delivery.encrypted_payload)
        self.assertNotIn(self.user.email, delivery.encrypted_payload)
        self.assertEqual(payload['to'], [self.user.email])
        self.assertIn('https://radar.example.test/cuenta/#reset=', payload['text'])
        self.assertIn('Récupérez', payload['subject'])
        self.assertNotIn(self.user.username, payload['text'])
        self.assertNotIn(PASSWORD, payload['text'])
        self.assertNotIn(self.user.email, item.email_fingerprint)

    @patch('apps.accounts.services.mail.send')
    def test_unknown_recovery_never_sends_or_reserves_provider_quota(self, send):
        self.challenge(email='unknown@example.test')
        self.assertEqual(mail.deliver_one(), 'cancelled')
        self.assertEqual(MailDailyBudget.objects.get().reserved, 0)
        self.assertEqual(AccountDelivery.objects.get().encrypted_payload, '')
        send.assert_not_called()

    def test_per_recipient_quota_is_atomic_and_opaque(self):
        for _ in range(5):
            response = self.client.post(
                PREFIX + 'password-reset/request/',
                {'email': self.user.email.upper()},
                format='json',
            )
            self.assertEqual(response.status_code, 202)
        self.assertEqual(AccountChallenge.objects.count(), 3)
        self.assertEqual(AccountSecurityQuota.objects.count(), 2)
        self.assertTrue(
            all(
                '@' not in key for key in AccountSecurityQuota.objects.values_list('key', flat=True)
            )
        )

    def test_global_quota_keeps_response_uniform_without_new_proofs(self):
        now = timezone.now()
        key = security.fingerprint('global:' + now.strftime('%Y-%m-%d'), 'quota')
        AccountSecurityQuota.objects.create(
            key=key, used=1000, expires_at=now + timedelta(hours=48)
        )
        for email in [self.user.email, 'absent@example.test']:
            response = self.client.post(
                PREFIX + 'password-reset/request/', {'email': email}, format='json'
            )
            self.assertEqual(response.status_code, 202)
        self.assertFalse(AccountChallenge.objects.exists())

    def test_requesting_again_does_not_invalidate_existing_proof_or_sessions(self):
        first, token, _ = self.challenge()
        self.challenge()
        first.refresh_from_db()
        self.assertIsNone(first.revoked_at)
        self.assertEqual(self.reset(token).status_code, 204)
        self.assertEqual(AccountChallenge.objects.filter(revoked_at__isnull=False).count(), 1)

    def test_verification_requires_same_account_and_cannot_be_used_for_reset(self):
        item, token, _ = self.challenge('verify')
        self.client.force_authenticate(self.other)
        rejected = self.client.post(
            PREFIX + 'email-verification/confirm/', {'token': token}, format='json'
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(rejected.data['errors']['account'][0], security.INVALID)
        self.assertEqual(self.reset(token).status_code, 400)
        self.client.force_authenticate(self.user)
        self.assertEqual(
            self.client.post(
                PREFIX + 'email-verification/confirm/', {'token': token}, format='json'
            ).status_code,
            204,
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.email_verified)
        self.assertEqual(
            self.client.post(
                PREFIX + 'email-verification/confirm/', {'token': token}, format='json'
            ).status_code,
            400,
        )
        item.refresh_from_db()
        self.assertIsNotNone(item.consumed_at)

    def test_verification_request_cannot_target_another_email(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            PREFIX + 'email-verification/request/', {'email': self.other.email}, format='json'
        )
        self.assertEqual(response.status_code, 202)
        delivery = AccountDelivery.objects.get()
        self.assertEqual(mailbox(delivery)[1]['to'], [self.user.email])
        self.assertEqual(delivery.challenge.user_id, self.user.pk)

    def test_weak_mismatched_expired_and_revoked_proofs_change_nothing(self):
        item, token, _ = self.challenge()
        self.assertEqual(
            self.reset(
                token, new_password='12345678', password_confirmation='12345678'
            ).status_code,
            400,
        )
        self.assertEqual(self.reset(token, password_confirmation='Different!9831').status_code, 400)
        item.refresh_from_db()
        self.assertIsNone(item.consumed_at)
        AccountChallenge.objects.filter(pk=item.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(self.reset(token).status_code, 400)
        item, token, _ = self.challenge()
        AccountChallenge.objects.filter(pk=item.pk).update(revoked_at=timezone.now())
        self.assertEqual(self.reset(token).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_email_change_clears_verification_and_invalidates_old_links(self):
        _, verify, _ = self.challenge('verify')
        security.verify_email(verify, actor=self.user)
        self.user.refresh_from_db()
        self.assertTrue(self.user.email_verified)
        _, reset, _ = self.challenge()
        old_email = self.user.email
        self.user.email = 'changed@example.test'
        self.user.save(update_fields=('email',))
        self.user.refresh_from_db()
        self.assertFalse(self.user.email_verified)
        self.assertIsNone(self.user.email_verified_at)
        self.assertEqual(self.reset(reset).status_code, 400)
        self.user.email = old_email
        self.user.save(update_fields=('email',))
        self.assertFalse(self.user.email_verified)
        self.assertFalse(AccountDelivery.objects.exclude(encrypted_payload='').exists())

    def test_external_password_change_also_invalidates_proof(self):
        _, token, _ = self.challenge()
        self.user.set_password('CambioDeAdmin!3175')
        self.user.save(update_fields=('password',))
        self.assertEqual(self.reset(token).status_code, 400)

    def test_reset_invalidates_target_sessions_and_push_but_preserves_other_state(self):
        one, two, other = APIClient(), APIClient(), APIClient()
        one.force_login(self.user)
        two.force_login(self.user)
        other.force_login(self.other)
        preferences = DiscoveryPreferences.objects.create(user=self.user, enabled=True)
        before = DiscoveryPreferences.objects.filter(pk=preferences.pk).values().get()
        organization = OrganizationProfile.objects.create(
            official_name='FICTICIA · Seguridad', is_verified=True
        )
        member = OrganizationMembership.objects.create(
            organization=organization, user=self.user, role='admin'
        )
        NotificationSettings.objects.create(user=self.user, enabled=True)
        subscription = PushSubscription.objects.create(
            user=self.user,
            endpoint_hash='x' * 64,
            endpoint='https://updates.push.services.mozilla.com/fictitious',
            keys={},
            consented_at=timezone.now(),
        )
        note = Notification.objects.create(
            user=self.user, kind='test', fingerprint='fictitious-reset'
        )
        PushDelivery.objects.create(
            notification=note, subscription=subscription, next_attempt_at=timezone.now()
        )
        _, token, _ = self.challenge()
        self.assertEqual(self.reset(token).status_code, 204)
        for client in [one, two, self.client]:
            self.assertEqual(client.get(PREFIX + 'me/').status_code, 403)
        self.assertEqual(other.get(PREFIX + 'me/').status_code, 200)
        self.assertFalse(NotificationSettings.objects.get(user=self.user).enabled)
        self.assertFalse(PushSubscription.objects.filter(user=self.user).exists())
        self.assertFalse(PushDelivery.objects.exists())
        self.assertTrue(Notification.objects.filter(pk=note.pk).exists())
        self.assertEqual(
            DiscoveryPreferences.objects.filter(pk=preferences.pk).values().get(), before
        )
        member.refresh_from_db()
        self.assertTrue(member.is_active)
        self.assertEqual(member.role, 'admin')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        self.assertFalse(self.user.email_verified)
        self.assertEqual(self.reset(token).status_code, 400)

    def test_password_changed_notice_contains_no_password_or_action_token(self):
        item, token, _ = self.challenge()
        security.reset_password(token, password=NEW_PASSWORD, confirmation=NEW_PASSWORD)
        link = AccountDelivery.objects.get(challenge=item, kind='link')
        notice = AccountDelivery.objects.get(challenge=item, kind='password_changed')
        self.assertEqual((link.state, link.encrypted_payload), ('cancelled', ''))
        token_in_notice, payload = mailbox(notice)
        self.assertIsNone(token_in_notice)
        self.assertNotIn(NEW_PASSWORD, payload['text'])
        self.assertNotIn(PASSWORD, payload['text'])
        self.assertNotIn(token, payload['text'])
        with patch(
            'apps.accounts.services.mail.send', return_value=('accepted', 'fictitious-provider', 0)
        ):
            self.assertEqual(mail.deliver_one(), 'accepted')

    def test_delivered_proofs_can_be_confirmed_when_transport_goes_off(self):
        _, verify, _ = self.challenge('verify')
        _, reset, _ = self.challenge()
        with override_settings(TRANSACTIONAL_EMAIL_ENABLED=False):
            security.verify_email(verify, actor=self.user)
            self.assertEqual(self.reset(reset).status_code, 204)
        self.assertEqual(AccountDelivery.objects.get(kind='password_changed').state, 'failed')

    def test_gate_never_blocks_existing_login_or_marks_verification(self):
        _, token, _ = self.challenge()
        with override_settings(ACCOUNT_SECURITY_ENABLED=False):
            self.assertEqual(
                self.client.post(
                    PREFIX + 'password-reset/request/', {'email': self.user.email}, format='json'
                ).status_code,
                503,
            )
            self.assertEqual(self.reset(token).status_code, 503)
            self.assertEqual(
                self.client.post(
                    PREFIX + 'login/',
                    {'email': self.user.email, 'password': PASSWORD},
                    format='json',
                ).status_code,
                200,
            )
            response = self.client.get(PREFIX + 'me/')
            self.assertFalse(response.data['email_verified'])
            self.assertNotIn('verified_email_digest', response.data)
            self.assertNotIn('email_verified_at', response.data)

    def test_csrf_enforced_on_anonymous_requests_confirmation_and_verification(self):
        client = APIClient(enforce_csrf_checks=True)
        _, token, _ = self.challenge()
        self.assertEqual(
            client.post(
                PREFIX + 'password-reset/request/', {'email': self.user.email}, format='json'
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                PREFIX + 'password-reset/confirm/',
                {
                    'token': token,
                    'new_password': NEW_PASSWORD,
                    'password_confirmation': NEW_PASSWORD,
                },
                format='json',
            ).status_code,
            403,
        )
        csrf = client.get(PREFIX + 'csrf/').data['csrfToken']
        self.assertEqual(
            client.post(
                PREFIX + 'password-reset/request/',
                {'email': self.other.email},
                format='json',
                HTTP_X_CSRFTOKEN=csrf,
            ).status_code,
            202,
        )
        client.force_login(self.user)
        self.assertEqual(
            client.post(PREFIX + 'email-verification/request/', {}, format='json').status_code, 403
        )

    @patch('apps.accounts.services.mail.send')
    def test_stale_proofs_and_cleanup_never_send(self, send):
        item, _, _ = self.challenge()
        AccountChallenge.objects.filter(pk=item.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        with override_settings(TRANSACTIONAL_EMAIL_ENABLED=False):
            call_command('purge_account_security', limit=10, stdout=io.StringIO())
        self.assertEqual(AccountDelivery.objects.get().encrypted_payload, '')
        self.assertEqual(AccountDelivery.objects.get().state, 'cancelled')
        send.assert_not_called()

    def test_account_mail_and_invitations_share_budget_without_changing_old_keys(self):
        org = OrganizationProfile.objects.create(
            official_name='FICTICIA · Presupuesto', is_verified=True
        )
        OrganizationMembership.objects.create(user=self.user, organization=org, role='admin')
        teams.invite(
            org.slug, actor=self.user, email=self.other.email, role='editor', delivery='email'
        )
        self.challenge()
        with (
            override_settings(TRANSACTIONAL_EMAIL_DAILY_LIMIT=1),
            patch('apps.accounts.services.mail.send', return_value=('accepted', 'fake', 0)) as send,
        ):
            self.assertEqual(mail.deliver_one(), 'accepted')
            self.assertIsNone(mail.deliver_one())
        self.assertTrue(send.call_args.args[1].startswith('radar-invitation/'))
        self.assertEqual(InvitationDelivery.objects.get().state, 'accepted')
        self.assertEqual(AccountDelivery.objects.get().state, 'queued')

    @patch(
        'apps.accounts.services.mail.send',
        side_effect=[('retry', 'network_error', 60), ('accepted', 'fake', 0)],
    )
    def test_account_retry_preserves_payload_and_idempotency_key(self, send):
        self.challenge()
        self.assertEqual(mail.deliver_one(), 'queued')
        AccountDelivery.objects.update(next_attempt_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(mail.deliver_one(), 'accepted')
        self.assertEqual(send.call_args_list[0], send.call_args_list[1])
        self.assertTrue(send.call_args.args[1].startswith('radar-account/'))

    def test_get_does_not_consume_proofs_and_signup_does_not_accept_verification_input(self):
        item, token, _ = self.challenge()
        self.assertEqual(
            self.client.get(PREFIX + 'password-reset/confirm/', {'token': token}).status_code, 405
        )
        item.refresh_from_db()
        self.assertIsNone(item.consumed_at)
        with override_settings(DEBUG=True, PUBLIC_ACCOUNTS_ENABLED=True):
            from django.conf import settings

            response = self.client.post(
                PREFIX + 'register/',
                {
                    'username': 'ficticio-signup-security',
                    'email': 'signup@example.test',
                    'password': PASSWORD,
                    'accept_terms': True,
                    'privacy_acknowledged': True,
                    'terms_version': settings.PUBLICATION_TERMS_VERSION,
                    'privacy_version': settings.PRIVACY_NOTICE_VERSION,
                    'email_verified': True,
                },
                format='json',
            )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(response.data['email_verified'])

    def test_retention_purges_only_expired_private_security_records(self):
        item, _, _ = self.challenge()
        now = timezone.now()
        AccountChallenge.objects.filter(pk=item.pk).update(
            created_at=now - timedelta(days=8), expires_at=now - timedelta(days=7)
        )
        AccountSecurityQuota.objects.update(expires_at=now - timedelta(seconds=1))
        with override_settings(TRANSACTIONAL_EMAIL_ENABLED=False):
            call_command('purge_account_security', limit=10, stdout=io.StringIO())
        self.assertFalse(AccountChallenge.objects.exists())
        self.assertFalse(AccountDelivery.objects.exists())
        self.assertFalse(AccountSecurityQuota.objects.exists())
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())


@override_settings(**SETTINGS)
class AccountSecurityConcurrencyTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != 'postgresql':
            self.skipTest('PostgreSQL row locks required.')
        self.user = person()

    def run_workers(self, callback, count):
        def work(_):
            close_old_connections()
            try:
                return callback()
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=count) as pool:
            return list(pool.map(work, range(count)))

    def test_single_use_reset_under_concurrent_confirmation(self):
        security.request_challenge(email=self.user.email, purpose='reset')
        token, _ = mailbox(AccountDelivery.objects.get())

        def confirm():
            try:
                security.reset_password(token, password=NEW_PASSWORD, confirmation=NEW_PASSWORD)
                return 'ok'
            except ValidationError:
                return 'unavailable'

        self.assertCountEqual(self.run_workers(confirm, 2), ['ok', 'unavailable'])
        self.assertEqual(AccountDelivery.objects.filter(kind='password_changed').count(), 1)

    def test_recipient_quota_across_workers(self):
        now = timezone.now()
        with patch('apps.accounts.services.account_security.timezone.now', return_value=now):
            self.run_workers(
                lambda: security.request_challenge(email=self.user.email, purpose='reset'), 4
            )
        self.assertEqual(AccountChallenge.objects.count(), 3)
        self.assertEqual(AccountDelivery.objects.count(), 3)


class AccountSecurityMigrationTests(TransactionTestCase):
    def test_migration_preserves_old_credentials_membership_and_outbox_without_verifying(self):
        from django.db.migrations.executor import MigrationExecutor
        from django.db.migrations.operations.fields import AddField
        from django.db.migrations.operations.models import CreateModel

        executor = MigrationExecutor(connection)
        leaves = executor.loader.graph.leaf_nodes()
        before = [('accounts', '0008_invitation_delivery')]
        after = [('accounts', '0009_account_security')]
        try:
            executor.migrate(before)
            historical = executor.loader.project_state(before).apps
            old_user = historical.get_model('accounts', 'User')
            user = old_user.objects.create(
                username='security-legacy',
                email='legacy-security@example.test',
                password='!FICTITIOUS',
                is_active=True,
            )
            org = historical.get_model('accounts', 'OrganizationProfile').objects.create(
                official_name='FICTICIA · Seguridad heredada', slug='ficticia-seguridad-heredada'
            )
            historical.get_model('accounts', 'OrganizationMembership').objects.create(
                user=user, organization=org, role='admin'
            )
            invitation = historical.get_model('accounts', 'OrganizationInvitation').objects.create(
                organization=org,
                email='recipient@example.test',
                role='editor',
                token_hash='d' * 64,
                invited_by=user,
                expires_at=timezone.now() + timedelta(days=1),
            )
            historical.get_model('accounts', 'InvitationDelivery').objects.create(
                invitation=invitation, encrypted_payload='FICTITIOUS migration payload'
            )
            names = [
                'User',
                'OrganizationProfile',
                'OrganizationMembership',
                'OrganizationInvitation',
                'InvitationDelivery',
            ]
            snapshots = {
                name: list(historical.get_model('accounts', name).objects.values())
                for name in names
            }
            executor = MigrationExecutor(connection)
            plan = executor.migration_plan(after)
            self.assertEqual(len(plan), 1)
            self.assertEqual(len(plan[0][0].operations), 5)
            self.assertTrue(
                all(type(op) in (CreateModel, AddField) for op in plan[0][0].operations)
            )
            executor.migrate(after)
            current = executor.loader.project_state(after).apps
            for name in names:
                columns = snapshots[name][0].keys()
                self.assertEqual(
                    list(current.get_model('accounts', name).objects.values(*columns)),
                    snapshots[name],
                )
            current_user = User.objects.get(pk=user.pk)
            self.assertFalse(current_user.email_verified)
            self.assertIsNone(current_user.email_verified_at)
            self.assertEqual(current_user.verified_email_digest, '')
        finally:
            MigrationExecutor(connection).migrate(leaves)

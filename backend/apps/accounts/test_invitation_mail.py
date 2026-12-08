"""Explicit provider doubles; this suite never sends mail."""

import io
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

import requests
from cryptography.fernet import Fernet
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import (
    InvitationDelivery,
    MailDailyBudget,
    OrganizationInvitation,
    OrganizationMembership,
    OrganizationProfile,
    User,
)
from apps.accounts.services import mail, teams

KEY = Fernet.generate_key().decode()
MAIL_SETTINGS = {
    'DEBUG': False,
    'COMMUNITY_CONTRIBUTIONS_ENABLED': True,
    'TRANSACTIONAL_EMAIL_ENABLED': True,
    'TRANSACTIONAL_EMAIL_KEY': KEY,
    'TRANSACTIONAL_EMAIL_PREVIOUS_KEYS': [],
    'RESEND_API_KEY': 'fictitious-provider-key',
    'TRANSACTIONAL_EMAIL_FROM': 'radar@example.test',
    'FRONTEND_ORIGIN': 'https://radar.example.test',
    'TRANSACTIONAL_EMAIL_DAILY_LIMIT': 10,
}


def fixture():
    admin = User.objects.create_user('mail-admin', 'admin@example.test')
    target = User.objects.create_user('mail-target', 'target@example.test')
    outsider = User.objects.create_user('mail-outsider', 'outsider@example.test')
    org = OrganizationProfile.objects.create(
        official_name='FICTICIA · Equipo <script>', is_verified=True
    )
    OrganizationMembership.objects.create(organization=org, user=admin, role='admin')
    return admin, target, outsider, org


@override_settings(**MAIL_SETTINGS)
class InvitationMailTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin, self.target, self.outsider, self.org = fixture()
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.url = f'/api/v1/organizations/{self.org.slug}/invitations/'

    def invite(self, delivery='email'):
        return teams.invite(
            self.org.slug,
            actor=self.admin,
            email=self.target.email,
            role='editor',
            delivery=delivery,
        )

    def test_default_manual_and_unavailable_mail_is_atomic(self):
        with override_settings(TRANSACTIONAL_EMAIL_ENABLED=False):
            response = self.client.post(
                self.url, {'email': self.target.email, 'role': 'editor'}, format='json'
            )
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.data['delivery_status'], 'manual')
            response = self.client.post(
                self.url,
                {'email': self.target.email, 'role': 'editor', 'delivery': 'email'},
                format='json',
            )
            self.assertEqual(response.status_code, 503)
        self.assertEqual(OrganizationInvitation.objects.count(), 1)
        self.assertFalse(InvitationDelivery.objects.exists())

    def test_authorization_precedes_mail_availability_and_validates_email(self):
        self.client.force_authenticate(self.outsider)
        with override_settings(TRANSACTIONAL_EMAIL_ENABLED=False):
            self.assertEqual(
                self.client.post(
                    self.url,
                    {'email': self.target.email, 'role': 'admin', 'delivery': 'email'},
                    format='json',
                ).status_code,
                404,
            )
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self.client.post(
                self.url,
                {'email': 'x\r\nBcc:private@example.test', 'role': 'admin', 'delivery': 'email'},
                format='json',
            ).status_code,
            400,
        )
        self.assertFalse(OrganizationInvitation.objects.exists())

    def test_configuration_fails_closed(self):
        for values in [
            {'FRONTEND_ORIGIN': 'http://unsafe.example.test'},
            {'FRONTEND_ORIGIN': 'https://user:pass@radar.example.test'},
            {'FRONTEND_ORIGIN': 'https://radar.example.test/other'},
            {'FRONTEND_ORIGIN': 'https://radar.example.test:invalid'},
            {'TRANSACTIONAL_EMAIL_KEY': 'bad'},
            {'RESEND_API_KEY': ''},
            {'TRANSACTIONAL_EMAIL_DAILY_LIMIT': 0},
            {'TRANSACTIONAL_EMAIL_DAILY_LIMIT': 101},
            {'TRANSACTIONAL_EMAIL_FROM': 'sender@example.test\r\nBad'},
        ]:
            with self.subTest(fields=list(values)), override_settings(**values):
                self.assertFalse(mail.available())
        self.assertTrue(mail.available())

    def test_payload_encrypted_html_escaped_and_one_recipient(self):
        invitation, token = self.invite()
        item = InvitationDelivery.objects.get(invitation=invitation)
        self.assertNotIn(token, item.encrypted_payload)
        self.assertNotIn(self.target.email, item.encrypted_payload)
        payload = json.loads(mail.configuration().decrypt(item.encrypted_payload.encode()))
        self.assertEqual(payload['to'], [self.target.email])
        self.assertEqual(set(payload), {'from', 'to', 'subject', 'text', 'html'})
        self.assertIn(f'https://radar.example.test/cuenta/#invite={token}', payload['text'])
        self.assertIn('&lt;script&gt;', payload['html'])
        self.assertNotIn('<script>', payload['html'])
        self.assertNotIn(token, str(item))

    def test_private_list_pagination_no_secret_and_permissions(self):
        self.invite()
        self.invite('manual')
        response = self.client.get(self.url, {'page_size': 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 2)
        self.assertEqual(len(response.data['results']), 1)
        self.assertTrue(response.data['next'])
        self.assertEqual(
            set(response.data['results'][0]),
            {'id', 'email', 'role', 'expires_at', 'state', 'delivery_status'},
        )
        self.assertIn('no-store', response['Cache-Control'])
        for user in (self.target, self.outsider):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_expired_state_and_bounded_pending_invitations(self):
        invitation, _ = self.invite('manual')
        OrganizationInvitation.objects.filter(pk=invitation.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(self.client.get(self.url).data['results'][0]['state'], 'expired')
        with patch('apps.accounts.services.teams.OrganizationInvitation.objects.filter') as query:
            query.return_value.count.return_value = 100
            self.assertEqual(
                self.client.post(
                    self.url, {'email': self.target.email, 'role': 'editor'}, format='json'
                ).status_code,
                429,
            )

    def test_cleanup_works_when_contributions_paused_without_promotion(self):
        invitation, _ = self.invite()
        member = OrganizationMembership.objects.create(
            organization=self.org, user=self.target, role='editor'
        )
        with override_settings(COMMUNITY_CONTRIBUTIONS_ENABLED=False):
            self.assertEqual(self.client.get(self.url).status_code, 200)
            self.assertEqual(
                self.client.post(
                    self.url, {'email': self.outsider.email, 'role': 'editor'}, format='json'
                ).status_code,
                403,
            )
            url = f'/api/v1/organizations/{self.org.slug}/members/{member.pk}/'
            self.assertEqual(
                self.client.patch(url, {'action': 'promote'}, format='json').status_code, 403
            )
            self.assertEqual(self.client.delete(f'{self.url}{invitation.pk}/').status_code, 204)
            self.assertEqual(
                self.client.patch(url, {'action': 'revoke'}, format='json').status_code, 200
            )
            self.assertEqual(
                self.client.post(f'/api/v1/organizations/{self.org.slug}/leave/').status_code, 400
            )
        item = InvitationDelivery.objects.get(invitation=invitation)
        self.assertEqual((item.state, item.encrypted_payload), ('cancelled', ''))

    def test_editor_can_leave_when_paused(self):
        OrganizationMembership.objects.create(
            organization=self.org, user=self.target, role='editor'
        )
        self.client.force_authenticate(self.target)
        with override_settings(COMMUNITY_CONTRIBUTIONS_ENABLED=False):
            self.assertEqual(self.client.get(self.url).status_code, 404)
            self.assertEqual(
                self.client.post(f'/api/v1/organizations/{self.org.slug}/leave/').status_code, 204
            )

    def test_accept_cancels_queued_message_and_remains_single_use(self):
        invitation, token = self.invite()
        teams.accept(token, actor=self.target)
        item = InvitationDelivery.objects.get(invitation=invitation)
        self.assertEqual((item.state, item.encrypted_payload), ('cancelled', ''))
        self.client.force_authenticate(self.target)
        self.assertEqual(
            self.client.post(
                '/api/v1/organization-invitations/accept/', {'token': token}, format='json'
            ).status_code,
            400,
        )

    def test_csrf_required_for_cleanup_and_accept(self):
        invitation, token = self.invite()
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.delete(f'{self.url}{invitation.pk}/').status_code, 403)
        client.force_login(self.target)
        self.assertEqual(
            client.post(
                '/api/v1/organization-invitations/accept/', {'token': token}, format='json'
            ).status_code,
            403,
        )

    @patch('apps.accounts.services.mail.send')
    def test_invalid_invitation_never_sends(self, send):
        for reason in ('expired', 'revoked', 'accepted', 'demoted', 'unverified'):
            with self.subTest(reason=reason):
                invitation, _ = self.invite()
                if reason == 'expired':
                    OrganizationInvitation.objects.filter(pk=invitation.pk).update(
                        expires_at=timezone.now() - timedelta(seconds=1)
                    )
                elif reason in ('revoked', 'accepted'):
                    OrganizationInvitation.objects.filter(pk=invitation.pk).update(
                        **{reason + '_at': timezone.now()}
                    )
                elif reason == 'demoted':
                    OrganizationMembership.objects.filter(
                        organization=self.org, user=self.admin
                    ).update(role='editor')
                else:
                    OrganizationProfile.objects.filter(pk=self.org.pk).update(is_verified=False)
                self.assertEqual(mail.deliver_one(), 'cancelled')
                self.assertEqual(
                    InvitationDelivery.objects.get(invitation=invitation).encrypted_payload, ''
                )
                OrganizationMembership.objects.filter(
                    organization=self.org, user=self.admin
                ).update(role='admin')
                OrganizationProfile.objects.filter(pk=self.org.pk).update(is_verified=True)
        send.assert_not_called()

    @patch('apps.accounts.services.mail.send', return_value=('accepted', 'fake-provider-id', 0))
    def test_provider_acceptance_clears_payload_once(self, send):
        invitation, _ = self.invite()
        self.assertEqual(mail.deliver_one(), 'accepted')
        item = InvitationDelivery.objects.get(invitation=invitation)
        self.assertEqual(
            (item.encrypted_payload, item.attempts, item.provider_id), ('', 1, 'fake-provider-id')
        )
        self.assertEqual(
            self.client.get(self.url).data['results'][0]['delivery_status'], 'accepted'
        )
        self.assertIsNone(mail.deliver_one())
        self.assertEqual(send.call_count, 1)

    def test_revocation_during_http_does_not_restore_a_cancelled_delivery(self):
        invitation, _ = self.invite()

        def provider_double(*args):
            teams.revoke_invitation(self.org.slug, actor=self.admin, invitation_id=invitation.pk)
            return 'accepted', 'fake-provider-id', 0

        with patch('apps.accounts.services.mail.send', side_effect=provider_double):
            self.assertEqual(mail.deliver_one(), 'cancelled')
        item = InvitationDelivery.objects.get(invitation=invitation)
        self.assertEqual(
            (item.state, item.encrypted_payload, item.provider_id), ('cancelled', '', '')
        )

    @patch(
        'apps.accounts.services.mail.send',
        side_effect=[('retry', 'network_error', 60), ('accepted', 'fake-provider-id', 0)],
    )
    def test_retry_lost_lease_preserves_payload_and_idempotency(self, send):
        invitation, _ = self.invite()
        self.assertEqual(mail.deliver_one(), 'queued')
        self.assertIsNone(mail.deliver_one())
        InvitationDelivery.objects.filter(invitation=invitation).update(
            state='processing',
            lease_id=uuid.uuid4(),
            lease_until=timezone.now() - timedelta(seconds=1),
        )
        self.assertEqual(mail.deliver_one(), 'accepted')
        self.assertEqual(send.call_args_list[0], send.call_args_list[1])
        self.assertEqual(MailDailyBudget.objects.get().reserved, 2)

    @patch('apps.accounts.services.mail.send')
    def test_retry_window_and_attempt_limit(self, send):
        invitation, _ = self.invite()
        InvitationDelivery.objects.filter(invitation=invitation).update(
            first_attempt_at=timezone.now() - timedelta(hours=23)
        )
        self.assertEqual(mail.deliver_one(), 'failed')
        invitation, _ = self.invite()
        InvitationDelivery.objects.filter(invitation=invitation).update(attempts=6)
        self.assertEqual(mail.deliver_one(), 'failed')
        send.assert_not_called()

    @patch('apps.accounts.services.mail.send', return_value=('accepted', 'fake', 0))
    def test_daily_limit_defers_without_discarding_message(self, send):
        self.invite()
        invitation, _ = self.invite()
        with override_settings(TRANSACTIONAL_EMAIL_DAILY_LIMIT=1):
            self.assertEqual(mail.deliver_one(), 'accepted')
            self.assertIsNone(mail.deliver_one())
        item = InvitationDelivery.objects.get(invitation=invitation)
        self.assertEqual(item.state, 'queued')
        self.assertTrue(item.encrypted_payload)
        self.assertEqual(send.call_count, 1)

    @patch('apps.accounts.services.mail.send')
    def test_key_rotation_and_unreadable_payload_without_network(self, send):
        invitation, _ = self.invite()
        with override_settings(TRANSACTIONAL_EMAIL_KEY=Fernet.generate_key().decode()):
            self.assertEqual(mail.deliver_one(), 'failed')
        self.assertEqual(
            InvitationDelivery.objects.get(invitation=invitation).error_code, 'payload_unreadable'
        )
        send.assert_not_called()
        self.invite()
        with override_settings(
            TRANSACTIONAL_EMAIL_KEY=Fernet.generate_key().decode(),
            TRANSACTIONAL_EMAIL_PREVIOUS_KEYS=[KEY],
        ):
            send.return_value = ('accepted', 'fake', 0)
            self.assertEqual(mail.deliver_one(), 'accepted')

    def test_fixed_transport_headers_timeout_and_error_redaction(self):
        provider_id = str(uuid.uuid4())
        for code, body, expected in [
            (200, {'id': provider_id}, 'accepted'),
            (200, {}, 'retry'),
            (429, {}, 'retry'),
            (503, {}, 'retry'),
            (401, {}, 'failed'),
            (302, {}, 'failed'),
        ]:
            with (
                self.subTest(code=code),
                patch('apps.accounts.services.mail.requests.Session') as factory,
            ):
                session = factory.return_value.__enter__.return_value
                response = session.post.return_value.__enter__.return_value
                response.status_code = code
                response.headers = {'Retry-After': '120'}
                response.iter_content.return_value = [json.dumps(body).encode()]
                self.assertEqual(
                    mail.send({'to': ['target@example.test']}, 'test-key')[0], expected
                )
                args, kwargs = session.post.call_args
                self.assertEqual(args[0], 'https://api.resend.com/emails')
                self.assertFalse(kwargs['allow_redirects'])
                self.assertEqual(kwargs['timeout'], (3, 10))
                self.assertEqual(kwargs['headers']['Idempotency-Key'], 'test-key')
                self.assertFalse(session.trust_env)
        with patch('apps.accounts.services.mail.requests.Session') as factory:
            factory.return_value.__enter__.return_value.post.side_effect = requests.Timeout(
                'PRIVATE DATA'
            )
            self.assertEqual(mail.send({}, 'test-key'), ('retry', 'network_error', 60))

    def test_command_requires_configuration_and_bounded_limit(self):
        output = io.StringIO()
        with override_settings(TRANSACTIONAL_EMAIL_ENABLED=False), self.assertRaises(CommandError):
            call_command('deliver_transactional_mail', stdout=output)
        with self.assertRaises(CommandError):
            call_command('deliver_transactional_mail', limit=101, stdout=output)
        self.invite()
        with patch('apps.accounts.services.mail.send', return_value=('accepted', 'fake', 0)):
            call_command('deliver_transactional_mail', limit=1, stdout=output)
        self.assertEqual(json.loads(output.getvalue()), {'accepted': 1})

    def test_expired_payload_can_be_purged_with_provider_off(self):
        invitation, _ = self.invite()
        OrganizationInvitation.objects.filter(pk=invitation.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        with override_settings(TRANSACTIONAL_EMAIL_ENABLED=False):
            call_command('purge_invitation_mail', limit=1, stdout=io.StringIO())
        item = InvitationDelivery.objects.get(invitation=invitation)
        self.assertEqual((item.state, item.encrypted_payload), ('cancelled', ''))


@override_settings(**MAIL_SETTINGS)
class InvitationMailConcurrencyTests(TransactionTestCase):
    def test_postgresql_workers_respect_daily_limit(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Row-lock concurrency requires PostgreSQL.')
        admin, target, _, org = fixture()
        for _ in range(2):
            teams.invite(org.slug, actor=admin, email=target.email, role='editor', delivery='email')

        def work():
            close_old_connections()
            try:
                return mail.deliver_one()
            finally:
                connection.close()

        with (
            override_settings(TRANSACTIONAL_EMAIL_DAILY_LIMIT=1),
            patch('apps.accounts.services.mail.send', return_value=('accepted', 'fake', 0)) as send,
            ThreadPoolExecutor(max_workers=2) as workers,
        ):
            results = list(workers.map(lambda _: work(), range(2)))
        self.assertCountEqual(results, ['accepted', None])
        self.assertEqual(send.call_count, 1)
        self.assertEqual(MailDailyBudget.objects.get().reserved, 1)
        self.assertEqual(InvitationDelivery.objects.filter(state='queued').count(), 1)


class InvitationMailMigrationTests(TransactionTestCase):
    def test_existing_accounts_memberships_and_invitations_are_unchanged(self):
        from django.db.migrations.executor import MigrationExecutor
        from django.db.migrations.operations.models import CreateModel

        executor = MigrationExecutor(connection)
        leaves = executor.loader.graph.leaf_nodes()
        before = [('accounts', '0007_user_privacy_acknowledged_at_user_privacy_version')]
        after = [('accounts', '0008_invitation_delivery')]
        try:
            executor.migrate(before)
            historical = executor.loader.project_state(before).apps
            user = historical.get_model('accounts', 'User').objects.create(
                username='legacy-mail',
                email='legacy@example.test',
                password='!disabled',
            )
            org = historical.get_model('accounts', 'OrganizationProfile').objects.create(
                official_name='FICTICIA · Migración',
                slug='ficticia-migracion',
            )
            historical.get_model('accounts', 'OrganizationMembership').objects.create(
                user=user,
                organization=org,
                role='admin',
            )
            historical.get_model('accounts', 'OrganizationInvitation').objects.create(
                organization=org,
                email='target@example.test',
                role='editor',
                invited_by=user,
                token_hash='a' * 64,
                expires_at=timezone.now() + timedelta(days=1),
            )
            names = [
                'User',
                'OrganizationProfile',
                'OrganizationMembership',
                'OrganizationInvitation',
            ]
            snapshots = {
                name: list(historical.get_model('accounts', name).objects.values())
                for name in names
            }
            executor = MigrationExecutor(connection)
            plan = executor.migration_plan(after)
            self.assertEqual(len(plan), 1)
            self.assertTrue(all(isinstance(op, CreateModel) for op in plan[0][0].operations))
            executor.migrate(after)
            current = executor.loader.project_state(after).apps
            for name in names:
                self.assertEqual(
                    list(current.get_model('accounts', name).objects.values()), snapshots[name]
                )
            self.assertEqual(current.get_model('accounts', 'InvitationDelivery').objects.count(), 0)
            self.assertEqual(current.get_model('accounts', 'MailDailyBudget').objects.count(), 0)
        finally:
            MigrationExecutor(connection).migrate(leaves)

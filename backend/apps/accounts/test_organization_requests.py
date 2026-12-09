"""Intake has no authority until independent review; all data here are isolated fixtures."""

import io
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

import yaml
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from jsonschema import Draft202012Validator, FormatChecker
from rest_framework.test import APIClient

from apps.accounts.models import (
    OrganizationAudit,
    OrganizationMembership,
    OrganizationProfile,
    OrganizationRequest,
    OrganizationRequestDecision,
    User,
)
from apps.accounts.services import organization_requests as intake

SETTINGS = dict(
    ORGANIZATION_REQUESTS_ENABLED=True,
    COMMUNITY_CONTRIBUTIONS_ENABLED=True,
    LEGAL_CONTROLLER_NAME='FICTICIO responsable',
    LEGAL_CONTROLLER_ADDRESS='FICTICIO domicilio',
    LEGAL_CONTACT_EMAIL='privacy@example.test',
)
CONTENT = dict(
    kind='create',
    name='FICTICIA · Organización solicitada',
    description='Biografía ficticia del equipo de pruebas.',
    website='https://example.org/',
    affiliation='Soy representante de esta organización ficticia de pruebas.',
    evidence_urls=['https://example.org/equipo'],
)
REVIEW = dict(
    decision='approved',
    feedback='Verificación completada para la prueba ficticia.',
    method='public_sources',
    internal_note='Comprobación ficticia de cuenta y representación en pruebas.',
    sources=['https://example.org/oficial'],
    confirms_identity=True,
    confirms_authority=True,
)


def person(name='request-person', **fields):
    return User.objects.create_user(name, f'{name}@example.test', is_organizer=True, **fields)


@override_settings(**SETTINGS)
class OrganizationRequestTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner, cls.other = person(), person('other-person')
        cls.reviewer = person('reviewer', is_staff=True, is_superuser=True)
        cls.org = OrganizationProfile.objects.create(
            official_name='FICTICIA · Identidad pública',
            is_verified=True,
        )
        cls.hidden = OrganizationProfile.objects.create(
            official_name='FICTICIA · Identidad privada'
        )
        cls.spec = yaml.safe_load((settings.BASE_DIR / 'openapi.yaml').read_text())

    def setUp(self):
        cache.clear()
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.base = '/api/v1/me/organization-requests/'

    def draft(self, **fields):
        return intake.create(self.owner, CONTENT | fields)

    def submitted(self, **fields):
        item = self.draft(**fields)
        return intake.submit(self.owner, item.pk, confirms_accuracy=True, confirms_authority=True)

    def approve(self, item, **fields):
        return intake.decide(item.pk, actor=self.reviewer, **(REVIEW | fields))

    def contract(self, response, name, status=200):
        self.assertEqual(response.status_code, status, response.content)
        validator = Draft202012Validator(
            {'$ref': f'#/components/schemas/{name}', 'components': self.spec['components']},
            format_checker=FormatChecker(),
        )
        self.assertEqual(list(validator.iter_errors(response.json())), [])
        self.assertEqual(response['Cache-Control'], 'no-store')
        return response.json()

    def test_lists_are_bounded_and_do_not_query_each_request_organization(self):
        OrganizationRequest.objects.bulk_create(
            [
                OrganizationRequest(
                    requester=self.owner,
                    organization=self.org,
                    kind='claim',
                    state='withdrawn',
                    name=self.org.official_name,
                    fingerprint='f' * 64,
                )
                for _ in range(151)
            ]
        )
        OrganizationRequest.objects.create(
            requester=self.other, kind='create', name='PRIVATE FOREIGN'
        )
        with CaptureQueriesContext(connection) as queries:
            response = self.api.get(self.base, {'page_size': 1000})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 151)
        self.assertEqual(len(response.data['results']), 100)
        self.assertIsNotNone(response.data['next'])
        self.assertNotIn('PRIVATE FOREIGN', str(response.data))
        self.assertLessEqual(len(queries), 4)

    def test_create_edit_submit_read_contract_does_not_publish_or_grant_team(self):
        body = self.contract(
            self.api.post(self.base, CONTENT, format='json'), 'OrganizationRequest', 201
        )
        url = self.base + body['id'] + '/'
        self.contract(
            self.api.patch(url, {'description': 'Biografía revisada.'}, format='json'),
            'OrganizationRequest',
        )
        body = self.contract(
            self.api.post(
                url + 'submit/',
                {'confirms_accuracy': True, 'confirms_authority': True},
                format='json',
            ),
            'OrganizationRequest',
        )
        self.assertEqual(body['state'], 'submitted')
        self.assertEqual(body['organization'], None)
        self.assertEqual(body['feedback'], '')
        self.assertFalse(OrganizationMembership.objects.filter(user=self.owner).exists())
        self.assertEqual(OrganizationProfile.objects.count(), 2)
        self.contract(self.api.get(self.base), 'PaginatedOrganizationRequests')
        self.contract(self.api.get(url), 'OrganizationRequest')
        item = OrganizationRequest.objects.get(pk=body['id'])
        self.assertEqual(item.terms_version, settings.PUBLICATION_TERMS_VERSION)
        self.assertEqual(item.privacy_version, settings.PRIVACY_NOTICE_VERSION)
        self.assertTrue(item.email_stamp and item.credential_stamp)
        for key in (
            'requester',
            'reviewer',
            'internal_note',
            'sources',
            'email_stamp',
            'credential_stamp',
            'fingerprint',
        ):
            self.assertNotIn(key, body)

    def test_approval_creates_personal_admin_and_reviewed_profile_only(self):
        item = self.approve(self.submitted())
        membership = OrganizationMembership.objects.get(user=self.owner)
        self.assertEqual(membership.role, 'admin')
        self.assertTrue(membership.is_active)
        self.assertIsNone(membership.organization.user_id)
        self.assertTrue(membership.organization.is_verified)
        self.assertEqual(membership.organization.verified_by, self.reviewer)
        self.assertEqual(membership.organization.contact_email, self.owner.email)
        self.assertEqual(OrganizationAudit.objects.get().action, 'organization_request_approved')
        body = self.contract(self.api.get(self.base + str(item.pk) + '/'), 'OrganizationRequest')
        self.assertEqual(body['organization']['id'], str(membership.organization_id))
        self.assertEqual(body['feedback'], REVIEW['feedback'])
        self.assertNotIn(REVIEW['internal_note'], str(body))
        with self.assertRaises(ValidationError):
            self.approve(item)
        self.assertEqual(OrganizationRequestDecision.objects.count(), 1)

    def test_claim_bootstraps_only_public_identity_with_no_team_history(self):
        fields = {k: CONTENT[k] for k in ('affiliation', 'evidence_urls')}
        item = intake.create(self.owner, fields | {'kind': 'claim', 'organization_id': self.org.pk})
        self.assertEqual(item.name, self.org.official_name)
        with self.assertRaises(ValidationError):
            intake.update(self.owner, item.pk, {'name': 'Suplantación'})
        item = intake.submit(self.owner, item.pk, confirms_accuracy=True, confirms_authority=True)
        self.approve(item)
        self.assertEqual(OrganizationMembership.objects.get(user=self.owner).organization, self.org)
        self.assertEqual(OrganizationProfile.objects.count(), 2)

    def test_existing_or_revoked_team_and_legacy_anchor_cannot_be_claimed(self):
        for case in ('active', 'revoked', 'anchor'):
            with self.subTest(case=case):
                org = OrganizationProfile.objects.create(
                    official_name=f'FICTICIA · {case}', is_verified=True
                )
                if case == 'anchor':
                    anchor = person('legacy-anchor', account_type=User.ACCOUNT_ORGANIZATION)
                    org.user = anchor
                    org.save()
                else:
                    OrganizationMembership.objects.create(
                        organization=org, user=self.other, role='admin', is_active=case == 'active'
                    )
                item = intake.create(
                    self.owner,
                    {
                        'kind': 'claim',
                        'organization_id': org.pk,
                        'affiliation': CONTENT['affiliation'],
                        'evidence_urls': CONTENT['evidence_urls'],
                    },
                )
                intake.submit(self.owner, item.pk, confirms_accuracy=True, confirms_authority=True)
                with self.assertRaises(intake.RequestConflict):
                    self.approve(item)
                self.assertFalse(
                    OrganizationMembership.objects.filter(
                        organization=org, user=self.owner
                    ).exists()
                )

    def test_hidden_identity_and_foreign_requests_are_404(self):
        response = self.api.post(
            self.base, {'kind': 'claim', 'organization_id': str(self.hidden.pk)}, format='json'
        )
        self.assertEqual(response.status_code, 404)
        item = self.draft()
        self.api.force_authenticate(self.other)
        url = self.base + str(item.pk) + '/'
        for method, path in (
            ('get', url),
            ('patch', url),
            ('delete', url),
            ('post', url + 'submit/'),
        ):
            response = (
                getattr(self.api, method)(path, {'unexpected': 'value'}, format='json')
                if method in ('patch', 'post')
                else getattr(self.api, method)(path)
            )
            self.assertEqual(response.status_code, 404, response.content)
        self.assertEqual(self.api.get(self.base).data['count'], 0)

    def test_anonymous_and_browser_without_csrf_cannot_write(self):
        self.api.force_authenticate(None)
        self.assertEqual(self.api.get(self.base).status_code, 403)
        api = APIClient(enforce_csrf_checks=True)
        api.force_login(self.owner)
        self.assertEqual(api.post(self.base, CONTENT, format='json').status_code, 403)
        token = api.get('/api/v1/auth/csrf/').data['csrfToken']
        self.assertEqual(
            api.post(self.base, CONTENT, format='json', HTTP_X_CSRFTOKEN=token).status_code, 201
        )

    def test_reception_closed_preserves_own_read_and_withdraw_not_approval(self):
        item = self.submitted()
        url = self.base + str(item.pk) + '/'
        with override_settings(ORGANIZATION_REQUESTS_ENABLED=False):
            self.assertEqual(self.api.get(url).status_code, 200)
            self.assertEqual(self.api.post(self.base, CONTENT, format='json').status_code, 403)
            self.assertEqual(self.api.patch(url, {}, format='json').status_code, 403)
            with self.assertRaises(PermissionDenied):
                self.approve(item)
            self.assertEqual(self.api.delete(url).status_code, 204)
            self.assertEqual(self.api.delete(url).status_code, 204)

    def test_non_diffusor_or_organization_account_cannot_request(self):
        for values in ({'is_organizer': False}, {'account_type': User.ACCOUNT_ORGANIZATION}):
            User.objects.filter(pk=self.owner.pk).update(**values)
            self.owner.refresh_from_db()
            self.assertEqual(self.api.post(self.base, CONTENT, format='json').status_code, 403)
            User.objects.filter(pk=self.owner.pk).update(
                is_organizer=True, account_type=User.ACCOUNT_PERSON
            )

    def test_unconfigured_production_notice_closes_capability(self):
        with override_settings(DEBUG=False, LEGAL_CONTROLLER_NAME=''):
            self.assertFalse(intake.available())
            self.assertFalse(
                self.api.get('/api/v1/auth/capabilities/').data['organization_requests_enabled']
            )

    def test_strict_fields_target_validation_and_no_html_local_urls_secrets(self):
        cases = [
            CONTENT | {'state': 'approved'},
            {'kind': 'claim'},
            CONTENT | {'organization_id': str(self.org.pk)},
            CONTENT | {'name': '<script>alert(1)</script>'},
            CONTENT | {'affiliation': 'javascript:alert(1)'},
            CONTENT | {'website': 'https://127.0.0.1/'},
            CONTENT | {'evidence_urls': ['https://example.org/?token=private']},
            CONTENT | {'evidence_urls': ['https://example.org/#reset=private']},
            CONTENT | {'website': 'https://example.org/?api_key=private'},
            CONTENT | {'evidence_urls': ['http://localhost/a']},
            CONTENT | {'evidence_urls': CONTENT['evidence_urls'] * 2},
        ]
        for fields in cases:
            with self.subTest(fields=fields):
                self.assertEqual(self.api.post(self.base, fields, format='json').status_code, 400)
        self.assertFalse(OrganizationRequest.objects.exists())

    def test_submission_requires_complete_evidence_real_booleans_and_immutable_target(self):
        item = self.draft(affiliation='', evidence_urls=[])
        url = self.base + str(item.pk) + '/'
        for confirms in (
            {'confirms_accuracy': True, 'confirms_authority': True},
            {'confirms_accuracy': 'true', 'confirms_authority': True},
            {'confirms_accuracy': 1, 'confirms_authority': True},
        ):
            self.assertEqual(
                self.api.post(url + 'submit/', confirms, format='json').status_code, 400
            )
        self.assertEqual(self.api.patch(url, {'kind': 'claim'}, format='json').status_code, 400)
        self.api.patch(
            url,
            {'affiliation': CONTENT['affiliation'], 'evidence_urls': CONTENT['evidence_urls']},
            format='json',
        )
        self.assertEqual(
            self.api.post(
                url + 'submit/',
                {'confirms_accuracy': True, 'confirms_authority': True},
                format='json',
            ).status_code,
            200,
        )
        self.assertEqual(
            self.api.patch(url, {'name': 'Cambiar envío'}, format='json').status_code, 400
        )

    def test_duplicate_normalized_requests_conflict_without_disclosing_other_people(self):
        self.draft()
        self.assertEqual(
            self.api.post(
                self.base, CONTENT | {'name': 'FICTICIA · ORGANIZACIÓN SOLICITADA'}, format='json'
            ).status_code,
            409,
        )
        self.assertEqual(intake.create(self.other, CONTENT).requester, self.other)

    def test_creation_and_submission_quotas_survive_withdrawal(self):
        for i in range(10):
            item = self.draft(name=f'FICTICIA · Prueba {i}')
            if i < 5:
                intake.submit(self.owner, item.pk, confirms_accuracy=True, confirms_authority=True)
            intake.withdraw(self.owner, item.pk)
        with self.assertRaises(intake.RequestQuota):
            self.draft(name='FICTICIA · Límite')
        OrganizationRequest.objects.update(created_at=timezone.now() - timedelta(hours=2))
        item = self.draft(name='FICTICIA · Límite envío')
        with self.assertRaises(intake.RequestQuota):
            intake.submit(self.owner, item.pk, confirms_accuracy=True, confirms_authority=True)

    def test_self_review_no_review_permission_and_insufficient_approval_permissions(self):
        item = self.submitted()
        with self.assertRaises(PermissionDenied):
            intake.decide(item.pk, actor=self.owner, **REVIEW)
        self.owner.is_staff = self.owner.is_superuser = True
        self.owner.save()
        with self.assertRaises(PermissionDenied):
            intake.decide(item.pk, actor=self.owner, **REVIEW)
        limited = person('limited-reviewer', is_staff=True)
        from django.contrib.auth.models import Permission

        limited.user_permissions.add(Permission.objects.get(codename='review_organizationrequest'))
        with self.assertRaises(PermissionDenied):
            intake.decide(item.pk, actor=limited, **REVIEW)
        result = intake.decide(
            item.pk,
            actor=limited,
            decision='rejected',
            feedback='Faltan fuentes verificables de representación.',
        )
        self.assertEqual(result.state, 'rejected')
        self.assertFalse(OrganizationMembership.objects.exists())

    def test_approval_requires_human_checks_sources_notes_and_unchanged_credential(self):
        item = self.submitted()
        for data in (
            {'confirms_identity': False},
            {'confirms_authority': False},
            {'method': ''},
            {'sources': []},
            {'internal_note': 'Corto'},
        ):
            with self.subTest(data=data), self.assertRaises(ValidationError):
                self.approve(item, **data)
        original = self.owner.password
        self.owner.set_password('FICTITIOUS-password-test-only')
        self.owner.save()
        with self.assertRaises(ValidationError):
            self.approve(item)
        User.objects.filter(pk=self.owner.pk).update(
            password=original, email='changed@example.test'
        )
        with self.assertRaises(ValidationError):
            self.approve(item)
        self.assertFalse(OrganizationMembership.objects.exists())

    def test_expiry_duplicate_identity_and_target_unverification_stop_approval(self):
        item = self.submitted()
        OrganizationRequest.objects.filter(pk=item.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        with self.assertRaises(ValidationError):
            self.approve(item)
        OrganizationRequest.objects.filter(pk=item.pk).update(
            expires_at=timezone.now() + timedelta(days=1)
        )
        OrganizationProfile.objects.create(
            official_name=CONTENT['name'].replace('FICTICIA', 'ficticia')
        )
        with self.assertRaises(intake.RequestConflict):
            self.approve(item)
        self.assertFalse(OrganizationMembership.objects.exists())

    def test_retention_is_bounded_preserves_team_and_anonymizes_decision(self):
        approved = self.approve(self.submitted())
        draft = self.draft(name='FICTICIA · Borrador antiguo')
        expired = self.submitted(name='FICTICIA · Envío vencido')
        now = timezone.now()
        OrganizationRequest.objects.filter(pk=approved.pk).update(
            closed_at=now - timedelta(days=181), updated_at=now - timedelta(days=181)
        )
        OrganizationRequest.objects.filter(pk=draft.pk).update(updated_at=now - timedelta(days=91))
        OrganizationRequest.objects.filter(pk=expired.pk).update(
            expires_at=now - timedelta(seconds=1)
        )
        call_command('purge_organization_requests', limit=1, stdout=io.StringIO())
        approved.refresh_from_db()
        self.assertEqual(approved.state, 'purged')
        self.assertIsNone(approved.requester)
        self.assertIsNone(approved.organization)
        self.assertFalse(
            approved.affiliation
            or approved.email_stamp
            or approved.evidence_urls
            or approved.terms_version
        )
        self.assertFalse(OrganizationRequestDecision.objects.exists())
        self.assertTrue(OrganizationRequest.objects.filter(pk=draft.pk).exists())
        call_command('purge_organization_requests', limit=10, stdout=io.StringIO())
        self.assertFalse(OrganizationRequest.objects.filter(pk=draft.pk).exists())
        expired.refresh_from_db()
        self.assertEqual(expired.state, 'expired')
        self.assertEqual(
            OrganizationMembership.objects.filter(user=self.owner, is_active=True).count(), 1
        )
        self.assertEqual(OrganizationAudit.objects.count(), 1)
        self.assertEqual(self.api.get(self.base + str(approved.pk) + '/').status_code, 404)

    def test_admin_review_uses_same_service_and_never_edits_request_input(self):
        item = self.submitted()
        self.client.force_login(self.reviewer)
        url = f'/admin/accounts/organizationrequest/{item.pk}/change/'
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(
            url,
            {
                'decision_action': 'approved',
                'response_to_requester': REVIEW['feedback'],
                'verification_method': REVIEW['method'],
                'private_note': REVIEW['internal_note'],
                'reviewed_sources': '\n'.join(REVIEW['sources']),
                'confirms_identity': 'on',
                'confirms_authority': 'on',
                'name': 'UNTRUSTED REPLACEMENT',
                '_save': 'Save',
                'decision-TOTAL_FORMS': '0',
                'decision-INITIAL_FORMS': '0',
                'decision-MIN_NUM_FORMS': '0',
                'decision-MAX_NUM_FORMS': '0',
            },
        )
        self.assertEqual(response.status_code, 302, response.content)
        item.refresh_from_db()
        self.assertEqual(item.state, 'approved')
        self.assertEqual(item.name, CONTENT['name'])
        self.assertNotEqual(item.organization.official_name, 'UNTRUSTED REPLACEMENT')


@override_settings(**SETTINGS)
class OrganizationRequestConcurrencyTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL row and catalog locks.')
        self.owner = person()
        self.reviewer = person('reviewer', is_staff=True, is_superuser=True)

    def workers(self, callback):
        def work(_):
            close_old_connections()
            try:
                return callback()
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(work, range(2)))

    def test_concurrent_duplicate_creation_and_review_are_single_effect(self):
        def create():
            try:
                intake.create(self.owner, CONTENT)
                return 'created'
            except intake.RequestConflict:
                return 'conflict'

        self.assertCountEqual(self.workers(create), ['created', 'conflict'])
        item = OrganizationRequest.objects.get()
        intake.submit(self.owner, item.pk, confirms_accuracy=True, confirms_authority=True)

        def review():
            try:
                intake.decide(item.pk, actor=self.reviewer, **REVIEW)
                return 'approved'
            except ValidationError:
                return 'closed'

        self.assertCountEqual(self.workers(review), ['approved', 'closed'])
        self.assertEqual(OrganizationMembership.objects.count(), 1)
        self.assertEqual(OrganizationAudit.objects.count(), 1)
        self.assertEqual(OrganizationRequestDecision.objects.count(), 1)

    def test_two_people_claiming_same_identity_cannot_both_become_admin(self):
        org = OrganizationProfile.objects.create(
            official_name='FICTICIA · Concurrencia', is_verified=True
        )
        other = person('other-claimant')
        requests = []
        for owner in (self.owner, other):
            item = intake.create(
                owner,
                {
                    'kind': 'claim',
                    'organization_id': org.pk,
                    'affiliation': CONTENT['affiliation'],
                    'evidence_urls': CONTENT['evidence_urls'],
                },
            )
            intake.submit(owner, item.pk, confirms_accuracy=True, confirms_authority=True)
            requests.append(item.pk)

        def review(pk):
            close_old_connections()
            try:
                try:
                    intake.decide(pk, actor=self.reviewer, **REVIEW)
                    return 'approved'
                except intake.RequestConflict:
                    return 'existing-team'
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(review, requests))
        self.assertCountEqual(results, ['approved', 'existing-team'])
        self.assertEqual(OrganizationMembership.objects.filter(organization=org).count(), 1)
        self.assertEqual(OrganizationRequestDecision.objects.count(), 1)

    def test_cross_review_user_locks_do_not_conflict_with_reviewer_foreign_keys(self):
        self.owner.is_staff = self.owner.is_superuser = True
        self.owner.save()
        other = person('other-reviewer', is_staff=True, is_superuser=True)
        pairs = []
        for owner, reviewer in ((self.owner, other), (other, self.owner)):
            item = intake.create(owner, CONTENT | {'name': f'FICTICIA · {owner.username}'})
            intake.submit(owner, item.pk, confirms_accuracy=True, confirms_authority=True)
            pairs.append((item.pk, reviewer))
        barrier = Barrier(2)
        original_lock = intake.lock_event_writes

        def locked():
            barrier.wait(timeout=10)
            original_lock()

        def review(pair):
            close_old_connections()
            try:
                intake.decide(pair[0], actor=pair[1], **REVIEW)
                return 'approved'
            finally:
                connection.close()

        with patch.object(intake, 'lock_event_writes', side_effect=locked):
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(list(pool.map(review, pairs)), ['approved', 'approved'])
        self.assertEqual(OrganizationMembership.objects.count(), 2)
        self.assertEqual(OrganizationRequestDecision.objects.count(), 2)


class OrganizationRequestMigrationTests(TransactionTestCase):
    def test_additive_migration_preserves_legacy_accounts_teams_and_challenges(self):
        from django.db.migrations.executor import MigrationExecutor
        from django.db.migrations.operations.models import AddConstraint, CreateModel

        executor = MigrationExecutor(connection)
        leaves = executor.loader.graph.leaf_nodes()
        before, after = (
            [('accounts', '0009_account_security')],
            [('accounts', '0010_organization_requests')],
        )
        try:
            executor.migrate(before)
            historical = executor.loader.project_state(before).apps
            user = historical.get_model('accounts', 'User').objects.create(
                username='request-legacy',
                email='legacy-request@example.test',
                password='!FICTITIOUS',
                email_verified_at=timezone.now(),
                verified_email_digest='f' * 64,
            )
            org = historical.get_model('accounts', 'OrganizationProfile').objects.create(
                official_name='FICTICIA · Datos heredados de solicitud',
                slug='ficticia-request-legacy',
            )
            historical.get_model('accounts', 'OrganizationMembership').objects.create(
                user=user, organization=org, role='admin'
            )
            challenge = historical.get_model('accounts', 'AccountChallenge').objects.create(
                user=user,
                purpose='verify',
                token_hash='a' * 64,
                email_fingerprint='b' * 64,
                credential_fingerprint='c' * 64,
                expires_at=timezone.now() + timedelta(days=1),
            )
            historical.get_model('accounts', 'AccountDelivery').objects.create(
                challenge=challenge, encrypted_payload='FICTITIOUS payload'
            )
            names = (
                'User',
                'OrganizationProfile',
                'OrganizationMembership',
                'AccountChallenge',
                'AccountDelivery',
            )
            snapshots = {
                name: list(historical.get_model('accounts', name).objects.values())
                for name in names
            }
            executor = MigrationExecutor(connection)
            plan = executor.migration_plan(after)
            self.assertEqual(len(plan), 1)
            self.assertEqual(
                [type(op) for op in plan[0][0].operations],
                [CreateModel, CreateModel, AddConstraint],
            )
            executor.migrate(after)
            current = executor.loader.project_state(after).apps
            for name in names:
                self.assertEqual(
                    list(current.get_model('accounts', name).objects.values()), snapshots[name]
                )
            self.assertFalse(current.get_model('accounts', 'OrganizationRequest').objects.exists())
            self.assertFalse(
                current.get_model('accounts', 'OrganizationRequestDecision').objects.exists()
            )
        finally:
            MigrationExecutor(connection).migrate(leaves)

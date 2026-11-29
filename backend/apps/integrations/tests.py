import io
import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import OrganizationMembership, OrganizationProfile, User
from apps.catalog.models import Category, ExternalIdentity, Place
from apps.events.models import (
    Event,
    EventPublicationDecision,
    EventScheduleItem,
    PublicationAcceptance,
)

from . import services
from .models import (
    EventBinding,
    EventProposal,
    ExchangeLog,
    SiteChange,
    SiteCredential,
)


@override_settings(SITE_INTEGRATIONS_ENABLED=True, COMMUNITY_CONTRIBUTIONS_ENABLED=True)
class SiteIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user('site-owner', 'site-owner@example.test')
        cls.other = User.objects.create_user('other-site-owner', 'other-site-owner@example.test')
        cls.editor = User.objects.create_superuser(
            'site-reviewer', 'site-reviewer@example.test', 'test-only-password'
        )
        cls.org = OrganizationProfile.objects.create(
            official_name='Equipo de pruebas', contact_email='team@example.test', is_verified=True
        )
        cls.other_org = OrganizationProfile.objects.create(
            official_name='Otro equipo', contact_email='other-team@example.test', is_verified=True
        )
        cls.member = OrganizationMembership.objects.create(
            organization=cls.org, user=cls.owner, role='admin'
        )
        OrganizationMembership.objects.create(
            organization=cls.other_org, user=cls.other, role='admin'
        )
        cls.category = Category.objects.create(name='Prueba de integración')

    def setUp(self):
        cache.clear()
        self.integration = services.create(
            self.org.slug, self.owner, 'Sitio de pruebas', 'events.example.com'
        )
        self.integration.verified_at = timezone.now()
        self.integration.save(update_fields=('verified_at',))
        self.credential, self.token = services.issue(
            self.org.slug, self.integration.pk, self.owner, ['events:propose', 'events:sync']
        )
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + self.token)
        self.manager = APIClient()
        self.manager.force_authenticate(self.owner)
        self.base = f'/api/v1/me/organizations/{self.org.slug}/integrations/'
        self.detail = self.base + str(self.integration.pk) + '/'

    def event_input(self, **changes):
        data = {
            'title': 'Función ficticia sólo para prueba',
            'summary': 'Prueba aislada',
            'description': 'Datos ficticios de prueba; nunca programación real.',
            'starts_at': (timezone.now() + timedelta(days=2)).replace(microsecond=0).isoformat(),
            'time_zone': 'UTC',
            'attendance_mode': Event.ATTENDANCE_ONLINE,
            'online_url': 'https://events.example.com/live',
            'source_url': 'https://events.example.com/event',
            'external_organizer_name': 'Organizador citado para prueba',
            'contribution_role': Event.CONTRIBUTION_PUBLIC_SOURCE,
            'category_ids': [str(self.category.pk)],
        }
        data.update(changes)
        return data

    def proposal_input(self, **changes):
        data = {
            'origin_id': 'show-1',
            'revision': 1,
            'action': 'upsert',
            'confirms_accuracy': True,
            'confirms_rights': True,
            'event': self.event_input(),
        }
        data.update(changes)
        return data

    def post(self, data=None):
        return self.client.post(
            '/api/v1/integrations/events/', data or self.proposal_input(), format='json'
        )

    def accept(self, binding=None):
        binding = binding or EventBinding.objects.get(
            integration=self.integration, origin_id='show-1'
        )
        return services.review(
            binding.proposals.latest('revision').pk,
            actor=self.editor,
            accept=True,
            note='Información y derechos contrastados en esta prueba.',
        )

    def test_receipt_is_not_publication_and_editor_can_publish_same_uuid(self):
        result = self.post()
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data['proposal_status'], 'pending_review')
        self.assertIsNone(result.data['event'])
        self.assertEqual(Event.objects.public().count(), 0)
        self.assertEqual(Event.objects.count(), 0)
        self.accept()
        state = self.client.get('/api/v1/integrations/events/show-1/')
        self.assertEqual(state.status_code, 200, state.data)
        self.assertEqual(state.data['catalog_status'], 'public')
        event = Event.objects.get(pk=state.data['event_id'])
        self.assertEqual(state.data['event']['id'], str(event.pk))
        self.assertEqual(EventPublicationDecision.objects.filter(event=event).count(), 2)
        self.assertTrue(
            PublicationAcceptance.objects.filter(
                event=event, confirms_rights=True, confirms_accuracy=True
            ).exists()
        )
        self.assertNotIn('created_by', state.data['event'])

    def test_idempotency_conflicting_payload_and_one_pending_version(self):
        payload = self.proposal_input()
        first = self.post(payload)
        repeated = self.post(payload)
        self.assertEqual((first.status_code, repeated.status_code), (201, 200))
        self.assertEqual(EventProposal.objects.count(), 1)
        payload['event']['title'] = 'Contenido distinto de la misma versión'
        self.assertEqual(self.post(payload).status_code, 409)
        self.assertEqual(self.post(self.proposal_input(revision=2)).status_code, 409)
        self.assertEqual(EventProposal.objects.count(), 1)

    def test_identical_retry_is_stable_after_catalog_changes(self):
        body = self.proposal_input()
        self.assertEqual(self.post(body).status_code, 201)
        self.category.is_active = False
        self.category.save()
        response = self.post(body)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(EventProposal.objects.count(), 1)

    def test_update_keeps_uuid_old_public_content_until_review_and_date_history(self):
        self.assertEqual(self.post().status_code, 201)
        self.accept()
        binding = EventBinding.objects.get(integration=self.integration)
        original_id = binding.event_id
        original = Event.objects.get(pk=original_id)
        changed = self.event_input(
            title='Corrección revisada',
            starts_at=(original.starts_at + timedelta(days=1)).isoformat(),
        )
        response = self.post(
            self.proposal_input(
                revision=2, base_radar_revision=binding.radar_revision, event=changed
            )
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Event.objects.public().get(pk=original_id).title, original.title)
        self.accept(binding)
        binding.refresh_from_db()
        self.assertEqual(binding.event_id, original_id)
        self.assertEqual(binding.event.title, 'Corrección revisada')
        self.assertEqual(binding.event.date_changes.count(), 1)

    def test_site_status_changes_require_review_preserve_uuid_and_reprogramming_history(self):
        self.assertEqual(self.post().status_code, 201)
        self.accept()
        binding = EventBinding.objects.get(integration=self.integration)
        canonical = binding.event_id
        original_start = binding.event.starts_at
        statuses = [
            Event.STATUS_CANCELLED,
            Event.STATUS_POSTPONED,
            Event.STATUS_RESCHEDULED,
            Event.STATUS_SCHEDULED,
        ]
        previous = Event.STATUS_SCHEDULED
        for revision, status in enumerate(statuses, start=2):
            with self.subTest(status=status):
                binding.refresh_from_db()
                event_input = self.event_input(event_status=status)
                if status == Event.STATUS_RESCHEDULED:
                    event_input['starts_at'] = (original_start + timedelta(days=1)).isoformat()
                else:
                    event_input['starts_at'] = binding.event.starts_at.isoformat()
                payload = self.proposal_input(
                    revision=revision, base_radar_revision=binding.radar_revision, event=event_input
                )
                self.assertEqual(self.post(payload).status_code, 201)
                self.assertEqual(Event.objects.public().get(pk=canonical).event_status, previous)
                self.accept(binding)
                event = Event.objects.public().get(pk=canonical)
                self.assertEqual(event.event_status, status)
                self.assertEqual(event.pk, canonical)
                previous = status
        self.assertEqual(event.date_changes.count(), 1)
        self.assertEqual(event.date_changes.get().previous_start, original_start)
        state = self.client.get('/api/v1/integrations/events/show-1/')
        self.assertEqual(state.data['event']['event_status'], Event.STATUS_SCHEDULED)
        self.assertTrue(state.data['event']['previous_start_dates'])

    def test_omitting_site_status_keeps_existing_status_and_invalid_status_is_denied(self):
        first = self.proposal_input(event=self.event_input(event_status=Event.STATUS_CANCELLED))
        self.assertEqual(self.post(first).status_code, 201)
        self.accept()
        binding = EventBinding.objects.get(integration=self.integration)
        payload = self.proposal_input(revision=2, base_radar_revision=binding.radar_revision)
        self.assertEqual(self.post(payload).status_code, 201)
        self.accept(binding)
        binding.refresh_from_db()
        self.assertEqual(binding.event.event_status, Event.STATUS_CANCELLED)
        self.assertEqual(
            self.post(
                self.proposal_input(
                    origin_id='invalid-status',
                    event=self.event_input(event_status='UninventedStatus'),
                )
            ).status_code,
            400,
        )

    def test_editorial_conflict_cannot_be_overwritten_and_moderation_is_not_bypassed(self):
        self.post()
        self.accept()
        binding = EventBinding.objects.get(integration=self.integration)
        body = self.proposal_input(revision=2, base_radar_revision=binding.radar_revision)
        self.assertEqual(self.post(body).status_code, 201)
        binding.event.summary = 'Corrección editorial posterior'
        binding.event.save()
        with self.assertRaises(services.Conflict):
            self.accept(binding)
        proposal = binding.proposals.latest('revision')
        services.review(
            proposal.pk,
            actor=self.editor,
            accept=False,
            note='Conflicto detectado; pedir nueva revisión del sitio.',
        )
        binding.refresh_from_db()
        binding.event.visibility_status = Event.VISIBILITY_REMOVED
        binding.event.save()
        binding.refresh_from_db()
        self.assertEqual(
            self.post(
                self.proposal_input(revision=3, base_radar_revision=binding.radar_revision)
            ).status_code,
            201,
        )
        with self.assertRaises(PermissionDenied):
            self.accept(binding)

    def test_approved_withdrawal_and_parent_withdrawal_emit_tombstones(self):
        self.post()
        self.accept()
        initial = self.client.get('/api/v1/integrations/changes/')
        binding = EventBinding.objects.get(integration=self.integration)
        source_id = str(binding.event_id)
        body = self.proposal_input(
            revision=2, base_radar_revision=binding.radar_revision, action='withdraw'
        )
        body.pop('event')
        self.assertEqual(self.post(body).status_code, 201)
        self.assertTrue(Event.objects.public().filter(pk=source_id).exists())
        self.accept(binding)
        result = self.client.get(
            '/api/v1/integrations/changes/', {'cursor': initial.data['next_cursor']}
        )
        self.assertTrue(result.data['results'])
        self.assertTrue(
            all(
                item['catalog_status'] == 'withdrawn' and item['event'] is None
                for item in result.data['results']
            )
        )
        self.assertTrue(all(item['event_id'] == source_id for item in result.data['results']))

    def test_ancestor_hiding_changes_bound_child_and_feed_checks_current_visibility(self):
        self.post()
        self.accept()
        binding = EventBinding.objects.get(integration=self.integration)
        parent = Event.objects.create(
            title='Serie ficticia',
            summary='Prueba',
            description='Prueba',
            starts_at=timezone.now(),
            event_kind=Event.KIND_SERIES,
            time_zone='UTC',
            external_organizer_name='Equipo ficticio',
            source_url='https://events.example.com/series',
            publication_status=Event.PUBLICATION_PUBLISHED,
            created_by=self.editor,
        )
        event = binding.event
        event.parent = parent
        event.save()
        before = self.client.get('/api/v1/integrations/changes/').data['next_cursor']
        parent.visibility_status = Event.VISIBILITY_HIDDEN
        parent.save()
        result = self.client.get('/api/v1/integrations/changes/', {'cursor': before})
        self.assertTrue(result.data['results'])
        self.assertEqual(result.data['results'][0]['catalog_status'], 'withdrawn')
        self.assertIsNone(result.data['results'][0]['event'])

    def test_cursor_is_scoped_bounded_and_catches_later_changes(self):
        self.post()
        self.accept()
        first = self.client.get('/api/v1/integrations/changes/', {'page_size': 1})
        self.assertTrue(first.data['has_more'])
        cursor = first.data['next_cursor']
        seen = []
        for _ in range(20):
            response = self.client.get(
                '/api/v1/integrations/changes/', {'page_size': 1, 'cursor': cursor}
            )
            self.assertEqual(response.status_code, 200)
            seen += response.data['results']
            cursor = response.data['next_cursor']
            if not response.data['has_more']:
                break
        self.assertTrue(seen)
        self.assertEqual(
            self.client.get('/api/v1/integrations/changes/', {'cursor': cursor}).data['results'], []
        )
        self.assertEqual(
            self.client.get('/api/v1/integrations/changes/', {'cursor': cursor + 'x'}).status_code,
            400,
        )
        self.assertEqual(
            self.client.get('/api/v1/integrations/changes/', {'page_size': 51}).status_code, 400
        )
        other_site = services.create(
            self.other_org.slug, self.other, 'Otro sitio', 'other.example.com'
        )
        other_site.verified_at = timezone.now()
        other_site.save()
        _, secret = services.issue(self.other_org.slug, other_site.pk, self.other, ['events:sync'])
        other_client = APIClient()
        other_client.credentials(HTTP_AUTHORIZATION='Bearer ' + secret)
        self.assertEqual(
            other_client.get('/api/v1/integrations/changes/', {'cursor': cursor}).status_code, 400
        )
        self.assertEqual(other_client.get('/api/v1/integrations/events/show-1/').status_code, 404)

    def test_no_bearer_no_session_fallback_and_scope_enforcement(self):
        anonymous = APIClient()
        self.assertEqual(
            anonymous.post(
                '/api/v1/integrations/events/', self.proposal_input(), format='json'
            ).status_code,
            401,
        )
        anonymous.force_login(self.owner)
        self.assertEqual(anonymous.get('/api/v1/integrations/changes/').status_code, 401)
        _, token = services.issue(self.org.slug, self.integration.pk, self.owner, ['events:sync'])
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + token)
        self.assertEqual(self.post().status_code, 403)
        self.assertEqual(self.client.get('/api/v1/integrations/changes/').status_code, 200)

    def test_credentials_are_hash_only_rotation_revokes_old_and_expiry_is_enforced(self):
        self.assertNotEqual(self.credential.token_hash, self.token)
        detail = self.manager.get(self.detail)
        self.assertEqual(detail.status_code, 200)
        encoded = json.dumps(detail.data)
        self.assertNotIn(self.token, encoded)
        self.assertNotIn('token_hash', encoded)
        result = self.manager.post(
            self.detail + f'credentials/{self.credential.pk}/rotate/',
            {'scopes': ['events:sync'], 'expires_in_days': 2},
            format='json',
        )
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(self.client.get('/api/v1/integrations/changes/').status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + result.data['token'])
        self.assertEqual(self.client.get('/api/v1/integrations/changes/').status_code, 200)
        SiteCredential.objects.filter(pk=result.data['credential']['id']).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(self.client.get('/api/v1/integrations/changes/').status_code, 401)

    def test_member_org_connection_and_domain_revocation_all_fail_closed(self):
        self.member.is_active = False
        self.member.save()
        self.assertEqual(self.client.get('/api/v1/integrations/changes/').status_code, 401)
        self.member.is_active = True
        self.member.save()
        self.org.is_verified = False
        self.org.save()
        self.assertEqual(self.client.get('/api/v1/integrations/changes/').status_code, 401)
        self.org.is_verified = True
        self.org.save()
        self.integration.verified_at = timezone.now() - timedelta(days=31)
        self.integration.save()
        self.assertEqual(self.client.get('/api/v1/integrations/changes/').status_code, 401)
        self.integration.verified_at = timezone.now()
        self.integration.save()
        self.assertEqual(self.manager.delete(self.detail).status_code, 204)
        self.assertEqual(self.client.get('/api/v1/integrations/changes/').status_code, 401)

    def test_management_is_scoped_to_admin_and_keeps_csrf(self):
        self.manager.force_authenticate(self.other)
        self.assertEqual(self.manager.get(self.detail).status_code, 404)
        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner)
        self.assertEqual(
            csrf_client.post(
                self.base, {'name': 'CSRF', 'domain': 'new.example.com'}, format='json'
            ).status_code,
            403,
        )
        self.assertEqual(csrf_client.delete(self.detail).status_code, 403)

    @override_settings(SITE_INTEGRATIONS_ENABLED=False)
    def test_capability_closed_reports_real_status_but_allows_revocation(self):
        detail = self.manager.get(self.detail)
        self.assertEqual(detail.status_code, 200)
        self.assertFalse(detail.data['enabled'])
        self.assertEqual(detail.data['status'], 'disabled')
        self.assertEqual(
            self.manager.post(
                self.base, {'name': 'Nuevo', 'domain': 'new.example.com'}, format='json'
            ).status_code,
            403,
        )
        self.assertEqual(self.post().status_code, 401)
        self.assertEqual(self.manager.delete(self.detail).status_code, 204)

    def test_ssrf_and_malformed_links_are_rejected_without_fetching_any_site(self):
        for domain in [
            'localhost',
            '127.0.0.1',
            '169.254.169.254',
            '[::1]',
            'internal.local',
            'https://example.com',
            'example.com:8443',
            'user@example.com',
            '*.example.com',
            'bad\n.example.com',
        ]:
            with self.subTest(domain=domain), self.assertRaises(ValidationError):
                services.public_domain(domain)
        with patch('apps.integrations.services.build_opener') as outbound:
            for url in [
                'http://events.example.com/source',
                'https://other.example.com/source',
                'https://user:secret@events.example.com/source',
                'https://events.example.com:invalid/x',
                'https://events.example.com/\r\nx',
            ]:
                with self.subTest(url=url):
                    response = self.post(
                        self.proposal_input(event=self.event_input(source_url=url))
                    )
                    self.assertEqual(response.status_code, 400, response.data)
            outbound.assert_not_called()
        self.assertEqual(EventProposal.objects.count(), 0)

    def test_malformed_offer_port_and_private_virtual_url_are_rejected(self):
        for url in [
            'https://events.example.com:bad/ticket',
            'https://events.example.com:999999/ticket',
            'https://events.example.com/\ninternal',
        ]:
            data = self.event_input(
                admission_type=Event.ADMISSION_PAID,
                admission_options=[
                    {
                        'name': 'Entrada de prueba',
                        'price': '10',
                        'price_currency': 'CAD',
                        'url': url,
                    }
                ],
            )
            self.assertEqual(self.post(self.proposal_input(event=data)).status_code, 400)
        self.assertEqual(
            self.post(
                self.proposal_input(event=self.event_input(online_url='https://127.0.0.1/internal'))
            ).status_code,
            400,
        )

    def test_parent_and_organizer_do_not_inherit_all_human_memberships(self):
        OrganizationMembership.objects.create(
            user=self.owner, organization=self.other_org, role='admin'
        )
        parent = Event.objects.create(
            title='Padre privado ajeno a la conexión',
            starts_at=timezone.now(),
            event_kind=Event.KIND_SERIES,
            publisher=self.other_org,
            created_by=self.owner,
        )
        self.assertEqual(
            self.post(
                self.proposal_input(event=self.event_input(parent_id=str(parent.pk)))
            ).status_code,
            403,
        )
        self.assertEqual(
            self.post(
                self.proposal_input(
                    event=self.event_input(
                        organizer_id=str(self.other_org.pk),
                        contribution_role=Event.CONTRIBUTION_ORGANIZER,
                    )
                )
            ).status_code,
            403,
        )
        self.assertEqual(
            self.post(
                self.proposal_input(
                    event=self.event_input(
                        organizer_id=str(self.other_org.pk),
                        contribution_role=Event.CONTRIBUTION_PUBLIC_SOURCE,
                    )
                )
            ).status_code,
            201,
        )

    def test_dns_verification_uses_fixed_provider_and_rejects_malformed_answers(self):
        self.integration.verified_at = None
        self.integration.save()
        expected = {
            'Status': 0,
            'Answer': [
                {
                    'type': 16,
                    'name': '_radar-verification.events.example.com.',
                    'data': '"radar-verification=' + self.integration.challenge + '"',
                }
            ],
        }
        for payload in [
            [],
            None,
            {'Status': 0, 'Answer': None},
            {'Status': False, 'Answer': expected['Answer']},
            {
                'Status': 0,
                'Answer': [
                    {'type': 16, 'name': 'wrong.example.com', 'data': expected['Answer'][0]['data']}
                ],
            },
        ]:
            stream = io.BytesIO(json.dumps(payload).encode())
            with patch('apps.integrations.services.build_opener') as opener:
                opener.return_value.open.return_value.__enter__.return_value = stream
                self.assertFalse(services.dns_proves_control(self.integration))
        with patch('apps.integrations.services.build_opener') as opener:
            opener.return_value.open.return_value.__enter__.return_value = io.BytesIO(
                json.dumps(expected).encode()
            )
            response = self.manager.post(self.detail + 'verify/', {}, format='json')
            self.assertEqual(response.status_code, 200, response.data)
            args, kwargs = opener.return_value.open.call_args
            self.assertTrue(args[0].full_url.startswith('https://cloudflare-dns.com/dns-query?'))
            self.assertEqual(kwargs['timeout'], 4)

    def test_failed_verification_is_recorded_and_no_fake_active_state(self):
        self.integration.verified_at = None
        self.integration.save()
        with patch('apps.integrations.services.dns_proves_control', return_value=False):
            result = self.manager.post(self.detail + 'verify/', {}, format='json')
        self.assertEqual(result.status_code, 400)
        self.assertTrue(
            ExchangeLog.objects.filter(
                integration=self.integration, result='dns_not_verified'
            ).exists()
        )
        self.assertEqual(self.manager.get(self.detail).data['status'], 'domain_pending')

    def test_body_unknown_fields_nested_json_and_size_limits(self):
        for origin in ['.', '..', ' leading', 'trailing ', 'line\n']:
            self.assertEqual(self.post(self.proposal_input(origin_id=origin)).status_code, 400)
        for value in ['true', 1, False, None]:
            self.assertEqual(self.post(self.proposal_input(confirms_rights=value)).status_code, 400)
        self.assertEqual(
            self.post(self.proposal_input(created_by=str(self.editor.pk))).status_code, 400
        )
        self.assertEqual(
            self.post(
                self.proposal_input(event=self.event_input(publication_status='published'))
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                '/api/v1/integrations/events/',
                '[' * 1500 + '0' + ']' * 1500,
                content_type='application/json',
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                '/api/v1/integrations/events/', 'x' * 41_000, content_type='application/json'
            ).status_code,
            413,
        )

    def test_editorial_permission_and_quota_and_payload_retention(self):
        self.post()
        proposal = EventProposal.objects.get()
        with self.assertRaises(PermissionDenied):
            services.review(
                proposal.pk, actor=self.owner, accept=True, note='No posee permiso editorial.'
            )
        EventProposal.objects.filter(pk=proposal.pk).update(
            created_at=timezone.now() - timedelta(days=181)
        )
        call_command('purge_site_proposals', stdout=io.StringIO())
        proposal.refresh_from_db()
        self.assertEqual(proposal.state, 'rejected')
        self.assertEqual(proposal.payload, {})
        self.assertIsNone(proposal.reviewed_by)
        self.assertTrue(SiteChange.objects.filter(binding=proposal.binding).exists())

    def test_credential_and_connection_and_daily_proposal_quotas(self):
        for _ in range(4):
            services.issue(self.org.slug, self.integration.pk, self.owner, ['events:sync'])
        with self.assertRaises(services.QuotaExceeded):
            services.issue(self.org.slug, self.integration.pk, self.owner, ['events:sync'])
        for index in range(9):
            services.create(self.org.slug, self.owner, 'Prueba de cuota', f'q{index}.example.com')
        with self.assertRaises(services.QuotaExceeded):
            services.create(self.org.slug, self.owner, 'Excede cuota', 'overflow.example.com')
        binding = EventBinding.objects.create(
            integration=self.integration, origin_id='quota-fixture'
        )
        EventProposal.objects.bulk_create(
            [
                EventProposal(
                    binding=binding,
                    credential=self.credential,
                    revision=index,
                    action='upsert',
                    payload_hash='f' * 64,
                    payload={},
                    state='rejected',
                )
                for index in range(1, 101)
            ]
        )
        self.assertEqual(self.post().status_code, 429)
        self.assertEqual(EventBinding.objects.filter(integration=self.integration).count(), 1)

    def test_invalid_review_does_not_publish_or_expose_internal_payload_in_activity(self):
        self.post()
        proposal = EventProposal.objects.get()
        with self.assertRaises(ValidationError):
            services.review(proposal.pk, actor=self.editor, accept=True, note='corta')
        services.review(
            proposal.pk,
            actor=self.editor,
            accept=False,
            note='La fuente requiere una corrección antes de publicar.',
        )
        self.assertEqual(Event.objects.public().count(), 0)
        activity = self.manager.get(self.detail + 'activity/')
        self.assertEqual(activity.status_code, 200)
        self.assertEqual(set(activity.data), {'count', 'next', 'previous', 'results'})
        self.assertNotIn('payload', json.dumps(activity.data))
        self.assertNotIn(self.token, json.dumps(activity.data))

    def test_credential_with_no_issuer_fails_closed(self):
        self.credential.issued_by = None
        self.assertFalse(services.credential_allowed(self.credential))

    def second_public_binding(self):
        self.assertEqual(
            self.post(
                self.proposal_input(
                    origin_id='show-2',
                    event=self.event_input(
                        title='Segunda función ficticia',
                        source_url='https://events.example.com/second',
                    ),
                )
            ).status_code,
            201,
        )
        binding = EventBinding.objects.get(integration=self.integration, origin_id='show-2')
        self.accept(binding)
        binding.refresh_from_db()
        return binding

    def test_moving_schedule_item_notifies_previous_and_new_function(self):
        self.post()
        self.accept()
        first = EventBinding.objects.get(integration=self.integration, origin_id='show-1')
        second = self.second_public_binding()
        item = EventScheduleItem.objects.create(
            event=first.event,
            title='Actividad ficticia interna',
            starts_at=first.event.starts_at + timedelta(minutes=30),
        )
        checkpoint = SiteChange.objects.latest('pk').pk
        item.event = second.event
        item.save()
        self.assertEqual(
            set(SiteChange.objects.filter(pk__gt=checkpoint).values_list('binding_id', flat=True)),
            {first.pk, second.pk},
        )

    def test_identity_publisher_previous_target_and_parent_place_notices(self):
        self.post()
        self.accept()
        first = EventBinding.objects.get(integration=self.integration, origin_id='show-1')
        second = self.second_public_binding()
        parent = Place.objects.create(
            name='Campus ficticio', country_code='CA', locality='Ciudad de prueba'
        )
        room = Place.objects.create(
            name='Sala ficticia', country_code='CA', locality='Ciudad de prueba', parent=parent
        )
        event = first.event
        event.place = room
        event.save()
        identity = ExternalIdentity.objects.create(
            organization=self.org, qid='Q123', source_url='https://events.example.com/identity'
        )
        checkpoint = SiteChange.objects.latest('pk').pk
        identity.organization = None
        identity.place = parent
        identity.save()
        self.assertEqual(
            set(SiteChange.objects.filter(pk__gt=checkpoint).values_list('binding_id', flat=True)),
            {first.pk, second.pk},
        )
        checkpoint = SiteChange.objects.latest('pk').pk
        parent.name = 'Campus ficticio corregido'
        parent.save()
        self.assertEqual(
            set(SiteChange.objects.filter(pk__gt=checkpoint).values_list('binding_id', flat=True)),
            {first.pk},
        )

    def test_catalog_transaction_rolls_back_event_cursor_and_journal(self):
        self.post()
        self.accept()
        binding = EventBinding.objects.get(integration=self.integration)
        before_notices = SiteChange.objects.count()
        before_revision = binding.radar_revision
        before_updated = binding.event.updated_at
        before_name = self.category.name
        with self.assertRaises(RuntimeError), transaction.atomic():
            self.category.name = 'Cambio ficticio revertido'
            self.category.save()
            self.assertGreater(SiteChange.objects.count(), before_notices)
            raise RuntimeError('Revertir la prueba')
        binding.refresh_from_db()
        self.assertEqual(binding.radar_revision, before_revision)
        self.assertEqual(binding.event.updated_at, before_updated)
        self.assertEqual(SiteChange.objects.count(), before_notices)
        self.assertEqual(Category.objects.get(pk=self.category.pk).name, before_name)

    def test_real_admin_form_accepts_and_then_preserves_immutable_decision(self):
        self.post()
        proposal = EventProposal.objects.get()
        admin_client = APIClient()
        admin_client.force_login(self.editor)
        path = f'/admin/integrations/eventproposal/{proposal.pk}/change/'
        response = admin_client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="decision"')
        response = admin_client.post(
            path,
            {
                'decision': 'accept',
                'review_note': 'Publicación autorizada y revisada en esta prueba.',
                '_save': 'Guardar',
            },
        )
        self.assertEqual(response.status_code, 302)
        proposal.refresh_from_db()
        self.assertEqual(proposal.state, 'accepted')
        self.assertEqual(Event.objects.public().count(), 1)
        self.assertNotContains(admin_client.get(path), 'name="decision"')
        self.assertEqual(
            admin_client.post(path, {'review_note': 'Reescribir decisión histórica'}).status_code,
            403,
        )

    def test_admin_without_publish_permission_reports_failure_without_success_message(self):
        self.post()
        proposal = EventProposal.objects.get()
        self.owner.is_staff = True
        self.owner.save()
        self.owner.user_permissions.add(Permission.objects.get(codename='review_eventproposal'))
        admin_client = APIClient()
        admin_client.force_login(self.owner)
        response = admin_client.post(
            f'/admin/integrations/eventproposal/{proposal.pk}/change/',
            {
                'decision': 'accept',
                'review_note': 'Revisión sin permiso de publicación.',
                '_save': 'Guardar',
            },
        )
        self.assertEqual(response.status_code, 302)
        proposal.refresh_from_db()
        self.assertEqual(proposal.state, 'pending_review')
        self.assertEqual(Event.objects.public().count(), 0)
        from django.contrib.messages import get_messages

        entries = list(get_messages(response.wsgi_request))
        self.assertTrue(entries)
        self.assertTrue(all(entry.level_tag == 'error' for entry in entries))

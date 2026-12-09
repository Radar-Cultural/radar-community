"""Validate real #21/#22 HTTP responses against the authoritative OpenAPI schemas."""

import io
import json
from datetime import timedelta
from unittest.mock import patch

import yaml
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from jsonschema import Draft202012Validator, FormatChecker
from rest_framework.test import APIClient

from apps.accounts.models import OrganizationMembership, OrganizationProfile
from apps.catalog.models import Category
from apps.integrations import services as site_services
from apps.integrations.models import EventBinding, SiteIntegration


@override_settings(
    PUBLIC_ACCOUNTS_ENABLED=True,
    COMMUNITY_CONTRIBUTIONS_ENABLED=True,
    COMMUNITY_PROPOSALS_ENABLED=True,
    SITE_INTEGRATIONS_ENABLED=True,
    LEGAL_CONTROLLER_NAME='DEMO responsable del contrato',
    LEGAL_CONTROLLER_ADDRESS='DEMO domicilio del contrato',
    LEGAL_CONTACT_EMAIL='privacy@example.test',
)
class ExtendedPrivateContractTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.spec = yaml.safe_load((settings.BASE_DIR / 'openapi.yaml').read_text())
        cls.owner = get_user_model().objects.create_user(
            'extended-contract-owner', 'extended-contract-owner@example.test'
        )
        cls.editor = get_user_model().objects.create_superuser(
            'extended-contract-editor', 'extended-contract-editor@example.test', None
        )
        cls.organization = OrganizationProfile.objects.create(
            official_name='Organización ficticia para contrato extendido',
            contact_email='contract-team@example.test',
            is_verified=True,
        )
        OrganizationMembership.objects.create(
            user=cls.owner, organization=cls.organization, role='admin'
        )
        cls.category = Category.objects.create(name='Contrato extendido de prueba')

    def setUp(self):
        cache.clear()
        self.owner_client = APIClient()
        self.owner_client.force_authenticate(self.owner)
        self.editor_client = APIClient()
        self.editor_client.force_authenticate(self.editor)
        self.public_client = APIClient()

    def response(self, client, method, path, route, *, expected=200, data=None):
        kwargs = {'data': data, 'format': 'json'} if data is not None else {}
        response = getattr(client, method)('/api/v1' + path, **kwargs)
        self.assertEqual(response.status_code, expected, f'{method.upper()} {route}')
        operation = self.spec['paths'][route][method]
        self.assertIn(str(expected), operation['responses'], operation['operationId'])
        if expected == 204:
            self.assertEqual(response.content, b'')
            return None
        schema = operation['responses'][str(expected)]['content']['application/json']['schema']
        validator = Draft202012Validator(
            {'allOf': [schema], 'components': self.spec['components']},
            format_checker=FormatChecker(),
        )
        body = response.json()
        errors = list(validator.iter_errors(body))
        self.assertEqual(
            errors,
            [],
            f'{operation["operationId"]}: '
            + '\n'.join(f'{list(error.path)}: {error.message}' for error in errors),
        )
        self.assertEqual(response['Cache-Control'], 'no-store')
        return body

    def native_draft(self, number=1):
        return self.response(
            self.owner_client,
            'post',
            '/me/proposals/',
            '/me/proposals/',
            expected=201,
            data={
                'kind': 'suggestion',
                'title': f'Propuesta ficticia para contrato {number}',
                'body': f'Contenido de pruebas aisladas del contrato {number}.',
                'links': ['https://example.org/contexto'],
            },
        )

    def site_connection(self):
        base = f'/me/organizations/{self.organization.slug}/integrations/'
        base_route = '/me/organizations/{slug}/integrations/'
        connection = self.response(
            self.owner_client,
            'post',
            base,
            base_route,
            expected=201,
            data={'name': 'Sitio ficticio de contrato', 'domain': 'events.example.org'},
        )
        detail = base + connection['id'] + '/'
        detail_route = base_route + '{integration_id}/'
        self.assertEqual(connection['status'], 'domain_pending')
        dns_answer = {
            'Status': 0,
            'Answer': [
                {
                    'type': 16,
                    'name': connection['dns_record']['name'] + '.',
                    'data': '"' + connection['dns_record']['value'] + '"',
                }
            ],
        }
        with patch('apps.integrations.services.build_opener') as resolver:
            resolver.return_value.open.return_value.__enter__.return_value = io.BytesIO(
                json.dumps(dns_answer).encode()
            )
            verified = self.response(
                self.owner_client,
                'post',
                detail + 'verify/',
                detail_route + 'verify/',
                data={},
            )
        self.assertEqual(verified['status'], 'active')
        self.assertIsNotNone(verified['verified_at'])
        secret = self.response(
            self.owner_client,
            'post',
            detail + 'credentials/',
            detail_route + 'credentials/',
            expected=201,
            data={'scopes': ['events:propose', 'events:sync'], 'expires_in_days': 7},
        )
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION='Bearer ' + secret['token'])
        return base, base_route, detail, detail_route, secret, client

    def site_event_payload(self):
        return {
            'origin_id': 'contract-event',
            'revision': 1,
            'base_radar_revision': 0,
            'action': 'upsert',
            'confirms_accuracy': True,
            'confirms_rights': True,
            'event': {
                'title': 'Función ficticia del contrato extendido',
                'summary': 'Sólo una prueba automatizada, nunca programación real.',
                'description': 'Contenido ficticio en una base temporal de pruebas.',
                'starts_at': (timezone.now() + timedelta(days=2)).isoformat(),
                'time_zone': 'UTC',
                'attendance_mode': 'OnlineEventAttendanceMode',
                'online_url': 'https://events.example.org/live',
                'source_url': 'https://events.example.org/source',
                'contribution_role': 'public_source',
                'external_organizer_name': 'Responsable ficticio de prueba',
                'category_ids': [str(self.category.pk)],
            },
        }

    @override_settings(TRANSACTIONAL_EMAIL_ENABLED=False, ACCOUNT_SECURITY_ENABLED=False)
    def test_capabilities_contract_reports_all_public_flags(self):
        body = self.response(
            self.public_client, 'get', '/auth/capabilities/', '/auth/capabilities/'
        )
        self.assertEqual(
            body,
            {
                'registration_enabled': True,
                'contributions_enabled': True,
                'proposals_enabled': True,
                'site_integrations_enabled': True,
                'email_delivery_enabled': False,
                'account_security_enabled': False,
                'organization_requests_enabled': True,
                'institutional_enabled': settings.RADAR_INSTITUTIONAL_ENABLED,
                'terms_version': settings.PUBLICATION_TERMS_VERSION,
                'privacy_version': settings.PRIVACY_NOTICE_VERSION,
                'legal': {
                    'controller_name': settings.LEGAL_CONTROLLER_NAME,
                    'controller_address': settings.LEGAL_CONTROLLER_ADDRESS,
                    'contact_email': settings.LEGAL_CONTACT_EMAIL,
                },
            },
        )
        with override_settings(COMMUNITY_PROPOSALS_ENABLED=False, SITE_INTEGRATIONS_ENABLED=False):
            body = self.response(
                self.public_client, 'get', '/auth/capabilities/', '/auth/capabilities/'
            )
            self.assertFalse(body['proposals_enabled'])
            self.assertFalse(body['site_integrations_enabled'])
            self.assertTrue(body['registration_enabled'])

    def test_native_proposal_lifecycle_matches_public_private_and_editorial_schemas(self):
        proposal = self.native_draft()
        detail = f'/me/proposals/{proposal["id"]}/'
        detail_route = '/me/proposals/{id}/'
        self.response(self.owner_client, 'get', '/me/proposals/', '/me/proposals/')
        self.response(self.owner_client, 'get', detail, detail_route)
        self.response(
            self.owner_client,
            'patch',
            detail,
            detail_route,
            data={'body': 'Corrección del texto antes de confirmar su envío.'},
        )
        submitted = self.response(
            self.owner_client,
            'post',
            detail + 'submit/',
            detail_route + 'submit/',
            data={'confirms_publication': True, 'confirms_conduct': True},
        )
        self.assertEqual(submitted['state'], 'submitted')
        editorial = f'/editorial/proposals/{proposal["id"]}/'
        self.response(self.editor_client, 'get', '/editorial/proposals/', '/editorial/proposals/')
        self.response(self.editor_client, 'get', editorial, '/editorial/proposals/{id}/')
        self.response(
            self.editor_client,
            'post',
            editorial + 'decision/',
            '/editorial/proposals/{id}/decision/',
            data={
                'action': 'publish',
                'reason': 'Revisión explícita de un contenido ficticio del contrato.',
                'github_issue_url': 'https://github.com/Radar-Cultural/radar-community/issues/22',
            },
        )
        page = self.response(self.public_client, 'get', '/proposals/', '/proposals/')
        self.assertEqual(page['count'], 1)
        public = self.response(
            self.public_client, 'get', f'/proposals/{proposal["id"]}/', '/proposals/{id}/'
        )
        self.assertNotIn('transition_history', public)
        self.assertNotIn('consented_at', public)
        self.assertNotIn('author', public)
        editorial_data = self.response(
            self.editor_client, 'get', editorial, '/editorial/proposals/{id}/'
        )
        self.assertEqual(editorial_data['transition_history'][0]['action'], 'publish')
        withdrawn = self.response(
            self.owner_client,
            'post',
            detail + 'withdraw/',
            detail_route + 'withdraw/',
            data={},
        )
        self.assertEqual(withdrawn['state'], 'withdrawn')
        self.assertEqual(
            self.response(self.public_client, 'get', '/proposals/', '/proposals/')['count'], 0
        )
        discarded = self.native_draft(2)
        self.response(
            self.owner_client,
            'delete',
            f'/me/proposals/{discarded["id"]}/',
            detail_route,
            expected=204,
        )

    def test_site_management_credentials_rotation_and_activity_match_contract(self):
        base, base_route, detail, detail_route, issued, client = self.site_connection()
        for path, route in ((base, base_route), (detail, detail_route)):
            body = self.response(self.owner_client, 'get', path, route)
            self.assertNotIn(issued['token'], json.dumps(body))
            self.assertNotIn('token_hash', json.dumps(body))
            self.assertNotIn('"token"', json.dumps(body))
        self.response(self.owner_client, 'get', detail + 'activity/', detail_route + 'activity/')
        rotated = self.response(
            self.owner_client,
            'post',
            detail + f'credentials/{issued["credential"]["id"]}/rotate/',
            detail_route + 'credentials/{credential_id}/rotate/',
            expected=201,
            data={'scopes': ['events:sync'], 'expires_in_days': 2},
        )
        self.assertNotEqual(issued['token'], rotated['token'])
        self.response(
            client, 'get', '/integrations/changes/', '/integrations/changes/', expected=401
        )
        client.credentials(HTTP_AUTHORIZATION='Bearer ' + rotated['token'])
        self.response(client, 'get', '/integrations/changes/', '/integrations/changes/')
        detail_body = self.response(self.owner_client, 'get', detail, detail_route)
        self.assertNotIn(rotated['token'], json.dumps(detail_body))
        self.response(
            self.owner_client,
            'delete',
            detail + f'credentials/{rotated["credential"]["id"]}/',
            detail_route + 'credentials/{credential_id}/',
            expected=204,
        )
        self.response(self.owner_client, 'delete', detail, detail_route, expected=204)
        revoked = self.response(self.owner_client, 'get', detail, detail_route)
        self.assertEqual(revoked['status'], 'revoked')

    def test_site_proposal_review_state_changefeed_and_withdrawal_match_event_schemas(self):
        _, _, _, _, _, client = self.site_connection()
        payload = self.site_event_payload()
        receipt = self.response(
            client,
            'post',
            '/integrations/events/',
            '/integrations/events/',
            expected=201,
            data=payload,
        )
        self.assertEqual(receipt['catalog_status'], 'not_published')
        self.assertIsNone(receipt['event'])
        repeated = self.response(
            client, 'post', '/integrations/events/', '/integrations/events/', data=payload
        )
        self.assertEqual(repeated['proposal_id'], receipt['proposal_id'])
        site_services.review(
            receipt['proposal_id'],
            actor=self.editor,
            accept=True,
            note='Aprobación explícita de evento ficticio para prueba del contrato.',
        )
        state = self.response(
            client,
            'get',
            '/integrations/events/contract-event/',
            '/integrations/events/{origin_id}/',
        )
        self.assertEqual(state['catalog_status'], 'public')
        self.assertEqual(state['event_id'], state['event']['id'])
        changes = self.response(client, 'get', '/integrations/changes/', '/integrations/changes/')
        self.assertTrue(changes['results'])
        binding = EventBinding.objects.get(integration_id=SiteIntegration.objects.get().pk)
        withdrawal = self.response(
            client,
            'post',
            '/integrations/events/',
            '/integrations/events/',
            expected=201,
            data={
                'origin_id': 'contract-event',
                'revision': 2,
                'base_radar_revision': binding.radar_revision,
                'action': 'withdraw',
                'confirms_accuracy': True,
                'confirms_rights': True,
            },
        )
        site_services.review(
            withdrawal['proposal_id'],
            actor=self.editor,
            accept=True,
            note='Retirada explícita de la publicación ficticia de prueba.',
        )
        state = self.response(
            client,
            'get',
            '/integrations/events/contract-event/',
            '/integrations/events/{origin_id}/',
        )
        self.assertEqual(state['catalog_status'], 'withdrawn')
        self.assertIsNone(state['event'])
        self.assertEqual(state['event_id'], str(binding.canonical_id))
        self.response(
            client,
            'get',
            '/integrations/changes/?cursor=' + changes['next_cursor'],
            '/integrations/changes/',
        )

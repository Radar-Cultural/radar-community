from datetime import timedelta
from html.parser import HTMLParser
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import services
from .models import Proposal, ProposalTransition
from .views import ProposalThrottle

BASE = '/api/v1/'


class HiddenInputs(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.values = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'input' and attrs.get('type') == 'hidden' and attrs.get('name'):
            self.values[attrs['name']] = attrs.get('value', '')


@override_settings(
    COMMUNITY_PROPOSALS_ENABLED=True,
    PUBLICATION_TERMS_VERSION='test-proposal-terms-v1',
    PUBLICATION_CONDUCT_VERSION='test-conduct-v1',
)
class NativeProposalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner = User.objects.create_user('proposal-owner', 'owner@example.test')
        cls.other = User.objects.create_user('proposal-other', 'other@example.test')
        cls.editor = User.objects.create_user(
            'proposal-editor', 'editor@example.test', is_staff=True
        )
        cls.editor.user_permissions.add(Permission.objects.get(codename='moderate_proposal'))

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def payload(self, number=1):
        return {
            'kind': 'suggestion',
            'title': f'Mejora de prueba {number}',
            'body': f'Necesidad y cambio propuesto en un entorno de prueba {number}.',
            'links': ['https://example.org/contexto'],
        }

    def draft(self, number=1):
        return services.create_proposal(actor=self.owner, fields=self.payload(number))

    def submit(self, proposal):
        return services.submit_proposal(
            actor=self.owner, pk=proposal.pk, confirms_publication=True, confirms_conduct=True
        )

    def publish(self, proposal):
        self.submit(proposal)
        return services.moderate_proposal(
            actor=self.editor,
            pk=proposal.pk,
            action='publish',
            reason='Contenido de prueba contrastado para publicación.',
        )

    def test_browser_flow_csrf_review_publication_and_withdrawal(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.owner)
        path = BASE + 'me/proposals/'
        self.assertEqual(
            browser.post(path, self.payload(), content_type='application/json').status_code, 403
        )
        csrf = browser.get(BASE + 'auth/csrf/').json()['csrfToken']
        response = browser.post(
            path, self.payload(), content_type='application/json', HTTP_X_CSRFTOKEN=csrf
        )
        self.assertEqual(response.status_code, 201)
        proposal_id = response.json()['id']
        self.assertEqual(response.json()['state'], 'draft')
        self.assertEqual(browser.get(BASE + 'proposals/').json()['count'], 0)
        submit_url = path + proposal_id + '/submit/'
        consent = {'confirms_publication': True, 'confirms_conduct': True}
        self.assertEqual(
            browser.post(submit_url, consent, content_type='application/json').status_code, 403
        )
        response = browser.post(
            submit_url, consent, content_type='application/json', HTTP_X_CSRFTOKEN=csrf
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['state'], 'submitted')
        self.assertEqual(browser.get(BASE + 'proposals/').json()['count'], 0)
        editor = Client(enforce_csrf_checks=True)
        editor.force_login(self.editor)
        decision_url = BASE + f'editorial/proposals/{proposal_id}/decision/'
        decision = {'action': 'publish', 'reason': 'Revisión editorial de un ejemplo de pruebas.'}
        self.assertEqual(
            editor.post(decision_url, decision, content_type='application/json').status_code, 403
        )
        editor_csrf = editor.get(BASE + 'auth/csrf/').json()['csrfToken']
        self.assertEqual(
            editor.post(
                decision_url,
                decision,
                content_type='application/json',
                HTTP_X_CSRFTOKEN=editor_csrf,
            ).status_code,
            200,
        )
        public = browser.get(BASE + f'proposals/{proposal_id}/')
        self.assertEqual(public.status_code, 200)
        self.assertEqual(public['Cache-Control'], 'no-store')
        self.assertEqual(public.json()['body'], self.payload()['body'])
        for forbidden in (
            'author',
            'email',
            'fingerprint',
            'consented_at',
            'terms_version',
            'transition_history',
        ):
            self.assertNotIn(forbidden, public.json())
        with override_settings(COMMUNITY_PROPOSALS_ENABLED=False):
            self.assertEqual(browser.get(path + proposal_id + '/').status_code, 200)
            withdrawal = browser.post(
                path + proposal_id + '/withdraw/',
                {},
                content_type='application/json',
                HTTP_X_CSRFTOKEN=csrf,
            )
            self.assertEqual(withdrawal.status_code, 200)
        self.assertEqual(browser.get(BASE + f'proposals/{proposal_id}/').status_code, 404)
        self.assertEqual(browser.get(BASE + 'proposals/').json()['count'], 0)
        self.assertEqual(ProposalTransition.objects.count(), 3)

    def test_anonymous_writes_and_private_reads_are_denied(self):
        self.client.force_authenticate(None)
        self.assertEqual(
            self.client.post(BASE + 'me/proposals/', self.payload(), format='json').status_code, 403
        )
        self.assertEqual(self.client.get(BASE + 'me/proposals/').status_code, 403)
        self.assertEqual(
            self.client.post(BASE + 'proposals/', self.payload(), format='json').status_code, 405
        )
        self.assertFalse(Proposal.objects.exists())

    def test_other_accounts_cannot_access_or_mutate_private_objects(self):
        proposal = self.draft()
        self.client.force_authenticate(self.other)
        path = BASE + f'me/proposals/{proposal.pk}/'
        attempts = [
            self.client.get(path),
            self.client.patch(path, {'title': 'Intento de otra persona'}, format='json'),
            self.client.delete(path),
            self.client.post(
                path + 'submit/',
                {'confirms_publication': True, 'confirms_conduct': True},
                format='json',
            ),
            self.client.post(path + 'withdraw/', {}, format='json'),
        ]
        self.assertTrue(all(response.status_code == 404 for response in attempts))
        proposal.refresh_from_db()
        self.assertEqual(proposal.title, self.payload()['title'])

    def test_overposting_does_not_set_publication_identity_or_audit_fields(self):
        for field in ('state', 'author', 'published_at', 'fingerprint', 'github_issue_url'):
            response = self.client.post(
                BASE + 'me/proposals/', {**self.payload(), field: 'injected'}, format='json'
            )
            self.assertEqual(response.status_code, 400, field)
        self.assertEqual(Proposal.objects.count(), 0)

    def test_deeply_nested_json_and_excess_fields_fail_without_server_error(self):
        response = self.client.post(
            BASE + 'me/proposals/',
            '[' * 1500 + '0' + ']' * 1500,
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        for fields in ({'body': 'x' * 6001}, {'links': ['https://example.org/'] * 6}):
            self.assertEqual(
                self.client.post(
                    BASE + 'me/proposals/', {**self.payload(), **fields}, format='json'
                ).status_code,
                400,
            )
        self.assertFalse(Proposal.objects.exists())

    def test_text_remains_plain_and_rejects_markup_controls_and_secrets(self):
        for body in (
            '<script>alert(1)</script>',
            '<img src=x onerror=alert(1)>',
            '[x](javascript:alert(1))',
            'texto\x00oculto',
            '-----BEGIN RSA ' + 'PRIVATE KEY----- clave',
        ):
            response = self.client.post(
                BASE + 'me/proposals/', {**self.payload(), 'body': body}, format='json'
            )
            self.assertEqual(response.status_code, 400, body)
        self.assertFalse(Proposal.objects.exists())

    def test_public_links_are_bounded_validated_and_never_fetched(self):
        for url in (
            'http://localhost/x',
            'http://127.0.0.1/x',
            'http://[::1]/x',
            'http://169.254.169.254/',
            'http://0x7f000001/',
            'http://2130706433/',
            'https://user:secret@example.org/',
            'file:///etc/passwd',
            'https://example.org:8443/x',
        ):
            response = self.client.post(
                BASE + 'me/proposals/', {**self.payload(), 'links': [url]}, format='json'
            )
            self.assertEqual(response.status_code, 400, url)
        with patch(
            'urllib.request.urlopen', side_effect=AssertionError('Links must not be fetched')
        ) as fetch:
            self.assertEqual(
                self.client.post(BASE + 'me/proposals/', self.payload(), format='json').status_code,
                201,
            )
            fetch.assert_not_called()

    def test_duplicate_text_is_conflict_and_database_constraint_is_defensive(self):
        proposal = self.draft()
        response = self.client.post(
            BASE + 'me/proposals/',
            {
                **self.payload(),
                'title': self.payload()['title'].upper(),
                'body': '  ' + self.payload()['body'] + '  ',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 409)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Proposal.objects.create(
                author=self.owner,
                kind='proposal',
                title='Other',
                body='Other',
                fingerprint=proposal.fingerprint,
            )
        self.client.force_authenticate(self.other)
        self.assertEqual(
            self.client.post(BASE + 'me/proposals/', self.payload(), format='json').status_code, 201
        )

    def test_active_draft_quota_is_enforced_in_database_transaction(self):
        for number in range(20):
            self.draft(number)
        response = self.client.post(BASE + 'me/proposals/', self.payload(99), format='json')
        self.assertEqual(response.status_code, 429)
        self.assertEqual(Proposal.objects.count(), 20)

    def test_daily_submission_quota_counts_repeat_submissions(self):
        proposal = self.draft()
        for _ in range(5):
            self.submit(proposal)
            proposal = services.moderate_proposal(
                actor=self.editor,
                pk=proposal.pk,
                action='return_to_draft',
                reason='Solicitar corrección del ejemplo de pruebas.',
            )
        response = self.client.post(
            BASE + f'me/proposals/{proposal.pk}/submit/',
            {'confirms_publication': True, 'confirms_conduct': True},
            format='json',
        )
        self.assertEqual(response.status_code, 429)
        self.assertEqual(ProposalTransition.objects.filter(action='submit').count(), 5)

    def test_truthy_strings_are_not_publication_consent(self):
        proposal = self.draft()
        for value in (False, 'true', 1):
            response = self.client.post(
                BASE + f'me/proposals/{proposal.pk}/submit/',
                {'confirms_publication': value, 'confirms_conduct': True},
                format='json',
            )
            self.assertEqual(response.status_code, 400)
        proposal.refresh_from_db()
        self.assertEqual(proposal.state, 'draft')

    def test_submitted_and_public_text_cannot_be_silently_edited(self):
        proposal = self.draft()
        self.submit(proposal)
        response = self.client.patch(
            BASE + f'me/proposals/{proposal.pk}/', {'body': 'Cambio sin revisión'}, format='json'
        )
        self.assertEqual(response.status_code, 409)
        self.client.force_authenticate(self.editor)
        self.assertEqual(
            self.client.patch(
                BASE + f'me/proposals/{proposal.pk}/', {'body': 'Cambio de editor'}, format='json'
            ).status_code,
            404,
        )

    def test_return_requires_new_consent_and_current_policy_before_publication(self):
        proposal = self.publish(self.draft())
        proposal = services.moderate_proposal(
            actor=self.editor,
            pk=proposal.pk,
            action='return_to_draft',
            reason='Solicitar corrección de la propuesta publicada.',
        )
        self.assertIsNone(proposal.consented_at)
        self.assertFalse(Proposal.objects.public().exists())
        with self.assertRaises(services.ProposalConflict):
            services.moderate_proposal(
                actor=self.editor,
                pk=proposal.pk,
                action='publish',
                reason='No puede saltarse el nuevo consentimiento.',
            )
        self.submit(proposal)
        with override_settings(PUBLICATION_TERMS_VERSION='test-new-terms'):
            with self.assertRaises(services.ProposalConflict):
                services.moderate_proposal(
                    actor=self.editor,
                    pk=proposal.pk,
                    action='publish',
                    reason='Los términos cambiaron después del envío.',
                )

    def test_editor_permission_is_required_and_github_is_only_explicit_link(self):
        proposal = self.submit(self.draft())
        path = BASE + f'editorial/proposals/{proposal.pk}/decision/'
        decision = {'action': 'publish', 'reason': 'Propuesta revisada de forma explícita.'}
        self.assertEqual(self.client.post(path, decision, format='json').status_code, 403)
        self.client.force_authenticate(self.editor)
        self.assertEqual(
            self.client.post(
                path,
                {**decision, 'github_issue_url': 'https://github.com/other/repo/issues/1'},
                format='json',
            ).status_code,
            400,
        )
        with patch('urllib.request.urlopen') as fetch:
            response = self.client.post(
                path,
                {
                    **decision,
                    'github_issue_url': 'https://github.com/Radar-Cultural/radar-community/issues/22',
                },
                format='json',
            )
            self.assertEqual(response.status_code, 200)
            fetch.assert_not_called()
        self.assertEqual(
            response.json()['github_issue_url'],
            'https://github.com/Radar-Cultural/radar-community/issues/22',
        )
        editorial = self.client.get(BASE + f'editorial/proposals/{proposal.pk}/').json()
        self.assertEqual(editorial['transition_history'][0]['action'], 'publish')
        self.assertNotIn('actor', editorial['transition_history'][0])

    def test_public_pages_include_only_moderated_content_and_no_private_metadata(self):
        for number in range(3):
            self.publish(self.draft(number))
        self.draft(9)
        self.submit(self.draft(10))
        self.client.force_authenticate(None)
        first = self.client.get(BASE + 'proposals/', {'page_size': 2}).json()
        second = self.client.get(BASE + 'proposals/', {'page_size': 2, 'page': 2}).json()
        self.assertEqual(first['count'], 3)
        self.assertEqual(len(first['results']), 2)
        self.assertTrue(
            {p['id'] for p in first['results']}.isdisjoint(p['id'] for p in second['results'])
        )
        self.assertEqual(self.client.get(BASE + 'proposals/', {'state': 'draft'}).status_code, 400)
        self.assertTrue(all(p['state'] == 'public' and p['published_at'] for p in first['results']))

    def test_inactive_and_deleted_accounts_cannot_access_or_leave_live_submissions(self):
        proposal = self.submit(self.draft())
        self.owner.is_active = False
        self.owner.save(update_fields=('is_active',))
        self.assertEqual(self.client.get(BASE + 'me/proposals/').status_code, 403)
        with self.assertRaises(services.ProposalConflict):
            services.moderate_proposal(
                actor=self.editor,
                pk=proposal.pk,
                action='publish',
                reason='Cuenta desactivada; no se publica automáticamente.',
            )
        self.owner.is_active = True
        self.owner.save(update_fields=('is_active',))
        proposal = services.moderate_proposal(
            actor=self.editor,
            pk=proposal.pk,
            action='publish',
            reason='Cuenta activa y propuesta revisada.',
        )
        browser = Client()
        browser.force_login(self.owner)
        self.owner.delete()
        proposal.refresh_from_db()
        self.assertIsNone(proposal.author)
        self.assertEqual(proposal.state, 'withdrawn')
        self.assertEqual(browser.get(BASE + 'me/proposals/').status_code, 403)
        self.assertFalse(Proposal.objects.public().exists())

    def test_disabled_channel_denies_create_but_preserves_draft_discard(self):
        proposal = self.draft()
        with override_settings(COMMUNITY_PROPOSALS_ENABLED=False):
            self.assertEqual(
                self.client.post(
                    BASE + 'me/proposals/', self.payload(2), format='json'
                ).status_code,
                503,
            )
            self.assertEqual(
                self.client.delete(BASE + f'me/proposals/{proposal.pk}/').status_code, 204
            )

    def test_throttle_is_additional_to_database_quotas(self):
        self.client.force_authenticate(None)
        with patch.object(ProposalThrottle, 'rate', '1/min'):
            self.assertEqual(self.client.get(BASE + 'proposals/').status_code, 200)
            self.assertEqual(self.client.get(BASE + 'proposals/').status_code, 429)

    def test_retention_is_bounded_and_never_erases_current_or_public_content(self):
        stale = self.draft(1)
        recent = self.draft(2)
        published = self.publish(self.draft(3))
        withdrawn = self.submit(self.draft(4))
        services.withdraw_proposal(actor=self.owner, pk=withdrawn.pk)
        now = timezone.now()
        Proposal.objects.filter(pk=stale.pk).update(updated_at=now - timedelta(days=91))
        Proposal.objects.filter(pk=published.pk).update(updated_at=now - timedelta(days=200))
        Proposal.objects.filter(pk=withdrawn.pk).update(withdrawn_at=now - timedelta(days=181))
        call_command('purge_proposals', dry_run=True, stdout=StringIO())
        self.assertEqual(Proposal.objects.count(), 4)
        call_command('purge_proposals', stdout=StringIO())
        self.assertFalse(Proposal.objects.filter(pk=stale.pk).exists())
        self.assertTrue(Proposal.objects.filter(pk=recent.pk).exists())
        self.assertTrue(Proposal.objects.public().filter(pk=published.pk).exists())
        withdrawn.refresh_from_db()
        self.assertEqual(withdrawn.body, '')
        self.assertIsNone(withdrawn.author)
        self.assertIsNone(withdrawn.consented_at)
        self.assertTrue(withdrawn.purged_at)
        self.assertEqual(withdrawn.transitions.first().reason, '')
        self.assertIsNone(withdrawn.transitions.first().actor)
        self.client.force_authenticate(self.editor)
        self.assertEqual(self.client.get(BASE + 'editorial/proposals/').json()['count'], 2)
        self.assertEqual(
            self.client.get(BASE + f'editorial/proposals/{withdrawn.pk}/').status_code, 404
        )

    def test_admin_moderation_has_a_real_review_form_and_cannot_edit_content(self):
        proposal = self.submit(self.draft())
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.editor)
        path = f'/admin/proposals/proposal/{proposal.pk}/change/'
        page = browser.get(path)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Decisión editorial')
        data = HiddenInputs(page.content.decode()).values
        data.update(
            decision_action='publish',
            decision_reason='Revisión mediante formulario administrativo real.',
            github_issue_link='https://github.com/Radar-Cultural/radar-community/issues/22',
            title='Este campo no es editable desde la moderación.',
            _save='Guardar',
        )
        response = browser.post(path, data)
        self.assertEqual(response.status_code, 302)
        proposal.refresh_from_db()
        self.assertEqual(proposal.state, 'public')
        self.assertEqual(proposal.title, self.payload()['title'])
        self.assertEqual(proposal.transitions.count(), 2)

    def test_admin_conflict_returns_feedback_without_fake_success_or_server_error(self):
        proposal = self.draft()
        browser = Client()
        browser.force_login(self.editor)
        path = f'/admin/proposals/proposal/{proposal.pk}/change/'
        page = browser.get(path)
        data = HiddenInputs(page.content.decode()).values
        data.update(
            decision_action='publish',
            decision_reason='Un borrador sin consentimiento no puede publicarse.',
            github_issue_link='',
            _save='Guardar',
        )
        response = browser.post(path, data, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'La acción no es compatible con el estado actual.')
        proposal.refresh_from_db()
        self.assertEqual(proposal.state, 'draft')
        self.assertFalse(proposal.transitions.exists())

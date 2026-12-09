from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import (
    OrganizationAudit,
    OrganizationInvitation,
    OrganizationMembership,
    OrganizationProfile,
    User,
)
from apps.catalog.models import Category
from apps.events.models import Event, PublicationAcceptance


class OrganizationTeamTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin-team', 'admin@example.test', is_organizer=True)
        cls.member = User.objects.create_user('member-team', 'member@example.test')
        cls.other = User.objects.create_user('outsider', 'outside@example.test', is_organizer=True)
        cls.org = OrganizationProfile.objects.create(
            official_name='Organización de prueba',
            contact_email='org@example.test',
            is_verified=True,
        )
        cls.other_org = OrganizationProfile.objects.create(
            official_name='Otra organización', contact_email='other@example.test', is_verified=True
        )
        cls.admin_link = OrganizationMembership.objects.create(
            organization=cls.org, user=cls.admin, role='admin'
        )
        cls.member_link = OrganizationMembership.objects.create(
            organization=cls.org, user=cls.member, role='editor'
        )
        OrganizationMembership.objects.create(
            organization=cls.other_org, user=cls.other, role='admin'
        )
        cls.category = Category.objects.create(name='Pruebas')

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def input(self, **fields):
        payload = {
            'publisher_id': str(self.org.pk),
            'title': 'Función ficticia de pruebas',
            'summary': 'Prueba',
            'description': 'Prueba',
            'time_zone': 'UTC',
            'starts_at': (timezone.now() + timedelta(days=3)).isoformat(),
            'attendance_mode': Event.ATTENDANCE_ONLINE,
            'online_url': 'https://example.test/online',
            'source_url': 'https://example.test/source',
            'category_ids': [str(self.category.pk)],
        }
        payload.update(fields)
        return payload

    def draft(self):
        self.client.force_authenticate(self.member)
        response = self.client.post('/api/v1/me/events/', self.input(), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        return Event.objects.get(pk=response.data['id'])

    def test_team_drafts_are_shared_and_isolated_from_other_organizations(self):
        event = self.draft()
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(f'/api/v1/me/events/{event.pk}/').status_code, 200)
        self.assertEqual(
            self.client.patch(
                f'/api/v1/me/events/{event.pk}/', {'summary': 'Corregido'}, format='json'
            ).status_code,
            200,
        )
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f'/api/v1/me/events/{event.pk}/').status_code, 404)
        self.assertEqual(
            self.client.patch(
                f'/api/v1/me/events/{event.pk}/', {'summary': 'No autorizado'}, format='json'
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post('/api/v1/me/events/', self.input(), format='json').status_code, 400
        )

    def test_revocation_removes_even_creator_access(self):
        event = self.draft()
        self.client.force_authenticate(self.admin)
        response = self.client.patch(
            f'/api/v1/organizations/{self.org.slug}/members/{self.member_link.pk}/',
            {'action': 'revoke'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.client.force_authenticate(self.member)
        # No public contributor role and no active membership remain.
        self.assertEqual(self.client.get(f'/api/v1/me/events/{event.pk}/').status_code, 403)
        self.member.is_organizer = True
        self.member.save()
        self.assertEqual(self.client.get(f'/api/v1/me/events/{event.pk}/').status_code, 404)

    def test_verification_loss_blocks_draft_edits_and_new_invitations(self):
        event = self.draft()
        self.org.is_verified = False
        self.org.save()
        self.assertIn(self.client.get(f'/api/v1/me/events/{event.pk}/').status_code, [403, 404])
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self.client.post(
                f'/api/v1/organizations/{self.org.slug}/invitations/',
                {'email': 'invite@example.test', 'role': 'editor'},
                format='json',
            ).status_code,
            403,
        )

    def test_last_admin_must_transfer_responsibility_before_leaving(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self.client.post(f'/api/v1/organizations/{self.org.slug}/leave/').status_code, 400
        )
        self.assertEqual(
            self.client.patch(
                f'/api/v1/organizations/{self.org.slug}/members/{self.member_link.pk}/',
                {'action': 'promote'},
                format='json',
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(f'/api/v1/organizations/{self.org.slug}/leave/').status_code, 204
        )
        self.assertFalse(OrganizationMembership.objects.get(pk=self.admin_link.pk).is_active)
        self.assertFalse(self.member.has_perm('events.publish_event'))

    def test_self_demote_updates_own_role_and_removes_admin_reads(self):
        self.client.force_authenticate(self.admin)
        member_path = f'/api/v1/organizations/{self.org.slug}/members/{self.member_link.pk}/'
        self.assertEqual(
            self.client.patch(member_path, {'action': 'promote'}, format='json').status_code,
            200,
        )

        own_path = f'/api/v1/organizations/{self.org.slug}/members/{self.admin_link.pk}/'
        response = self.client.patch(own_path, {'action': 'demote'}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['id'], str(self.admin_link.pk))
        self.assertEqual(response.data['role'], 'editor')
        self.assertTrue(response.data['active'])

        own = self.client.get('/api/v1/me/organizations/')
        self.assertEqual(own.status_code, 200)
        self.assertEqual(
            [(row['id'], row['role']) for row in own.data['results']],
            [(str(self.admin_link.pk), 'editor')],
        )
        self.assertEqual(
            self.client.get(f'/api/v1/organizations/{self.org.slug}/members/').status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f'/api/v1/organizations/{self.org.slug}/invitations/').status_code,
            404,
        )

    def test_self_revoke_disappears_from_own_organizations(self):
        self.client.force_authenticate(self.admin)
        member_path = f'/api/v1/organizations/{self.org.slug}/members/{self.member_link.pk}/'
        self.assertEqual(
            self.client.patch(member_path, {'action': 'promote'}, format='json').status_code,
            200,
        )

        own_path = f'/api/v1/organizations/{self.org.slug}/members/{self.admin_link.pk}/'
        response = self.client.patch(own_path, {'action': 'revoke'}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['id'], str(self.admin_link.pk))
        self.assertFalse(response.data['active'])

        own = self.client.get('/api/v1/me/organizations/')
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.data['count'], 0)
        self.assertEqual(own.data['results'], [])
        self.assertEqual(
            self.client.get(f'/api/v1/organizations/{self.org.slug}/members/').status_code,
            404,
        )

    def test_last_admin_cannot_demote_revoke_or_leave_without_mutation(self):
        self.client.force_authenticate(self.admin)
        own_path = f'/api/v1/organizations/{self.org.slug}/members/{self.admin_link.pk}/'
        for action in ('demote', 'revoke'):
            with self.subTest(action=action):
                response = self.client.patch(own_path, {'action': action}, format='json')
                self.assertEqual(response.status_code, 400, response.data)
                self.admin_link.refresh_from_db()
                self.assertEqual(self.admin_link.role, 'admin')
                self.assertTrue(self.admin_link.is_active)
                self.assertIsNone(self.admin_link.revoked_at)
                self.assertFalse(OrganizationAudit.objects.filter(organization=self.org).exists())

        response = self.client.post(f'/api/v1/organizations/{self.org.slug}/leave/')
        self.assertEqual(response.status_code, 400, response.data)
        self.admin_link.refresh_from_db()
        self.assertEqual(self.admin_link.role, 'admin')
        self.assertTrue(self.admin_link.is_active)
        self.assertIsNone(self.admin_link.revoked_at)
        self.assertFalse(OrganizationAudit.objects.filter(organization=self.org).exists())

    def invite(self, role='editor'):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f'/api/v1/organizations/{self.org.slug}/invitations/',
            {'email': self.other.email, 'role': role},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.json()

    def test_invitation_requires_correct_person_and_is_single_use(self):
        data = self.invite()
        invitation = OrganizationInvitation.objects.get(pk=data['id'])
        self.assertNotEqual(invitation.token_hash, data['token'])
        self.client.force_authenticate(self.member)
        self.assertEqual(
            self.client.post(
                '/api/v1/organization-invitations/accept/', {'token': data['token']}, format='json'
            ).status_code,
            403,
        )
        self.client.force_authenticate(self.other)
        response = self.client.post(
            '/api/v1/organization-invitations/accept/', {'token': data['token']}, format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['role'], 'editor')
        self.assertEqual(
            self.client.post(
                '/api/v1/organization-invitations/accept/', {'token': data['token']}, format='json'
            ).status_code,
            400,
        )
        self.assertTrue(OrganizationAudit.objects.filter(action='accepted').exists())

    def test_expired_revoked_and_demoted_inviter_tokens_do_not_grant_access(self):
        data = self.invite()
        OrganizationInvitation.objects.filter(pk=data['id']).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.client.force_authenticate(self.other)
        self.assertEqual(
            self.client.post(
                '/api/v1/organization-invitations/accept/', {'token': data['token']}, format='json'
            ).status_code,
            400,
        )
        data = self.invite()
        self.assertEqual(
            self.client.delete(
                f'/api/v1/organizations/{self.org.slug}/invitations/{data["id"]}/'
            ).status_code,
            204,
        )
        self.client.force_authenticate(self.other)
        self.assertEqual(
            self.client.post(
                '/api/v1/organization-invitations/accept/', {'token': data['token']}, format='json'
            ).status_code,
            400,
        )
        data = self.invite()
        OrganizationMembership.objects.filter(pk=self.admin_link.pk).update(is_active=False)
        self.client.force_authenticate(self.other)
        self.assertEqual(
            self.client.post(
                '/api/v1/organization-invitations/accept/', {'token': data['token']}, format='json'
            ).status_code,
            400,
        )

    def test_non_admin_cannot_invite_or_manage_another_team(self):
        self.client.force_authenticate(self.member)
        self.assertEqual(
            self.client.get(f'/api/v1/organizations/{self.org.slug}/members/').status_code, 404
        )
        self.assertEqual(
            self.client.post(
                f'/api/v1/organizations/{self.org.slug}/invitations/',
                {'email': self.other.email, 'role': 'admin'},
                format='json',
            ).status_code,
            404,
        )
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self.client.get(f'/api/v1/organizations/{self.other_org.slug}/members/').status_code,
            404,
        )

    def test_real_organizer_attribution_is_separate_from_publisher(self):
        self.client.force_authenticate(self.member)
        spoof = self.client.post(
            '/api/v1/me/events/', self.input(organizer_id=str(self.other_org.pk)), format='json'
        )
        self.assertEqual(spoof.status_code, 400)
        source = self.client.post(
            '/api/v1/me/events/',
            self.input(
                organizer_id=str(self.other_org.pk),
                contribution_role=Event.CONTRIBUTION_PUBLIC_SOURCE,
            ),
            format='json',
        )
        self.assertEqual(source.status_code, 201, source.data)
        event = Event.objects.get(pk=source.data['id'])
        self.assertEqual(event.publisher_id, self.org.pk)
        self.assertEqual(event.organizer_id, self.other_org.pk)
        self.assertEqual(event.publication_status, Event.PUBLICATION_DRAFT)

    def test_submission_records_acceptance_and_locks_editing(self):
        event = self.draft()
        path = f'/api/v1/me/events/{event.pk}/submit/'
        response = self.client.post(
            path, {'confirms_accuracy': 'false', 'confirms_rights': 'true'}, format='json'
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(PublicationAcceptance.objects.filter(event=event).exists())
        response = self.client.post(
            path, {'confirms_accuracy': True, 'confirms_rights': True}, format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            PublicationAcceptance.objects.get(event=event).accepted_by_id, self.member.pk
        )
        self.assertEqual(
            self.client.patch(
                f'/api/v1/me/events/{event.pk}/', {'summary': 'Cambio'}, format='json'
            ).status_code,
            403,
        )
        self.assertEqual(APIClient().get(f'/api/v1/events/{event.slug}/').status_code, 404)

    def test_membership_management_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.admin)
        response = client.post(
            f'/api/v1/organizations/{self.org.slug}/invitations/',
            {'email': self.other.email, 'role': 'editor'},
            format='json',
        )
        self.assertEqual(response.status_code, 403)

    @override_settings(COMMUNITY_CONTRIBUTIONS_ENABLED=False)
    def test_production_feature_gate_blocks_team_writes(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self.client.post(
                f'/api/v1/organizations/{self.org.slug}/invitations/',
                {'email': self.other.email, 'role': 'editor'},
                format='json',
            ).status_code,
            403,
        )

    def test_discard_draft_is_private_audited_and_cannot_remove_other_team_or_review(self):
        event = self.draft()
        path = f'/api/v1/me/events/{event.pk}/'
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.delete(path).status_code, 404)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(path).status_code, 204)
        event.refresh_from_db()
        self.assertEqual(event.publication_status, Event.PUBLICATION_ARCHIVED)
        self.assertEqual(self.client.get(path).status_code, 404)
        decision = event.publication_decisions.get()
        self.assertEqual(decision.actor_id, self.admin.pk)
        self.assertEqual(decision.previous_status, Event.PUBLICATION_DRAFT)
        self.assertEqual(decision.new_status, Event.PUBLICATION_ARCHIVED)
        event = self.draft()
        event.publication_status = Event.PUBLICATION_REVIEW
        event.save()
        self.assertEqual(self.client.delete(f'/api/v1/me/events/{event.pk}/').status_code, 403)

    def test_discard_parent_requires_active_children_to_be_discarded_first(self):
        parent = self.draft()
        parent.event_kind = Event.KIND_SERIES
        parent.save()
        child = self.draft()
        child.parent = parent
        child.save()
        path = f'/api/v1/me/events/{parent.pk}/'
        self.assertEqual(self.client.delete(path).status_code, 400)
        self.assertEqual(self.client.delete(f'/api/v1/me/events/{child.pk}/').status_code, 204)
        self.assertEqual(self.client.delete(path).status_code, 204)

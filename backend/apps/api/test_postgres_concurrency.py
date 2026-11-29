"""Real transaction tests: SQLite cannot prove PostgreSQL row/advisory locking."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.core.exceptions import ValidationError
from django.db import connection, connections, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from apps.accounts.models import OrganizationMembership, OrganizationProfile, User
from apps.accounts.services.teams import accept, change_member, invite
from apps.events.models import Event


@skipUnless(connection.vendor == 'postgresql', 'Requires PostgreSQL transaction locks')
class PostgresConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.a = User.objects.create_user('concurrent-a', 'concurrent-a@example.test')
        self.b = User.objects.create_user('concurrent-b', 'concurrent-b@example.test')
        self.organization = OrganizationProfile.objects.create(
            official_name='Equipo de prueba concurrente', is_verified=True
        )
        for user in (self.a, self.b):
            OrganizationMembership.objects.create(
                organization=self.organization, user=user, role='admin'
            )

    def race(self, operation):
        barrier = Barrier(2)

        def worker(index):
            connections.close_all()
            try:
                barrier.wait(timeout=5)
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute("SET LOCAL statement_timeout = '5s'")
                    operation(index)
                return 'saved'
            except ValidationError:
                return 'rejected'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            tasks = [executor.submit(worker, index) for index in range(2)]
            return [task.result(timeout=12) for task in tasks]

    def test_simultaneous_opposite_parent_changes_cannot_create_cycle(self):
        events = [
            Event.objects.create(
                title=f'Serie de prueba {index}',
                summary='Prueba',
                description='Prueba',
                created_by=self.a,
                starts_at=timezone.now(),
                event_kind=Event.KIND_SERIES,
                external_organizer_name='Equipo de prueba',
                source_url='https://example.test',
            )
            for index in range(2)
        ]
        # Both instances keep parent relations loaded before either transaction begins.
        events[0].parent = events[1]
        events[1].parent = events[0]
        self.assertCountEqual(self.race(lambda index: events[index].save()), ['saved', 'rejected'])
        for event in events:
            event.refresh_from_db()
        self.assertEqual(sum(event.parent_id is not None for event in events), 1)

    def test_concurrent_self_demotions_preserve_one_active_admin(self):
        users = [self.a, self.b]

        def operation(index):
            member = OrganizationMembership.objects.get(
                organization=self.organization, user=users[index]
            )
            change_member(
                self.organization.slug, actor=users[index], member_id=member.pk, action='demote'
            )

        self.assertCountEqual(self.race(operation), ['saved', 'rejected'])
        self.assertEqual(
            self.organization.memberships.filter(role='admin', is_active=True).count(), 1
        )

    def test_invitation_can_only_be_consumed_once_under_race(self):
        person = User.objects.create_user('invited-person', 'invited-person@example.test')
        invitation, token = invite(
            self.organization.slug, actor=self.a, email=person.email, role='editor'
        )
        self.assertCountEqual(
            self.race(lambda index: accept(token, actor=person)), ['saved', 'rejected']
        )
        invitation.refresh_from_db()
        self.assertIsNotNone(invitation.accepted_at)
        self.assertEqual(self.organization.memberships.filter(user=person).count(), 1)
        self.assertEqual(self.organization.team_audit.filter(action='accepted').count(), 1)

"""Real PostgreSQL transactions prove commit-ordered notices and idempotent writes."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from threading import Event as ThreadEvent
from unittest import skipUnless

from django.core.cache import cache
from django.db import connection, connections, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from apps.accounts.models import OrganizationMembership, OrganizationProfile, User
from apps.catalog.models import Category
from apps.events.models import Event, lock_event_writes

from . import services
from .models import EventBinding, EventProposal, SiteChange, SiteCredential


@skipUnless(connection.vendor == 'postgresql', 'Requires PostgreSQL row/advisory locks')
@override_settings(SITE_INTEGRATIONS_ENABLED=True, COMMUNITY_CONTRIBUTIONS_ENABLED=True)
class SiteChangeConcurrencyTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user('journal-owner', 'journal@example.test')
        self.organization = OrganizationProfile.objects.create(
            official_name='Equipo aislado', contact_email='org@example.test', is_verified=True
        )
        OrganizationMembership.objects.create(
            organization=self.organization, user=self.owner, role='admin'
        )
        self.integration = services.create(
            self.organization.slug, self.owner, 'Sitio aislado', 'events.example.com'
        )
        self.integration.verified_at = timezone.now()
        self.integration.save(update_fields=('verified_at',))
        self.credential, _ = services.issue(
            self.organization.slug,
            self.integration.pk,
            self.owner,
            ['events:propose', 'events:sync'],
        )
        self.categories = [
            Category.objects.create(name=f'Categoría aislada {index}') for index in range(2)
        ]
        self.bindings = []
        for index, category in enumerate(self.categories):
            event = Event.objects.create(
                title=f'Función ficticia {index}',
                summary='Prueba aislada',
                description='Prueba',
                created_by=self.owner,
                publisher=self.organization,
                external_organizer_name='Responsable de prueba',
                time_zone='UTC',
                starts_at=timezone.now() + timedelta(days=2),
                attendance_mode=Event.ATTENDANCE_ONLINE,
                online_url='https://events.example.com/live',
                source_url=f'https://events.example.com/event/{index}',
                publication_status=Event.PUBLICATION_PUBLISHED,
            )
            event.categories.add(category)
            with transaction.atomic():
                lock_event_writes()
                binding = EventBinding.objects.create(
                    integration=self.integration,
                    origin_id=f'fixture-{index}',
                    event=event,
                    canonical_id=event.pk,
                    source_revision=1,
                )
                SiteChange.objects.create(binding=binding)
            self.bindings.append(binding)

    def test_later_writer_cannot_commit_a_journal_id_before_earlier_writer(self):
        _, cursor, _ = services.changes(self.integration, '', 20)
        held, release, second_started, second_committed = (ThreadEvent() for _ in range(4))

        def first():
            connections.close_all()
            try:
                with transaction.atomic():
                    category = Category.objects.get(pk=self.categories[0].pk)
                    category.name = 'Cambio A confirmado primero'
                    category.save()
                    notice = SiteChange.objects.filter(binding=self.bindings[0]).latest('pk').pk
                    held.set()
                    if not release.wait(10):
                        raise AssertionError('First transaction was not released')
                return notice
            finally:
                connections.close_all()

        def second():
            connections.close_all()
            try:
                with transaction.atomic():
                    category = Category.objects.get(pk=self.categories[1].pk)
                    category.name = 'Cambio B espera a A'
                    second_started.set()
                    category.save()
                    notice = SiteChange.objects.filter(binding=self.bindings[1]).latest('pk').pk
                second_committed.set()
                return notice
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            first_result = pool.submit(first)
            self.assertTrue(held.wait(5))
            second_result = pool.submit(second)
            try:
                self.assertTrue(second_started.wait(5))
                self.assertFalse(second_committed.wait(0.25))
                before, before_cursor, _ = services.changes(self.integration, cursor, 20)
                self.assertEqual(before, [])
            finally:
                release.set()
            first_id, second_id = first_result.result(timeout=10), second_result.result(timeout=10)
        self.assertLess(first_id, second_id)
        after, _, more = services.changes(self.integration, before_cursor, 20)
        self.assertFalse(more)
        self.assertEqual([row.pk for row in after], [first_id, second_id])
        self.assertEqual({row.binding_id for row in after}, {item.pk for item in self.bindings})

    def test_simultaneous_identical_proposals_create_one_version(self):
        barrier = Barrier(2)
        data = {
            'title': 'Propuesta ficticia concurrente',
            'summary': 'Prueba',
            'description': 'Prueba',
            'time_zone': 'UTC',
            'starts_at': (timezone.now() + timedelta(days=3)).isoformat(),
            'attendance_mode': Event.ATTENDANCE_ONLINE,
            'online_url': 'https://events.example.com/live',
            'source_url': 'https://events.example.com/new',
            'external_organizer_name': 'Responsable de prueba',
            'contribution_role': Event.CONTRIBUTION_PUBLIC_SOURCE,
            'category_ids': [str(self.categories[0].pk)],
        }

        def submit():
            connections.close_all()
            try:
                credential = SiteCredential.objects.select_related(
                    'integration__organization', 'issued_by'
                ).get(pk=self.credential.pk)
                barrier.wait(timeout=5)
                _, created = services.propose(
                    credential, origin_id='concurrent', revision=1, action='upsert', event=data
                )
                return created
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: submit(), range(2)))
        self.assertEqual(sorted(outcomes), [False, True])
        self.assertEqual(
            EventBinding.objects.filter(
                integration=self.integration, origin_id='concurrent'
            ).count(),
            1,
        )
        self.assertEqual(EventProposal.objects.filter(binding__origin_id='concurrent').count(), 1)

    def test_catalog_change_and_notice_rollback_together(self):
        before_count = SiteChange.objects.count()
        before_revision = EventBinding.objects.get(pk=self.bindings[0].pk).radar_revision
        event = Event.objects.get(pk=self.bindings[0].event_id)
        before_updated = event.updated_at
        before_name = self.categories[0].name
        with self.assertRaises(RuntimeError), transaction.atomic():
            self.categories[0].name = 'Cambio que debe revertirse'
            self.categories[0].save()
            self.assertGreater(SiteChange.objects.count(), before_count)
            raise RuntimeError('Rollback de prueba')
        self.assertEqual(SiteChange.objects.count(), before_count)
        self.assertEqual(
            EventBinding.objects.get(pk=self.bindings[0].pk).radar_revision, before_revision
        )
        self.assertEqual(Event.objects.get(pk=event.pk).updated_at, before_updated)
        self.assertEqual(Category.objects.get(pk=self.categories[0].pk).name, before_name)

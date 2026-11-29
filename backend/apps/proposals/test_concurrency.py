"""Actual PostgreSQL row-lock tests; SQLite cannot validate the quota race."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection, connections, transaction
from django.test import TransactionTestCase, override_settings

from . import services
from .models import Proposal


@skipUnless(connection.vendor == 'postgresql', 'Requires PostgreSQL row locks')
@override_settings(COMMUNITY_PROPOSALS_ENABLED=True)
class ProposalConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            'proposal-race', 'proposal-race@example.test'
        )

    def fields(self, number):
        return {
            'kind': 'proposal',
            'title': f'Prueba {number}',
            'body': f'Contenido de prueba {number}',
        }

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
            except (services.ProposalConflict, services.ProposalQuota):
                return 'rejected'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = [pool.submit(worker, index) for index in range(2)]
            return [task.result(timeout=12) for task in tasks]

    def test_simultaneous_duplicate_creations_have_one_canonical_private_proposal(self):
        self.assertCountEqual(
            self.race(
                lambda index: services.create_proposal(actor=self.owner, fields=self.fields(1))
            ),
            ['saved', 'rejected'],
        )
        self.assertEqual(Proposal.objects.count(), 1)

    def test_simultaneous_distinct_creations_cannot_exceed_pending_quota(self):
        for number in range(19):
            services.create_proposal(actor=self.owner, fields=self.fields(number))
        self.assertCountEqual(
            self.race(
                lambda index: services.create_proposal(
                    actor=self.owner, fields=self.fields(100 + index)
                )
            ),
            ['saved', 'rejected'],
        )
        self.assertEqual(Proposal.objects.count(), 20)

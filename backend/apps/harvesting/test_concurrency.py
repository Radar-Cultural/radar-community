"""These races require PostgreSQL; SQLite is not evidence of row/advisory lock behavior."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection, connections, transaction
from django.test import TransactionTestCase, override_settings

from apps.events.models import Event

from .models import Record, Revision
from .services import HarvestConflict, collect, configure_source, review


@skipUnless(connection.vendor == 'postgresql', 'Requires PostgreSQL transaction/advisory locks')
@override_settings(HARVESTING_ENABLED=True)
class HarvestConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.editor = get_user_model().objects.create_user(
            'harvest-race', 'harvest-race@example.org', is_staff=True, is_superuser=True
        )
        rights = {
            field: {'id': 'CC0-1.0', 'evidence': 'Prueba sintética aislada.'}
            for field in ('facts', 'description')
        }
        self.source = configure_source(
            actor=self.editor,
            slug='race',
            name='Fuente DEMO aislada',
            base_url='https://culture.example.org/',
            formats=['jsonld'],
            rights=rights,
            authorization='Autorización sintética de prueba de concurrencia.',
            time_zone='Europe/Paris',
            apply=True,
        )
        self.content = json.dumps(
            {
                '@context': 'https://schema.org',
                '@type': 'Event',
                '@id': 'https://culture.example.org/race',
                'url': 'https://culture.example.org/race',
                'name': 'DEMO concurrencia aislada',
                'description': 'Datos ficticios sólo para pruebas.',
                'startDate': '2030-06-10T18:00:00+02:00',
                'eventAttendanceMode': 'https://schema.org/OnlineEventAttendanceMode',
                'location': {'@type': 'VirtualLocation', 'url': 'https://culture.example.org/live'},
                'organizer': {'@type': 'Organization', 'name': 'Organizador de prueba'},
                'isAccessibleForFree': True,
            }
        )

    def collect(self):
        return collect(
            actor=self.editor,
            source_slug=self.source.slug,
            format='jsonld',
            content=self.content,
            file_sha256=hashlib.sha256(self.content.encode()).hexdigest(),
            apply=True,
        )

    def race(self, operation):
        barrier = Barrier(2)

        def worker():
            connections.close_all()
            try:
                barrier.wait(timeout=5)
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute("SET LOCAL statement_timeout = '5s'")
                    return operation()
            except HarvestConflict:
                return 'conflict'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = [pool.submit(worker) for _ in range(2)]
            return [task.result(timeout=12) for task in tasks]

    def test_simultaneous_receipts_have_one_record_and_one_pending_revision(self):
        results = self.race(lambda: self.collect()['created'])
        self.assertCountEqual(results, [0, 1])
        self.assertEqual(Record.objects.count(), 1)
        self.assertEqual(Revision.objects.count(), 1)
        self.assertFalse(Event.objects.exists())

    def test_simultaneous_approvals_have_one_publication_and_a_conflict(self):
        report = self.collect()
        identifier = report['revisions'][0]['id']
        results = self.race(
            lambda: (
                review(
                    actor=self.editor,
                    revision_id=identifier,
                    accept=True,
                    reason='Revisión sintética de prueba concurrente.',
                ).state
            )
        )
        self.assertCountEqual(results, ['accepted', 'conflict'])
        event = Event.objects.public().get()
        self.assertEqual(event.acceptances.count(), 1)
        self.assertEqual(event.publication_decisions.count(), 2)

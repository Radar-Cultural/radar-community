import io
import json
from unittest.mock import Mock, patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from .management.commands.sync_luna_export import MAX_BYTES, NoRedirect, checked_url, fetch_pages


class Response(io.BytesIO):
    status = 200


def page(items=None, revision=1, next_url=None):
    return json.dumps(
        {
            'version': 1,
            'source': {'id': 'luna', 'url': 'https://luna.alf4.org/'},
            'snapshot_revision': revision,
            'items': items or [],
            'next': next_url,
        }
    ).encode()


class LunaSyncBoundaryTests(SimpleTestCase):
    def run_fetch(self, bodies):
        opener = Mock()
        opener.open.side_effect = [Response(body) for body in bodies]
        with patch(
            'apps.harvesting.management.commands.sync_luna_export.build_opener', return_value=opener
        ):
            return fetch_pages()

    def test_empty_feed_never_implies_withdrawal(self):
        pages, count, revision = self.run_fetch([page(), page()])
        self.assertEqual((pages, count, revision), ([], 0, 1))

    def test_cross_origin_pagination_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.run_fetch([page(next_url='https://other.example/export')])
        for url in (
            'http://luna.alf4.org/oleexport/v1/events.json',
            'https://127.0.0.1/oleexport/v1/events.json',
            'https://luna.alf4.org/oleexport/v1/events.json?token=',
            'https://luna.alf4.org/private',
        ):
            with self.subTest(url=url), self.assertRaises(ValidationError):
                checked_url(url)
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, '', {}, 'https://other'))

    def test_snapshot_changes_and_duplicate_receipts_are_rejected(self):
        with self.assertRaises(ValidationError):
            self.run_fetch([page(), page(revision=2)])
        receipt = {'source_id': str(uuid4()), 'status': 'published'}
        with self.assertRaises(ValidationError):
            self.run_fetch([page([receipt]), page([receipt])])

    def test_oversize_body_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.run_fetch([b' ' * (MAX_BYTES + 1)])

    @override_settings(FRONTEND_ORIGIN='https://radarcultural.mx')
    def test_production_target_is_refused_without_queries_or_network(self):
        with patch('apps.harvesting.management.commands.sync_luna_export.fetch_pages') as fetch:
            with self.assertRaises(CommandError):
                call_command('sync_luna_export', actor='not-a-real-account', apply=True)
            fetch.assert_not_called()

"""Reject ambiguous instants and impossible dates before querying or persisting."""

from datetime import UTC, datetime
from types import SimpleNamespace

from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from .contribution_views import EventDraftInput


class DateTimeBoundaryTests(SimpleTestCase):
    def payload(self):
        return {
            'title': 'Fixture de contrato sin persistencia',
            'summary': 'Prueba aislada',
            'description': 'Prueba aislada de una entrada temporal.',
            'starts_at': '2027-04-10T19:00:00+02:00',
            'time_zone': 'Europe/Paris',
            'attendance_mode': 'OnlineEventAttendanceMode',
            'online_url': 'https://example.org/event',
            'source_url': 'https://example.org/source',
            'external_organizer_name': 'Fixture sin datos reales',
            'contribution_role': 'public_source',
        }

    def serializer(self, data):
        return EventDraftInput(
            data=data, context={'request': SimpleNamespace(user=AnonymousUser())}
        )

    def test_aware_input_preserves_instant_independently_of_server_timezone(self):
        serializer = self.serializer(self.payload())
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            serializer.validated_data['starts_at'].astimezone(UTC),
            datetime(2027, 4, 10, 17, tzinfo=UTC),
        )

    def test_naive_start_and_end_are_rejected_instead_of_assuming_mexico(self):
        for field in ('starts_at', 'ends_at'):
            payload = self.payload()
            payload[field] = '2027-04-10T19:00:00'
            serializer = self.serializer(payload)
            self.assertFalse(serializer.is_valid())
            self.assertIn(field, serializer.errors)

    def test_impossible_or_excessively_long_input_is_a_validation_error(self):
        for value in ('2027-13-10T19:00:00Z', '2027-02-30T19:00:00Z', '2' * 70):
            serializer = self.serializer(dict(self.payload(), starts_at=value))
            self.assertFalse(serializer.is_valid())
            self.assertIn('starts_at', serializer.errors)

    def test_impossible_public_date_filters_return_400_without_database_access(self):
        for route in (
            '/api/v1/events/?from=2027-13-10T19:00:00Z',
            '/api/v1/events/nearby/?lat=45&lon=2&from=2027-02-30T19:00:00Z',
        ):
            response = APIClient().get(route)
            self.assertEqual(response.status_code, 400)
            self.assertIn('from', response.json()['errors'])

    def test_default_geographic_window_near_datetime_max_returns_400(self):
        response = APIClient().get('/api/v1/events/nearby/?lat=45&lon=2&from=9999-12-31T19:00:00Z')
        self.assertEqual(response.status_code, 400)
        self.assertIn('to', response.json()['errors'])

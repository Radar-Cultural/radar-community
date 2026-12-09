"""Public source selection remains bounded and uses the canonical publication gates."""

from datetime import timedelta
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import OrganizationProfile, User
from apps.accounts.public_organizations import (
    OrganizationQueryError,
    agenda_selection,
    organization_events,
)
from apps.events.models import Event, EventScheduleItem


class AgendaSourcesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('fictitious-sources-owner', 'sources@example.test')
        cls.first = OrganizationProfile.objects.create(
            official_name='FICTICIA · Fuente A', is_verified=True
        )
        cls.second = OrganizationProfile.objects.create(
            official_name='FICTICIA · Fuente B', is_verified=True
        )
        cls.unverified = OrganizationProfile.objects.create(
            official_name='FICTICIA · Fuente sin verificar', is_verified=False
        )
        cls.first_only = cls.event('FICTICIA · Primera', organizer=cls.first)
        cls.second_only = cls.event('FICTICIA · Segunda', organizer=cls.second)
        cls.shared = cls.event('FICTICIA · Compartida', organizer=cls.first, publisher=cls.second)
        cls.not_verified = cls.event('FICTICIA · Pendiente', organizer=cls.unverified)
        cls.draft = cls.event(
            'FICTICIA · Borrador',
            organizer=cls.second,
            publication_status=Event.PUBLICATION_DRAFT,
        )
        cls.withdrawn = cls.event(
            'FICTICIA · Retirada',
            organizer=cls.second,
            visibility_status=Event.VISIBILITY_REMOVED,
        )
        cls.private_parent = cls.event(
            'FICTICIA · Ancestro privado',
            organizer=cls.second,
            event_kind=Event.KIND_SERIES,
            publication_status=Event.PUBLICATION_DRAFT,
        )
        cls.hidden_child = cls.event(
            'FICTICIA · Hija de ancestro privado',
            organizer=cls.second,
            parent=cls.private_parent,
        )
        cls.future_program = cls.event(
            'FICTICIA · Programa con función futura',
            organizer=cls.second,
            event_kind=Event.KIND_SERIES,
            starts_at=timezone.now() - timedelta(days=10),
        )
        EventScheduleItem.objects.create(
            event=cls.future_program,
            title='FICTICIA · Función futura',
            starts_at=timezone.now() + timedelta(days=2),
        )
        cls.future_child_series = cls.event(
            'FICTICIA · Serie con hija futura',
            organizer=cls.second,
            event_kind=Event.KIND_SERIES,
            starts_at=timezone.now() - timedelta(days=10),
        )
        cls.future_child = cls.event(
            'FICTICIA · Hija pública futura',
            organizer=cls.second,
            parent=cls.future_child_series,
        )

    @classmethod
    def event(cls, title, **values):
        defaults = {
            'title': title,
            'summary': 'Resumen ficticio',
            'description': 'Descripción ficticia',
            'starts_at': timezone.now() + timedelta(days=3),
            'time_zone': 'Europe/Paris',
            'created_by': cls.user,
            'publication_status': Event.PUBLICATION_PUBLISHED,
            'source_url': 'https://example.test/event',
            'attendance_mode': Event.ATTENDANCE_ONLINE,
            'online_url': 'https://example.test/online',
        }
        return Event.objects.create(**(defaults | values))

    def ids(self, selection=None, *, source_ids=None):
        selection = selection or agenda_selection({})
        return [
            item.pk for item in organization_events(self.first, selection, source_ids=source_ids)
        ]

    def test_omitted_sources_keep_the_own_agenda_and_public_roles(self):
        self.assertEqual(
            set(self.ids()),
            {self.first_only.pk, self.shared.pk},
        )
        self.assertEqual(
            self.ids(agenda_selection({'role': 'publisher'})),
            [],
        )
        self.assertEqual(
            self.ids(agenda_selection({'role': 'organizer'})),
            self.ids(),
        )

    def test_verified_source_ids_follow_roles_without_duplicate_rows(self):
        both = self.ids(source_ids=[self.first.pk, self.second.pk, self.first.pk])
        self.assertEqual(
            set(both),
            {self.first_only.pk, self.second_only.pk, self.shared.pk, self.future_child.pk},
        )
        self.assertEqual(len(both), len(set(both)))
        self.assertEqual(
            set(self.ids(agenda_selection({'role': 'organizer'}), source_ids=[self.second.pk])),
            {self.second_only.pk, self.future_child.pk},
        )
        self.assertEqual(
            set(self.ids(agenda_selection({'role': 'publisher'}), source_ids=[self.second.pk])),
            {self.shared.pk},
        )
        self.assertEqual(self.ids(source_ids=[]), [])
        self.assertEqual(self.ids(source_ids=[self.unverified.pk]), [])

    def test_source_selection_never_bypasses_withdrawal_or_private_ancestors(self):
        ids = set(self.ids(source_ids=[self.second.pk, self.unverified.pk]))
        self.assertNotIn(self.not_verified.pk, ids)
        self.assertNotIn(self.draft.pk, ids)
        self.assertNotIn(self.withdrawn.pk, ids)
        self.assertNotIn(self.hidden_child.pk, ids)

    def test_future_group_functions_remain_upcoming_for_selected_sources(self):
        selection = agenda_selection({'event_kind': 'series'})
        upcoming = set(self.ids(selection, source_ids=[self.second.pk]))
        self.assertIn(self.future_program.pk, upcoming)
        self.assertIn(self.future_child_series.pk, upcoming)
        self.assertNotIn(self.private_parent.pk, upcoming)
        past = set(
            self.ids(
                agenda_selection({'event_kind': 'series', 'period': 'past'}),
                source_ids=[self.second.pk],
            )
        )
        self.assertNotIn(self.future_program.pk, past)
        self.assertNotIn(self.future_child_series.pk, past)

    def test_twenty_unique_sources_are_allowed_and_twenty_one_fail_before_query(self):
        ids = [uuid4() for _ in range(20)]
        self.assertEqual(self.ids(source_ids=[*ids, ids[0]]), [])
        with self.assertRaisesMessage(OrganizationQueryError, 'veinte organizaciones'):
            self.ids(source_ids=[*ids, uuid4()])

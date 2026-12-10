"""Real Admin GET/POST round trips must not rewrite untouched event instants."""

from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser

from django.contrib.auth.models import Permission
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Category

from .models import Event, EventDateChange, EventScheduleItem


class InputValues(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        if tag != 'input':
            return
        attributes = dict(attrs)
        if name := attributes.get('name'):
            self.fields[name] = attributes

    def value(self, name):
        return self.fields[name].get('value', '')


class AdminDatetimePrecisionTests(TestCase):
    def setUp(self):
        self.enterContext(timezone.override('America/Mexico_City'))
        self.publisher = User.objects.create_superuser(
            username='fictitious-precise-publisher',
            email='fictitious-precise-publisher@example.test',
            password='fictitious-test-password',
        )
        self.category = Category.objects.create(name='FICTICIA · Prueba horaria')
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.publisher)

    def event_with_schedule(self, suffix):
        start = datetime(2027, 3, 10, 19, 0, 33, 123456, tzinfo=UTC)
        end = datetime(2027, 3, 10, 20, 30, 33, 654321, tzinfo=UTC)
        event = Event.objects.create(
            title=f'FICTICIA · Evento horario {suffix}',
            summary='Prueba aislada del formulario administrativo.',
            description='No representa programación real.',
            starts_at=start,
            ends_at=end,
            time_zone='Europe/Paris',
            attendance_mode=Event.ATTENDANCE_ONLINE,
            online_url='https://example.test/ver',
            source_url='https://example.test/fuente',
            external_organizer_name='FICTICIA · Organizadora',
            created_by=self.publisher,
            publication_status=Event.PUBLICATION_REVIEW,
        )
        event.categories.add(self.category)
        schedule = EventScheduleItem.objects.create(
            event=event,
            title='FICTICIA · Actividad interna',
            position=0,
            starts_at=start + timedelta(minutes=15, microseconds=-12234),
            ends_at=start + timedelta(minutes=45, microseconds=209988),
        )
        return event, schedule

    def get_inputs(self, event, language):
        path = reverse('admin:events_event_change', args=[event.pk])
        response = self.client.get(path, HTTP_ACCEPT_LANGUAGE=language)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'admin/js/admin/DateTimeShortcuts.js')
        self.assertContains(response, 'events/admin-datetimes.css')
        parser = InputValues()
        parser.feed(response.content.decode())
        return path, parser

    def post_data(self, event, schedule, inputs, status):
        data = {
            'title': event.title,
            'summary': event.summary,
            'description': event.description,
            'event_kind': event.event_kind,
            'language_code': '',
            'time_zone': event.time_zone,
            'event_status': event.event_status,
            'attendance_mode': event.attendance_mode,
            'publication_status': status,
            'place': '',
            'location_details': '',
            'online_url': event.online_url,
            'organizer': '',
            'external_organizer_name': event.external_organizer_name,
            'contribution_role': event.contribution_role,
            'source_url': event.source_url,
            'admission_type': Event.ADMISSION_FREE,
            'admission_options': '[]',
            'links': '[]',
            'image_url': '',
            'image_license': Event.IMAGE_ALL_RIGHTS,
            'image_credit': '',
            'image_source_url': '',
            'description_license': Event.DESCRIPTION_CC0,
            'categories': [str(self.category.pk)],
            'schedule_items-0-id': inputs.value('schedule_items-0-id'),
            'schedule_items-0-event': str(event.pk),
            'schedule_items-0-title': schedule.title,
            'schedule_items-0-position': str(schedule.position),
        }
        for name in (
            'starts_at_0',
            'starts_at_1',
            'ends_at_0',
            'ends_at_1',
            'schedule_items-0-starts_at_0',
            'schedule_items-0-starts_at_1',
            'schedule_items-0-ends_at_0',
            'schedule_items-0-ends_at_1',
        ):
            data[name] = inputs.value(name)
        for prefix in (
            'schedule_items',
            'contributors',
            'publication_decisions',
            'date_changes',
        ):
            for name in ('TOTAL_FORMS', 'INITIAL_FORMS', 'MIN_NUM_FORMS', 'MAX_NUM_FORMS'):
                data[f'{prefix}-{name}'] = inputs.value(f'{prefix}-{name}')
        return data

    def save(self, path, data, language):
        token = self.client.cookies['csrftoken'].value
        response = self.client.post(
            path, data, HTTP_X_CSRFTOKEN=token, HTTP_ACCEPT_LANGUAGE=language
        )
        self.assertEqual(
            response.status_code,
            302,
            (
                response.context['adminform'].form.errors,
                [
                    (inline.formset.prefix, inline.formset.errors)
                    for inline in response.context['inline_admin_formsets']
                ],
            )
            if response.context
            else None,
        )

    def test_get_post_publish_preserves_all_microseconds_in_four_locales(self):
        for language in ('es', 'en', 'fr', 'pt'):
            with self.subTest(language=language):
                event, schedule = self.event_with_schedule(language)
                original = (
                    event.starts_at,
                    event.ends_at,
                    schedule.starts_at,
                    schedule.ends_at,
                )
                path, inputs = self.get_inputs(event, language)
                for name, instant in (
                    ('starts_at', event.starts_at),
                    ('ends_at', event.ends_at),
                    ('schedule_items-0-starts_at', schedule.starts_at),
                    ('schedule_items-0-ends_at', schedule.ends_at),
                ):
                    self.assertTrue(inputs.value(f'{name}_0'))
                    self.assertEqual(
                        inputs.value(f'{name}_1'),
                        timezone.localtime(instant).strftime('%H:%M:%S.%f'),
                    )
                    self.assertIn('vTimeField', inputs.fields[f'{name}_1'].get('class', ''))
                    self.assertEqual(inputs.fields[f'{name}_1'].get('size'), '15')
                self.save(
                    path,
                    self.post_data(event, schedule, inputs, Event.PUBLICATION_PUBLISHED),
                    language,
                )
                event.refresh_from_db()
                schedule.refresh_from_db()
                self.assertEqual(event.publication_status, Event.PUBLICATION_PUBLISHED)
                self.assertEqual(
                    (event.starts_at, event.ends_at, schedule.starts_at, schedule.ends_at),
                    original,
                )
                self.assertFalse(EventDateChange.objects.filter(event=event).exists())

    def test_intentional_start_edit_records_one_real_date_change(self):
        event, schedule = self.event_with_schedule('deliberate')
        path, inputs = self.get_inputs(event, 'es')
        data = self.post_data(event, schedule, inputs, Event.PUBLICATION_PUBLISHED)
        changed_start = event.starts_at + timedelta(minutes=1)
        data['starts_at_1'] = timezone.localtime(changed_start).strftime('%H:%M:%S.%f')
        self.save(path, data, 'es')
        event.refresh_from_db()
        schedule.refresh_from_db()
        self.assertEqual(event.starts_at, changed_start)
        self.assertEqual(event.ends_at, datetime(2027, 3, 10, 20, 30, 33, 654321, tzinfo=UTC))
        self.assertEqual(schedule.starts_at.microsecond, 111222)
        self.assertEqual(schedule.ends_at.microsecond, 333444)
        self.assertEqual(
            list(
                EventDateChange.objects.filter(event=event).values_list(
                    'previous_start', 'new_start'
                )
            ),
            [(datetime(2027, 3, 10, 19, 0, 33, 123456, tzinfo=UTC), changed_start)],
        )

    def test_staff_without_publish_permission_still_cannot_post_published_event(self):
        event, schedule = self.event_with_schedule('denied')
        path, inputs = self.get_inputs(event, 'es')
        self.save(path, self.post_data(event, schedule, inputs, Event.PUBLICATION_PUBLISHED), 'es')
        editor = User.objects.create_user(
            username='fictitious-precise-editor',
            email='fictitious-precise-editor@example.test',
            password='fictitious-test-password',
            is_staff=True,
        )
        editor.user_permissions.add(Permission.objects.get(codename='change_event'))
        self.client.force_login(editor)
        self.assertEqual(self.client.get(path).status_code, 200)
        response = self.client.post(
            path,
            self.post_data(event, schedule, inputs, Event.PUBLICATION_PUBLISHED),
            HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value,
        )
        self.assertEqual(response.status_code, 403)
        event.refresh_from_db()
        self.assertEqual(event.starts_at.microsecond, 123456)
        self.assertFalse(EventDateChange.objects.filter(event=event).exists())

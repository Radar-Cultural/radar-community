"""Private draft admission contract with isolated, fictitious HTTP fixtures."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import OrganizationMembership, OrganizationProfile
from apps.catalog.models import Category
from apps.events.models import Event


@override_settings(COMMUNITY_CONTRIBUTIONS_ENABLED=True)
class AdmissionEditingTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            'admission-owner', 'admission-owner@example.test'
        )
        self.other = user_model.objects.create_user(
            'admission-other', 'admission-other@example.test'
        )
        self.organization = OrganizationProfile.objects.create(
            official_name='FICTICIA · Organizadora de tarifas',
            contact_email='admission-organization@example.test',
            is_verified=True,
        )
        other_organization = OrganizationProfile.objects.create(
            official_name='FICTICIA · Otra organización',
            contact_email='admission-other-organization@example.test',
            is_verified=True,
        )
        OrganizationMembership.objects.create(
            user=self.owner, organization=self.organization, role='admin'
        )
        OrganizationMembership.objects.create(
            user=self.other, organization=other_organization, role='admin'
        )
        category = Category.objects.create(name='FICTICIA · Música para tarifas')
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.owner)
        self.csrf = self.client.get('/api/v1/auth/csrf/').json()['csrfToken']
        self.options = [
            {
                'name': '  Entrada general  ',
                'price': '12.5000',
                'price_currency': 'eur',
                'url': 'https://example.test/reservar/general',
                'availability': 'SoldOut',
            }
        ] + [
            {
                'name': f'FICTICIA · Tarifa {number}',
                'price': f'{number}.25',
                'price_currency': 'MXN',
            }
            for number in range(1, 20)
        ]
        self.payload = {
            'publisher_id': str(self.organization.pk),
            'title': 'FICTICIA · Función con veinte tarifas',
            'summary': 'Borrador de contrato sin publicación',
            'description': 'Datos ficticios para una prueba HTTP aislada.',
            'starts_at': (timezone.now() + timedelta(days=7)).isoformat(),
            'time_zone': 'Europe/Paris',
            'attendance_mode': Event.ATTENDANCE_ONLINE,
            'online_url': 'https://example.test/ver',
            'source_url': 'https://example.test/fuente',
            'category_ids': [str(category.pk)],
            'admission_type': Event.ADMISSION_PAID,
            'admission_options': self.options,
        }

    def write(self, method, path, data, *, csrf=True):
        headers = {'HTTP_X_CSRFTOKEN': self.csrf} if csrf else {}
        return getattr(self.client, method)(path, data, content_type='application/json', **headers)

    def create_paid(self):
        response = self.write('post', '/api/v1/me/events/', self.payload)
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def test_twenty_distinct_options_survive_title_only_patch_and_read(self):
        created = self.create_paid()
        expected = [
            {
                'name': 'Entrada general',
                'price': '12.5000',
                'price_currency': 'EUR',
                'url': 'https://example.test/reservar/general',
                'availability': 'SoldOut',
            },
            *self.options[1:],
        ]
        self.assertEqual(len(created['admission_options']), 20)
        self.assertEqual(created['admission_options'], expected)
        path = f'/api/v1/me/events/{created["id"]}/'
        updated = self.write('patch', path, {'title': 'FICTICIA · Título revisado'})
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()['id'], created['id'])
        self.assertEqual(updated.json()['admission_options'], expected)
        self.assertEqual(self.client.get(path).json()['admission_options'], expected)
        event = Event.objects.get(pk=created['id'])
        self.assertEqual(event.title, 'FICTICIA · Título revisado')
        self.assertEqual(event.admission_options, expected)
        self.assertEqual(event.publication_status, Event.PUBLICATION_DRAFT)

    def test_twenty_first_option_is_rejected_without_changing_existing_tariffs(self):
        created = self.create_paid()
        path = f'/api/v1/me/events/{created["id"]}/'
        extra = {'name': 'FICTICIA · Extra', 'price': '1', 'price_currency': 'EUR'}
        rejected = self.write(
            'patch', path, {'admission_options': [*created['admission_options'], extra]}
        )
        self.assertEqual(rejected.status_code, 400, rejected.content)
        self.assertIn('admission_options', rejected.json()['errors'])
        self.assertEqual(
            self.client.get(path).json()['admission_options'], created['admission_options']
        )
        self.assertEqual(
            Event.objects.get(pk=created['id']).admission_options, created['admission_options']
        )
        rejected_create = self.write(
            'post',
            '/api/v1/me/events/',
            self.payload | {'admission_options': [*self.options, extra]},
        )
        self.assertEqual(rejected_create.status_code, 400, rejected_create.content)
        self.assertEqual(Event.objects.filter(created_by=self.owner).count(), 1)

    def test_free_admission_requires_explicitly_empty_options(self):
        created = self.create_paid()
        path = f'/api/v1/me/events/{created["id"]}/'
        invalid = self.write('patch', path, {'admission_type': Event.ADMISSION_FREE})
        self.assertEqual(invalid.status_code, 400, invalid.content)
        self.assertIn('admission_options', invalid.json()['errors'])
        self.assertEqual(Event.objects.get(pk=created['id']).admission_type, Event.ADMISSION_PAID)
        cleared = self.write(
            'patch', path, {'admission_type': Event.ADMISSION_FREE, 'admission_options': []}
        )
        self.assertEqual(cleared.status_code, 200, cleared.content)
        self.assertEqual(cleared.json()['admission_options'], [])
        self.assertEqual(self.client.get(path).json()['admission_options'], [])
        event = Event.objects.get(pk=created['id'])
        self.assertEqual(event.admission_type, Event.ADMISSION_FREE)
        self.assertEqual(event.admission_options, [])

    def test_csrf_and_other_organization_cannot_edit_owners_draft(self):
        created = self.create_paid()
        path = f'/api/v1/me/events/{created["id"]}/'
        no_csrf = self.write('patch', path, {'title': 'FICTICIA · Cambio sin CSRF'}, csrf=False)
        self.assertEqual(no_csrf.status_code, 403, no_csrf.content)
        self.client.force_login(self.other)
        self.csrf = self.client.get('/api/v1/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.client.get(path).status_code, 404)
        other_org = self.write('patch', path, {'title': 'FICTICIA · Cambio ajeno'})
        self.assertEqual(other_org.status_code, 404, other_org.content)
        event = Event.objects.get(pk=created['id'])
        self.assertEqual(event.title, created['title'])
        self.assertEqual(event.admission_options, created['admission_options'])

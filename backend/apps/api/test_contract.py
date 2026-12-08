"""Validate actual public responses, including nulls and extended discovery events."""

from datetime import timedelta

import yaml
from django.conf import settings
from django.test import TestCase
from django.utils import timezone
from jsonschema import Draft202012Validator
from rest_framework.test import APIClient

from apps.accounts.models import OrganizationProfile, User
from apps.catalog.models import Audience, Category, Place
from apps.events.models import Event, EventScheduleItem


class PublicContractTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.spec = yaml.safe_load((settings.BASE_DIR / 'openapi.yaml').read_text())
        cls.user = User.objects.create_user('contract-probe', 'contract-probe@example.test')
        cls.org = OrganizationProfile.objects.create(
            official_name='Organización ficticia de contrato', is_verified=True
        )
        cls.place = Place.objects.create(name='Lugar ficticio de contrato', country_code='FR')
        cls.category = Category.objects.create(name='Categoría de contrato')
        cls.audience = Audience.objects.create(name='Público de contrato')
        cls.event = Event.objects.create(
            title='Función ficticia de contrato',
            summary='Prueba',
            description='Prueba',
            starts_at=timezone.now() + timedelta(days=2),
            time_zone='Europe/Paris',
            created_by=cls.user,
            organizer=cls.org,
            publisher=cls.org,
            place=cls.place,
            publication_status=Event.PUBLICATION_PUBLISHED,
            source_url='https://example.test/source',
            admission_type=Event.ADMISSION_PAID,
            admission_options=[
                {
                    'name': 'General',
                    'price': '20',
                    'price_currency': 'EUR',
                    'availability': 'SoldOut',
                }
            ],
        )
        cls.event.categories.add(cls.category)
        cls.event.audiences.add(cls.audience)
        EventScheduleItem.objects.create(
            event=cls.event, title='Programa interno', starts_at=cls.event.starts_at
        )

    def validate_response(self, path, route, method='get'):
        response = APIClient().get(path)
        self.assertEqual(response.status_code, 200, response.content)
        schema = self.spec['paths'][route][method]['responses']['200']['content'][
            'application/json'
        ]['schema']
        validator = Draft202012Validator({'allOf': [schema], 'components': self.spec['components']})
        errors = list(validator.iter_errors(response.json()))
        self.assertEqual(
            errors, [], '\n'.join(f'{list(error.path)}: {error.message}' for error in errors)
        )
        return response.json()

    def test_public_read_responses_match_authoritative_contract(self):
        for path, route in [
            ('/status/', '/status/'),
            ('/events/', '/events/'),
            (f'/events/{self.event.slug}/', '/events/{slug}/'),
            (f'/events/{self.event.slug}/occurrences/', '/events/{slug}/occurrences/'),
            ('/events/discover/', '/events/discover/'),
            ('/events/discover/?context=home', '/events/discover/'),
            ('/events/discover/?context=home&lat=19.04&lon=-98.2', '/events/discover/'),
            ('/categories/', '/categories/'),
            ('/audiences/', '/audiences/'),
            ('/places/', '/places/'),
            (f'/places/{self.place.pk}/', '/places/{id}/'),
            ('/organizations/', '/organizations/'),
            (f'/organizations/{self.org.slug}/', '/organizations/{slug}/'),
            ('/auth/capabilities/', '/auth/capabilities/'),
            ('/auth/csrf/', '/auth/csrf/'),
            ('/widgets/config/', '/widgets/config/'),
        ]:
            with self.subTest(route=route):
                self.validate_response('/api/v1' + path, route)

    def test_unverified_organizer_name_only_variant_remains_valid(self):
        self.org.is_verified = False
        self.org.save()
        body = self.validate_response(f'/api/v1/events/{self.event.slug}/', '/events/{slug}/')
        self.assertEqual(body['organizer'], {'name': self.org.official_name})
        self.assertIsNone(body['publisher'])

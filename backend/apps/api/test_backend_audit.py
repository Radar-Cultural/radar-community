"""Cross-surface publication and reconciliation boundaries from the issue audit."""

from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.forms import modelform_factory
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import ExternalIdentity, Place
from apps.catalog.services.wikidata import review
from apps.events.models import Event
from apps.events.services.public_fields import public_admission_options
from apps.events.validators import validate_admission_price


class BackendPublicationAuditTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = User.objects.create_superuser('audit-editor', 'audit@example.test')
        cls.place = Place.objects.create(
            name='Salle de vérification fictive',
            locality='Paris',
            country_code='FR',
            latitude='48.850000',
            longitude='2.350000',
        )
        shared = {
            'summary': 'Fixture de vérification',
            'description': 'Fixture réservée aux tests automatisés.',
            'created_by': cls.editor,
            'starts_at': timezone.now() + timedelta(days=3),
            'time_zone': 'Europe/Paris',
            'place': cls.place,
            'external_organizer_name': 'Organisateur fictif de test',
            'source_url': 'https://example.test/source',
            'publication_status': Event.PUBLICATION_PUBLISHED,
        }
        cls.root = Event.objects.create(
            title='Festival racine de test', event_kind=Event.KIND_FESTIVAL, **shared
        )
        cls.series = Event.objects.create(
            title='Série de test', parent=cls.root, event_kind=Event.KIND_SERIES, **shared
        )
        cls.edition = Event.objects.create(
            title='Édition de test', parent=cls.series, event_kind=Event.KIND_SERIES, **shared
        )
        cls.function = Event.objects.create(
            title='Fonction feuille de test', parent=cls.edition, **shared
        )

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_top_level_withdrawal_hides_fourth_level_on_every_public_surface(self):
        paths = [
            f'/api/v1/events/{self.function.slug}/',
            f'/api/v1/events/{self.function.slug}/schema/',
            f'/api/v1/events/{self.function.slug}/schema.rdf',
            f'/api/v1/events/{self.function.slug}/calendar.ics',
            f'/eventos/{self.function.slug}/',
        ]
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 200, path)
        self.assertEqual(self.client.get('/api/v1/events/discover/').json()['count'], 1)
        self.assertEqual(
            self.client.get('/api/v1/events/nearby/?lat=48.85&lon=2.35').json()['count'], 1
        )
        selected_widget = f'/api/v1/widgets/preview/?event_ids={self.function.pk}'
        self.assertContains(self.client.get(selected_widget), self.function.title)
        self.root.visibility_status = Event.VISIBILITY_REMOVED
        self.root.save(update_fields=('visibility_status', 'updated_at'))
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 404, path)
        for path in [
            '/api/v1/events/',
            '/api/v1/events/discover/',
            '/api/v1/events/nearby/?lat=48.85&lon=2.35',
        ]:
            self.assertEqual(self.client.get(path).json()['count'], 0, path)
        self.assertEqual(
            self.client.get(f'/api/v1/events/{self.edition.slug}/occurrences/').status_code,
            404,
        )
        self.assertNotContains(self.client.get(selected_widget), self.function.title)
        self.assertNotContains(self.client.get('/sitemap.xml'), self.function.slug)

    @patch('apps.catalog.services.wikidata.item', return_value={'id': 'Q123'})
    def test_verified_identity_retirement_propagates_to_all_semantic_outputs(self, _provider):
        identity = ExternalIdentity.objects.create(
            event=self.function,
            qid='Q123',
            source_url='https://example.test/identity-proof',
            review_notes='Private editorial note never intended for the public catalogue.',
        )
        semantic_paths = [
            f'/api/v1/events/{self.function.slug}/schema/',
            f'/api/v1/events/{self.function.slug}/schema.rdf',
        ]
        qid_url = 'https://www.wikidata.org/wiki/Q123'
        for path in semantic_paths:
            self.assertNotContains(self.client.get(path), qid_url)
        review(
            identity,
            actor=self.editor,
            state='verified',
            notes='Same entity checked in the source.',
        )
        for path in semantic_paths:
            response = self.client.get(path)
            self.assertContains(response, qid_url)
            self.assertNotContains(response, 'Same entity checked in the source.')
            self.assertNotContains(response, 'audit@example.test')
        review(
            identity,
            actor=self.editor,
            state='withdrawn',
            notes='Correspondence withdrawn after review.',
        )
        for path in semantic_paths:
            self.assertNotContains(self.client.get(path), qid_url)

    def test_high_latitude_radius_keeps_geodesically_nearby_functions(self):
        arctic = Place.objects.create(
            name='Arctic fixture for geographic calculation',
            country_code='NO',
            latitude='80.000000',
            longitude='26.000000',
        )
        function = Event.objects.create(
            title='Arctic fixture, not real programming',
            summary='Automated test only',
            description='Automated test only',
            created_by=self.editor,
            starts_at=timezone.now() + timedelta(days=3),
            time_zone='Arctic/Longyearbyen',
            place=arctic,
            external_organizer_name='Test fixture',
            source_url='https://example.test/arctic',
            publication_status=Event.PUBLICATION_PUBLISHED,
        )
        for lat, lon, point_lat, point_lon in (
            (80, 0, 80, 26),
            (80, 179, 80, -155),
            (80, -179, 80, 155),
            (89, 0, 89, 179),
            (-89, 0, -89, 179),
            (90, 0, 89, 179),
            (-90, 0, -89, 179),
        ):
            with self.subTest(center=(lat, lon), point=(point_lat, point_lon)):
                arctic.latitude, arctic.longitude = point_lat, point_lon
                arctic.save(update_fields=('latitude', 'longitude', 'updated_at'))
                response = self.client.get(
                    '/api/v1/events/nearby/', {'lat': lat, 'lon': lon, 'radius_km': 500}
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['count'], 1)
                self.assertEqual(response.json()['results'][0]['id'], str(function.pk))
                self.assertLess(response.json()['results'][0]['distance_km'], 500)

    def test_extreme_finite_prices_are_rejected_before_fixed_point_expansion(self):
        for price in ('1E+1000', '1E-1000', '0E+1000', '0E-1000'):
            with self.subTest(price=price):
                with self.assertRaises(ValidationError):
                    validate_admission_price(price)
                self.function.admission_type = Event.ADMISSION_PAID
                self.function.admission_options = [
                    {'name': 'Test tariff', 'price': price, 'price_currency': 'EUR'}
                ]
                with self.assertRaises(ValidationError):
                    self.function.full_clean()
                self.assertEqual(public_admission_options(self.function.admission_options), [])
        for price in ('0', '12.50', '0.123456', '1E+3', '1000000000000'):
            with self.subTest(valid_price=price):
                self.assertGreaterEqual(validate_admission_price(price), 0)

    def test_price_precision_magnitude_and_option_shapes_are_bounded(self):
        for price in ('0.0000001', '1000000000000.000001', '1' * 65, True, 'NaN'):
            with self.subTest(price=price), self.assertRaises(ValidationError):
                validate_admission_price(price)
        valid = {'name': 'General', 'price': '12.50', 'price_currency': 'EUR'}
        for options in ([valid] * 21, [{**valid, 'name': 'x' * 161}], [{**valid, 'name': 123}]):
            with self.subTest(options_count=len(options)):
                self.function.admission_type = Event.ADMISSION_PAID
                self.function.admission_options = options
                with self.assertRaises(ValidationError):
                    self.function.full_clean()
                self.assertEqual(public_admission_options(options), [])
        self.assertEqual(public_admission_options([valid]), [valid])

    @override_settings(COMMUNITY_CONTRIBUTIONS_ENABLED=True)
    def test_private_drafts_reject_excessive_options_and_invalid_geography(self):
        self.editor.is_organizer = True
        self.editor.save(update_fields=('is_organizer',))
        self.client.force_authenticate(self.editor)
        payload = {
            'title': 'Draft fixture',
            'summary': 'Test only',
            'description': 'Test only',
            'starts_at': (timezone.now() + timedelta(days=3)).isoformat(),
            'time_zone': 'UTC',
            'source_url': 'https://example.test/draft',
            'attendance_mode': Event.ATTENDANCE_ONLINE,
            'online_url': 'https://example.test/online',
            'admission_type': Event.ADMISSION_PAID,
            'admission_options': [{'name': 'General', 'price': '1', 'price_currency': 'EUR'}] * 21,
        }
        response = self.client.post('/api/v1/me/events/', payload, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('admission_options', response.json()['errors'])
        payload.update(
            admission_type=Event.ADMISSION_FREE,
            admission_options=[],
            attendance_mode=Event.ATTENDANCE_OFFLINE,
            online_url='',
            place={'name': 'Invalid fixture', 'country_code': 'FR', 'latitude': 91, 'longitude': 2},
        )
        response = self.client.post('/api/v1/me/events/', payload, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('place', response.json()['errors'])

    def test_place_model_and_admin_form_reject_out_of_range_coordinates(self):
        form_class = modelform_factory(
            Place, fields=('name', 'country_code', 'latitude', 'longitude')
        )
        for latitude, longitude, invalid_field in (
            ('91', '2', 'latitude'),
            ('-91', '2', 'latitude'),
            ('48', '181', 'longitude'),
            ('48', '-181', 'longitude'),
        ):
            with self.subTest(latitude=latitude, longitude=longitude):
                data = {
                    'name': 'Geographic fixture',
                    'country_code': 'FR',
                    'latitude': latitude,
                    'longitude': longitude,
                }
                place = Place(**data)
                with self.assertRaises(ValidationError) as raised:
                    place.full_clean(exclude=('slug', 'identity_key', 'normalized_name'))
                self.assertIn(invalid_field, raised.exception.message_dict)
                form = form_class(data=data)
                self.assertFalse(form.is_valid())
                self.assertIn(invalid_field, form.errors)

    def test_legacy_unsafe_tariffs_never_reach_public_representations(self):
        valid = {'name': 'Safe general tariff', 'price': '12.50', 'price_currency': 'EUR'}
        unsafe = {'name': 'Unsafe legacy tariff', 'price': '1E+1000', 'price_currency': 'EUR'}
        Event.objects.filter(pk=self.function.pk).update(
            admission_type=Event.ADMISSION_PAID, admission_options=[valid, unsafe]
        )
        response = self.client.get(f'/api/v1/events/{self.function.slug}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['admission_options'], [valid])
        for path in (
            f'/api/v1/events/{self.function.slug}/schema/',
            f'/api/v1/events/{self.function.slug}/schema.rdf',
            f'/eventos/{self.function.slug}/',
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, 'Unsafe legacy tariff')
                self.assertNotContains(response, '1E+1000')
        Event.objects.filter(pk=self.function.pk).update(admission_options=[valid] * 21)
        response = self.client.get(f'/api/v1/events/{self.function.slug}/')
        self.assertEqual(response.json()['admission_options'], [])

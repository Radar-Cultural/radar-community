from datetime import datetime
from decimal import Decimal
from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.catalog.models import Place
from apps.events.models import Event


class MapMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.coordinates = []
        self.map_links = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'div' and 'data-event-location-map' in attributes:
            self.coordinates.append((attributes['data-lat'], attributes['data-lon']))
        if tag == 'a' and attributes.get('href', '').startswith('/mapa/?'):
            self.map_links.append(attributes['href'])


@override_settings(
    DEBUG=True,
    ALLOWED_HOSTS=['testserver'],
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class DetailMapCoordinateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        author = User.objects.create_user(
            username='local-map-fixture', email='local-map-fixture@example.test'
        )
        place = Place.objects.create(
            name='Complejo Cultural Universitario',
            locality='Puebla de Zaragoza',
            region='Puebla',
            country_code='MX',
            latitude=Decimal('19.019740'),
            longitude=Decimal('-98.239483'),
        )
        event = Event(
            title='Temporada de Música de Cámara 2026',
            summary=(
                'Temporada de Música de Cámara 2026. Entrada gratuita en Complejo '
                'Cultural Universitario, Puebla, México. Inicio registrado: '
                '2026-09-24T18:00:00-06:00.'
            ),
            description='Consulta la fuente pública para confirmar detalles y cambios.',
            starts_at=datetime.fromisoformat('2026-09-24T18:00:00-06:00'),
            time_zone='America/Mexico_City',
            place=place,
            external_organizer_name='BUAP / Complejo Cultural Universitario',
            source_url='https://luna.alf4.org/e/temporada-de-musica-de-camara-2026/',
            created_by=author,
            publication_status=Event.PUBLICATION_PUBLISHED,
        )
        event.full_clean()
        event.save()
        cls.slug = event.slug

    def test_interactive_map_coordinates_and_link_are_machine_readable_in_each_locale(self):
        for locale in ('es-MX', 'en', 'fr', 'pt'):
            with self.subTest(locale=locale):
                response = self.client.get(
                    f'/eventos/{self.slug}/', secure=True, HTTP_ACCEPT_LANGUAGE=locale
                )
                self.assertEqual(response.status_code, 200)
                markup = MapMarkup()
                markup.feed(response.content.decode())
                self.assertEqual(markup.coordinates, [('19.019740', '-98.239483')])
                self.assertEqual(len(markup.map_links), 1)
                self.assertEqual(
                    parse_qs(urlsplit(markup.map_links[0]).query),
                    {'lat': ['19.019740'], 'lon': ['-98.239483']},
                )

    def test_fallback_map_link_uses_point_decimals_in_each_locale(self):
        with patch('apps.events.views.event_map_assets', return_value=None):
            for locale in ('es-MX', 'en', 'fr', 'pt'):
                with self.subTest(locale=locale):
                    response = self.client.get(
                        f'/eventos/{self.slug}/', secure=True, HTTP_ACCEPT_LANGUAGE=locale
                    )
                    self.assertEqual(response.status_code, 200)
                    markup = MapMarkup()
                    markup.feed(response.content.decode())
                    self.assertEqual(markup.coordinates, [])
                    self.assertEqual(len(markup.map_links), 2)
                    for href in markup.map_links:
                        self.assertEqual(
                            parse_qs(urlsplit(href).query),
                            {'lat': ['19.019740'], 'lon': ['-98.239483']},
                        )

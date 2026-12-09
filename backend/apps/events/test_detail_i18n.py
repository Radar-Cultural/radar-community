from datetime import datetime
from decimal import Decimal

from django.template.defaultfilters import escapejs
from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.catalog.models import Category, Place
from apps.events.models import Event


@override_settings(
    DEBUG=True,
    ALLOWED_HOSTS=['testserver'],
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class DetailI18nTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        author = User.objects.create_user(username='detail-i18n', email='detail-i18n@example.test')
        place = Place.objects.create(
            name='Complejo Cultural Universitario',
            locality='Puebla de Zaragoza',
            country_code='MX',
            latitude=Decimal('19.019740'),
            longitude=Decimal('-98.239483'),
        )
        event = Event(
            title='Temporada de Música de Cámara 2026',
            summary='Temporada de Música de Cámara 2026.',
            description='Consulta la fuente del evento.',
            starts_at=datetime.fromisoformat('2026-09-24T18:00:00-06:00'),
            time_zone='America/Mexico_City',
            place=place,
            external_organizer_name='BUAP / Complejo Cultural Universitario',
            contribution_role=Event.CONTRIBUTION_PUBLIC_SOURCE,
            source_url='https://luna.alf4.org/e/temporada-de-musica-de-camara-2026/',
            created_by=author,
            publication_status=Event.PUBLICATION_PUBLISHED,
        )
        event.full_clean()
        event.save()
        event.categories.add(Category.objects.create(name='Música'))
        cls.slug = event.slug

    def test_ssr_controls_and_script_copy_follow_accept_language_without_cookie(self):
        expected = {
            'es-MX': (
                'Radar Cultural, inicio',
                'En esta ficha',
                'Categorías',
                'Cambiar tema',
                'Cambiar a modo oscuro',
                'Aporta información pública',
                'Presencial',
            ),
            'en': (
                'Radar Cultural, home',
                'On this page',
                'Categories',
                'Change theme',
                'Switch to dark mode',
                'Contributes public information',
                'In person',
            ),
            'fr': (
                'Radar Cultural, accueil',
                'Dans cette fiche',
                'Catégories',
                'Changer de thème',
                'Passer au mode sombre',
                'Fournit des informations publiques',
                'En présentiel',
            ),
            'pt': (
                'Radar Cultural, início',
                'Nesta página',
                'Categorias',
                'Alterar tema',
                'Mudar para modo escuro',
                'Fornece informações públicas',
                'Presencial',
            ),
        }
        for locale, (
            brand,
            jump,
            categories,
            theme,
            dark_mode,
            contribution,
            attendance,
        ) in expected.items():
            with self.subTest(locale=locale):
                response = self.client.get(
                    f'/eventos/{self.slug}/', secure=True, HTTP_ACCEPT_LANGUAGE=locale
                )
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                self.assertIn(f'aria-label="{brand}"', html)
                self.assertIn(f'aria-label="{jump}"', html)
                self.assertIn(f'aria-label="{categories}"', html)
                self.assertIn(f'aria-label="{theme}"', html)
                self.assertIn(f"themeDark: '{escapejs(dark_mode)}'", html)
                self.assertIn(contribution, html)
                self.assertIn(attendance, html)
                self.assertIn('<h1>Temporada de Música de Cámara 2026</h1>', html)
                self.assertIn('data-lat="19.019740" data-lon="-98.239483"', html)
                self.assertIn('/mapa/?lat=19.019740&amp;lon=-98.239483', html)

    def test_translated_javascript_strings_are_escaped_for_inline_script(self):
        response = self.client.get(f'/eventos/{self.slug}/', secure=True, HTTP_ACCEPT_LANGUAGE='en')
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn(r"mapError: 'We couldn\u0027t load the map.", html)
        self.assertNotIn("mapError: 'We couldn't load the map.", html)
        self.assertIn("visitorTime: 'Your local time'", html)
        self.assertIn("mapLoading: 'Loading interactive map", html)

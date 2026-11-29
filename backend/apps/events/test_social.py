from datetime import timedelta
from io import BytesIO

from django.test import TestCase
from django.utils import timezone
from PIL import Image

from apps.accounts.models import User
from apps.events.models import Event
from apps.events.services.social import social_png


class SocialImageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = User.objects.create_user('social-review', 'social@example.test')
        cls.event = Event.objects.create(
            title='DEMO · Imagen social',
            summary='Prueba',
            description='Prueba',
            created_by=user,
            starts_at=timezone.now() + timedelta(days=2),
            time_zone='Europe/Paris',
            attendance_mode=Event.ATTENDANCE_ONLINE,
            online_url='https://example.test/event',
            source_url='https://example.test',
            external_organizer_name='Prueba',
            publication_status=Event.PUBLICATION_PUBLISHED,
        )

    def assert_png(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertEqual(Image.open(BytesIO(response.content)).size, (1200, 630))

    def test_allowlisted_section_images_and_dark_variant(self):
        light = self.client.get('/og/agenda.png')
        dark = self.client.get('/og/agenda.png?theme=dark')
        self.assert_png(light)
        self.assert_png(dark)
        self.assertNotEqual(light.content, dark.content)
        self.assertEqual(self.client.get('/og/nonexistent.png').status_code, 404)
        self.assertEqual(self.client.post('/og/agenda.png').status_code, 405)

    def test_event_images_recheck_public_visibility_without_cache(self):
        url = f'/og/events/{self.event.slug}.png'
        response = self.client.get(url)
        self.assert_png(response)
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.event.publication_status = Event.PUBLICATION_DRAFT
        self.event.save()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_image_metadata_is_present_in_initial_event_html(self):
        response = self.client.get(f'/eventos/{self.event.slug}/')
        self.assertContains(response, f'/og/events/{self.event.slug}.png')
        self.assertContains(response, 'summary_large_image')

    def test_long_unbroken_unicode_title_renders_bounded_image(self):
        data = social_png('Agenda', 'Encuentro cultural ' + 'á' * 260)
        self.assertEqual(Image.open(BytesIO(data)).size, (1200, 630))

    def test_legacy_event_without_timezone_uses_utc(self):
        Event.objects.filter(pk=self.event.pk).update(time_zone='')
        self.assert_png(self.client.get(f'/og/events/{self.event.slug}.png'))

    def test_event_metadata_uses_compatible_png_and_preserves_source_image(self):
        self.event.image_url = 'https://images.example.test/original.webp'
        self.event.image_license = Event.IMAGE_CC0
        self.event.image_credit = 'DEMO autor de prueba'
        self.event.image_source_url = 'https://images.example.test/source'
        self.event.include_image_in_open_data = True
        self.event.save()
        response = self.client.get(f'/eventos/{self.event.slug}/')
        self.assertContains(
            response,
            f'<meta property="og:image" content="http://testserver/og/events/{self.event.slug}.png">',
            html=True,
        )
        self.assertContains(response, '<meta property="og:image:width" content="1200">')
        self.assertContains(response, 'https://images.example.test/original.webp')
        self.event.include_image_in_open_data = False
        self.event.save()
        response = self.client.get(f'/eventos/{self.event.slug}/')
        self.assertContains(response, f'/og/events/{self.event.slug}.png')

    def test_home_and_schematic_map_artworks_have_social_dimensions(self):
        home = self.client.get('/og/inicio.png')
        map_image = self.client.get('/og/mapa.png')
        self.assert_png(home)
        self.assert_png(map_image)
        self.assertNotEqual(home.content, map_image.content)

    def test_prepared_original_photo_becomes_social_png_without_network(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from django.test import override_settings

        key = 'a' * 64
        with TemporaryDirectory() as folder, override_settings(REVIEWED_IMAGE_CACHE_ROOT=folder):
            Image.new('RGB', (640, 480), '#19b39a').save(Path(folder) / (key + '.webp'), 'WEBP')
            self.event.image_url = 'https://radarcultural.mx/backend/media/events/' + key + '.webp'
            self.event.image_license = Event.IMAGE_CC0
            self.event.image_credit = 'Isolated fixture'
            self.event.image_source_url = 'https://example.test/source'
            self.event.include_image_in_open_data = True
            self.event.save()
            response = self.client.get(f'/og/events/{self.event.slug}.png')
            self.assert_png(response)
            image = Image.open(BytesIO(response.content))
            self.assertLess(
                sum(
                    abs(a - b)
                    for a, b in zip(image.getpixel((600, 315)), (25, 179, 154), strict=True)
                ),
                12,
            )
            self.event.visibility_status = Event.VISIBILITY_REMOVED
            self.event.save()
            self.assertEqual(self.client.get(f'/og/events/{self.event.slug}.png').status_code, 404)

import io
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from PIL import Image

from apps.accounts.models import User
from apps.events.models import Event
from apps.events.services.image_cache import key_for

from .services.image_cache import MAX_BYTES, download, prepare, prepared_url, webp


class ImagePreparationTests(SimpleTestCase):
    def image(self, mode='RGB'):
        output = io.BytesIO()
        Image.new(mode, (2800, 1200), 'red').save(output, 'PNG')
        return output.getvalue()

    def test_webp_preserves_aspect_ratio_transparency_and_strips_metadata(self):
        for mode in ('RGB', 'RGBA'):
            with self.subTest(mode=mode):
                result = webp(self.image(mode))
                with Image.open(io.BytesIO(result)) as image:
                    self.assertEqual(image.format, 'WEBP')
                    self.assertEqual(image.size, (2560, 1097))
                    self.assertFalse(image.getexif())

    def test_invalid_svg_animated_or_oversized_bytes_are_rejected(self):
        for value in (b'<svg/>', b'x' * (MAX_BYTES + 1)):
            with self.assertRaises(ValidationError):
                webp(value)
        image = Image.new('RGB', (2, 2))
        out = io.BytesIO()
        image.save(out, 'GIF')
        with self.assertRaises(ValidationError):
            webp(out.getvalue())

    @override_settings(REVIEWED_IMAGE_SOURCE_HOSTS=['luna.alf4.org'])
    def test_private_dns_or_unknown_host_never_connects(self):
        with patch('apps.events.services.image_cache.PinnedHTTPS') as connection:
            with self.assertRaises(ValidationError):
                download('https://other.example/image.jpg')
            with patch('socket.getaddrinfo', return_value=[(2, 1, 6, '', ('127.0.0.1', 443))]):
                with self.assertRaises(ValidationError):
                    download('https://luna.alf4.org/image.jpg')
            connection.assert_not_called()

    def test_dry_run_and_replay_are_idempotent_without_network_in_model_projection(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            override_settings(
                REVIEWED_IMAGE_CACHE_ROOT=directory, FRONTEND_ORIGIN='https://test.radarcultural.mx'
            ),
            patch('apps.events.services.image_cache.download', return_value=self.image()) as fetch,
        ):
            url = 'https://luna.alf4.org/media/events/images/1.jpg'
            self.assertEqual(prepare(url)['status'], 'dry-run')
            self.assertEqual(prepared_url(url), url)
            self.assertEqual(prepare(url, apply=True)['status'], 'prepared')
            self.assertTrue(prepared_url(url).endswith('.webp'))
            self.assertEqual(prepare(url, apply=True)['status'], 'cached')
            self.assertEqual(fetch.call_count, 2)


class ImageVisibilityTests(TestCase):
    def test_pending_unreferenced_and_hidden_images_never_become_public(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            override_settings(
                REVIEWED_IMAGE_CACHE_ROOT=directory, FRONTEND_ORIGIN='https://test.radarcultural.mx'
            ),
            patch('apps.events.services.image_cache.download', return_value=b''),
        ):
            from pathlib import Path

            url = 'https://luna.alf4.org/image.jpg'
            key = key_for(url)
            Path(directory, key + '.webp').write_bytes(b'private-cache-placeholder')
            path = '/media/events/' + key + '.webp'
            self.assertEqual(self.client.get(path).status_code, 404)
            actor = User.objects.create_user('image-test', 'image@example.test')
            event = Event.objects.create(
                title='DEMO imagen sólo prueba aislada',
                summary='DEMO',
                starts_at=timezone.now() + timedelta(days=1),
                time_zone='UTC',
                created_by=actor,
                image_url='https://test.radarcultural.mx' + path,
                image_credit='DEMO autor',
                image_license='CC0-1.0',
                image_source_url='https://luna.alf4.org/image.jpg',
                include_image_in_open_data=True,
            )
            self.assertEqual(self.client.get(path).status_code, 404)
            event.publication_status = Event.PUBLICATION_PUBLISHED
            event.save()
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response['Content-Type'], 'image/webp')
            # Close only the stream; response.close sends request_finished and
            # would close PostgreSQL inside this TestCase transaction.
            response.file_to_stream.close()
            event.visibility_status = Event.VISIBILITY_HIDDEN
            event.save()
            self.assertEqual(self.client.get(path).status_code, 404)

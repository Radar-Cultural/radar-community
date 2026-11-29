"""Bounded, explicit-source image preparation outside catalog transactions."""

import hashlib
import http.client
import io
import ipaddress
import os
import socket
import ssl
import tempfile
import warnings
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.urls import reverse
from PIL import Image, ImageOps

MAX_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 24_000_000


def key_for(url):
    return hashlib.sha256(url.encode()).hexdigest()


def cache_path(url):
    return Path(settings.REVIEWED_IMAGE_CACHE_ROOT) / (key_for(url) + '.webp')


def prepared_url(url):
    if cache_path(url).is_file():
        return settings.FRONTEND_ORIGIN.rstrip('/') + reverse(
            'reviewed-event-image', kwargs={'key': key_for(url)}
        )
    return url


def webp(raw):
    if len(raw) > MAX_BYTES:
        raise ValidationError('Imagen superior a 12 MiB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as original:
                if original.format not in {'JPEG', 'PNG', 'WEBP', 'AVIF'}:
                    raise ValidationError('Formato de imagen no admitido.')
                if (
                    original.width * original.height > MAX_PIXELS
                    or getattr(original, 'n_frames', 1) != 1
                ):
                    raise ValidationError('Imagen excesiva o animada.')
                image = ImageOps.exif_transpose(original)
                image.thumbnail((2560, 2560), Image.Resampling.LANCZOS)
                image = image.convert('RGBA' if 'A' in image.getbands() else 'RGB')
                result = io.BytesIO()
                image.save(result, 'WEBP', quality=92, method=6)
                if result.tell() > MAX_BYTES:
                    raise ValidationError('El resultado WebP supera el límite.')
                return result.getvalue()
    except (
        OSError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as error:
        raise ValidationError('No se pudo decodificar una imagen segura.') from error


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, address):
        super().__init__(host, timeout=12, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        connection = socket.create_connection((self.address, 443), self.timeout)
        self.sock = self._context.wrap_socket(connection, server_hostname=self.host)


def download(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme != 'https'
        or parsed.hostname not in settings.REVIEWED_IMAGE_SOURCE_HOSTS
        or parsed.port not in (None, 443)
        or parsed.username
        or parsed.password
        or parsed.fragment
        or len(url) > 200
        or any(ord(c) < 33 for c in url)
    ):
        raise ValidationError('Origen de imagen no autorizado.')
    addresses = {
        entry[4][0] for entry in socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    }
    if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise ValidationError('La imagen no resuelve exclusivamente a direcciones públicas.')
    connection = PinnedHTTPS(parsed.hostname, sorted(addresses)[0])
    try:
        connection.request(
            'GET',
            parsed.path + ('?' + parsed.query if parsed.query else ''),
            headers={'User-Agent': 'RadarCultural/0.2 image preparation', 'Accept': 'image/*'},
        )
        response = connection.getresponse()
        if response.status != 200 or not response.getheader('Content-Type', '').startswith(
            'image/'
        ):
            raise ValidationError('Imagen no disponible; no se siguen redirecciones.')
        return response.read(MAX_BYTES + 1)
    finally:
        connection.close()


def prepare(url, *, apply=False):
    destination = cache_path(url)
    if destination.is_file():
        return {'status': 'cached', 'key': key_for(url)}
    raw = download(url)
    result = webp(raw)
    if apply:
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o750)
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as output:
            temporary = Path(output.name)
            output.write(result)
        try:
            temporary.chmod(0o640)
            try:
                os.link(temporary, destination)
            except FileExistsError:
                pass
        finally:
            temporary.unlink()
    return {
        'status': 'prepared' if apply else 'dry-run',
        'key': key_for(url),
        'original_bytes': len(raw),
        'webp_bytes': len(result),
        'quality': 92,
        'max_dimension': 2560,
    }

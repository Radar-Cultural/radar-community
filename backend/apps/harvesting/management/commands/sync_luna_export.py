"""Pull only Luna's fixed public export; never publish or infer withdrawals."""

import hashlib
import json
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.test.utils import override_settings

from apps.events.services.image_cache import prepare
from apps.harvesting.documents import MAX_BYTES, bounded_json, document_items
from apps.harvesting.models import Source
from apps.harvesting.normalization import normalize
from apps.harvesting.services import authorize, collect

ORIGIN = 'https://luna.alf4.org'
PATHS = {'/oleexport/v1/events.json', '/oleexport/v1/withdrawals.json'}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def checked_url(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme != 'https'
        or parsed.netloc != 'luna.alf4.org'
        or parsed.path not in PATHS
        or parsed.fragment
        or set(parse_qs(parsed.query, keep_blank_values=True)) - {'page_size', 'cursor'}
        or len(url) > 4096
    ):
        raise ValidationError('La paginación debe permanecer en el exportador público de Luna.')
    return url


def fetch_pages():
    opener = build_opener(NoRedirect())
    pages, seen, identifiers = [], set(), set()
    total_bytes, revision = 0, None
    for path in sorted(PATHS):
        url = ORIGIN + path + '?page_size=100'
        while url:
            checked_url(url)
            if url in seen or len(seen) >= 10:
                raise ValidationError('Recorrido repetido o superior a diez páginas; no se aplica.')
            seen.add(url)
            request = Request(
                url,
                headers={
                    'User-Agent': 'RadarCultural/0.2 (reviewed public Luna export)',
                    'Accept': 'application/json',
                },
            )
            with opener.open(request, timeout=12) as response:
                if response.status != 200:
                    raise ValidationError('Luna no entregó un catálogo completo.')
                raw = response.read(MAX_BYTES + 1)
            total_bytes += len(raw)
            if len(raw) > MAX_BYTES or total_bytes > 8 * 1024 * 1024:
                raise ValidationError('La respuesta de Luna excede el límite de lectura.')
            content = raw.decode('utf-8-sig')
            data = bounded_json(content)
            if (
                not isinstance(data, dict)
                or data.get('version') != 1
                or not isinstance(data.get('source'), dict)
                or data['source'].get('url', '').rstrip('/') != ORIGIN
                or type(data.get('snapshot_revision')) is not int
                or not isinstance(data.get('items'), list)
                or len(data['items']) > 100
            ):
                raise ValidationError('Manifiesto de exportación inválido.')
            if revision is None:
                revision = data['snapshot_revision']
            if revision != data['snapshot_revision']:
                raise ValidationError('El catálogo cambió durante la lectura; vuelve a intentarlo.')
            for item in data['items']:
                if not isinstance(item, dict) or not isinstance(item.get('source_id'), str):
                    raise ValidationError('Recibo de origen inválido.')
                identifier = item['source_id']
                if identifier in identifiers:
                    raise ValidationError('Un UUID de origen aparece más de una vez.')
                identifiers.add(identifier)
            if data['items']:
                pages.append((content, hashlib.sha256(raw).hexdigest()))
            url = data.get('next')
            if url is not None and not isinstance(url, str):
                raise ValidationError('Cursor inválido.')
    return pages, len(identifiers), revision


class Command(BaseCommand):
    help = 'Recopila exportaciones aprobadas de Luna para revisión; nunca autopublica.'

    def add_arguments(self, parser):
        parser.add_argument('--actor', required=True)
        parser.add_argument('--source', default='luna-reviewed-puebla')
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        try:
            if (
                settings.FRONTEND_ORIGIN.rstrip('/') != 'https://test.radarcultural.mx'
                or settings.DATABASES['default']['NAME'] != 'radar_community_test'
                or settings.DATABASES['default']['ENGINE'] != 'django.db.backends.postgresql'
                or settings.DATABASES['default']['HOST'] not in ('127.0.0.1', 'localhost')
                or str(settings.DATABASES['default']['PORT']) != '55433'
            ):
                raise PermissionDenied('Esta primera conexión sólo está autorizada en test.')
            actor = authorize(
                get_user_model().objects.get(username=options['actor']), 'harvesting.collect_source'
            )
            source = Source.objects.get(slug=options['source'], is_active=True)
            if source.base_url.rstrip('/') != ORIGIN or 'luna-v1' not in source.allowed_formats:
                raise PermissionDenied('La misma fuente de Luna debe autorizar el formato v1.')
            pages, count, revision = fetch_pages()  # All network before database writes/locks.
            for content, _ in pages:
                for item in document_items(content, 'luna-v1', source):
                    normalized = normalize(item, source, luna=True)
                    event = normalized['payload'].get('event') or {}
                    if not normalized['errors'] and event.get('include_image_in_open_data'):
                        prepare(event['image_url'], apply=options['apply'])
            with override_settings(HARVESTING_ENABLED=True), transaction.atomic():
                reports = [
                    collect(
                        actor=actor,
                        source_slug=source.slug,
                        format='luna-v1',
                        content=content,
                        file_sha256=checksum,
                        apply=options['apply'],
                    )
                    for content, checksum in pages
                ]
            self.stdout.write(
                json.dumps(
                    {
                        'applied': options['apply'],
                        'source': source.slug,
                        'snapshot_revision': revision,
                        'receipts': count,
                        'created_revisions': sum(r['created'] for r in reports),
                        'unchanged': sum(r['unchanged'] for r in reports),
                        'quarantined': sum(r['quarantined'] for r in reports),
                        'publication': 'editorial_review_required',
                        'empty_catalog_does_not_withdraw': True,
                    }
                )
            )
        except (
            PermissionDenied,
            ValidationError,
            HTTPError,
            URLError,
            TimeoutError,
            ValueError,
            UnicodeDecodeError,
            OSError,
            Source.DoesNotExist,
            get_user_model().DoesNotExist,
        ) as error:
            raise CommandError('Luna no se sincronizó: ' + type(error).__name__) from None

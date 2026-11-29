#!/usr/bin/env python3
"""Editorial image-only correction for six reviewed Luna records in Radar TEST."""

import argparse
import hashlib
import ipaddress
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

DATABASE = 'radar_community_test'
ORIGIN = 'https://test.radarcultural.mx'
SOURCE_ORIGIN = 'https://luna.alf4.org'
CC0_URL = 'https://creativecommons.org/publicdomain/zero/1.0/'
IMAGE_FIELDS = (
    'image_url',
    'image_license',
    'image_credit',
    'image_source_url',
    'include_image_in_open_data',
)
SEMINAR_SLUG = 'xvii-seminario-de-tecnologia-de-alimentos-y-bebidas-enlatados'
EXPECTED = {
    'temporada-de-musica-de-camara-2026': '8e543899-ed8c-466b-b9e1-7cfebcea8310',
    'historias-del-tiempo-presente-a-veinte-anos': '600ff103-9a49-4aa3-ac08-4d17989baed9',
    'ecos-de-una-america-fantastica': 'bb4d5112-6482-42b9-981a-5142de58b930',
    SEMINAR_SLUG: '1d33593c-003a-4f65-bd25-755639cf836f',
    'bailare-k-pop': '9b2f9826-4723-412b-bbd0-dee7f3c7f1e1',
    'curso-cromatografia-de-gases': '80bdc7d8-daf2-45f5-843a-6a48b7012010',
}
EXPECTED_PAIRS = {
    SOURCE_ORIGIN + '/e/' + slug + '/': 'urn:uuid:' + value for slug, value in EXPECTED.items()
}


class CorrectionError(Exception):
    pass


def digest(value):
    from django.core.serializers.json import DjangoJSONEncoder

    return hashlib.sha256(
        json.dumps(
            value,
            cls=DjangoJSONEncoder,
            sort_keys=True,
            separators=(',', ':'),
            ensure_ascii=False,
        ).encode()
    ).hexdigest()


def public_https(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 200:
        raise CorrectionError('Invalid public HTTPS image reference')
    if any(ord(char) < 33 or ord(char) == 127 for char in value):
        raise CorrectionError('Invalid public HTTPS image reference')
    try:
        parts = urlsplit(value)
        host = (parts.hostname or '').lower().rstrip('.')
        if (
            parts.scheme != 'https'
            or parts.port not in (None, 443)
            or parts.username
            or parts.password
            or '.' not in host
            or host.endswith(('.local', '.localhost', '.internal', '.test', '.invalid'))
        ):
            raise CorrectionError('Invalid public HTTPS image reference')
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise CorrectionError('Private addresses are forbidden')
    except ValueError as error:
        raise CorrectionError('Invalid public HTTPS image reference') from error
    return value


def validate_target(engine, database, origin, host, port):
    if (
        engine != 'django.db.backends.postgresql'
        or database != DATABASE
        or origin.rstrip('/') != ORIGIN
        or host not in {'127.0.0.1', 'localhost', '::1'}
        or str(port) != '55433'
    ):
        raise CorrectionError('Only the dedicated Radar TEST database and origin are allowed')


def sanitize_reviews(items):
    if not isinstance(items, list) or len(items) != 6:
        raise CorrectionError('Exactly six reviewed images are required')
    output, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            raise CorrectionError('Invalid reviewed image entry')
        source = item.get('source_url')
        if source in seen or EXPECTED_PAIRS.get(source) != item.get('external_id'):
            raise CorrectionError('The original six source URLs and URNs must match')
        seen.add(source)
        image = item.get('image')
        if (
            not isinstance(image, dict)
            or image.get('@type') != 'ImageObject'
            or image.get('license') != CC0_URL
            or item.get('checked_content_type') not in {'image/jpeg', 'image/png', 'image/webp'}
        ):
            raise CorrectionError('The reviewed ImageObject and CC0 evidence are required')
        url = public_https(image.get('contentUrl'))
        parts = urlsplit(url)
        if (
            parts.netloc != 'luna.alf4.org'
            or not re.fullmatch(r'/media/events/images/[0-9]+\.(?:jpg|jpeg|png|webp)', parts.path)
            or parts.query
            or parts.fragment
        ):
            raise CorrectionError('Image must be an original reviewed Luna media URL')
        credit = image.get('creditText')
        if (
            not isinstance(credit, str)
            or not credit.strip()
            or len(credit) > 255
            or any(unicodedata.category(char) in {'Cc', 'Cf'} for char in credit)
            or '<' in credit
            or '>' in credit
        ):
            raise CorrectionError('The real reviewed credit is required')
        try:
            evidence = public_https(image.get('url'))
        except CorrectionError:
            evidence = public_https(source)
        output.append(
            {
                'source_url': source,
                'external_id': item['external_id'],
                'image_url': url,
                'image_license': 'CC0-1.0',
                'image_credit': credit,
                'image_source_url': evidence,
                'include_image_in_open_data': True,
                'checked_content_type': item['checked_content_type'],
            }
        )
    return {
        'version': 1,
        'database': DATABASE,
        'origin': ORIGIN,
        'source_origin': SOURCE_ORIGIN,
        'images': sorted(output, key=lambda row: row['source_url']),
    }


def load_batch(path, expected_sha256):
    if not re.fullmatch(r'[a-f0-9]{64}', expected_sha256):
        raise CorrectionError('A reviewed SHA256 is required')
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32_768:
        raise CorrectionError('Use the small sanitized regular JSON file')
    content = path.read_bytes()
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected_sha256:
        raise CorrectionError('Reviewed image batch hash differs')
    data = json.loads(content)
    if (
        not isinstance(data, dict)
        or set(data)
        != {
            'version',
            'database',
            'origin',
            'source_origin',
            'images',
        }
        or any(
            data.get(key) != value
            for key, value in (
                ('version', 1),
                ('database', DATABASE),
                ('origin', ORIGIN),
                ('source_origin', SOURCE_ORIGIN),
            )
        )
    ):
        raise CorrectionError('Batch target metadata differs')
    reconstructed = []
    for row in data.get('images', []):
        if (
            not isinstance(row, dict)
            or set(row)
            != {
                'source_url',
                'external_id',
                *IMAGE_FIELDS,
                'checked_content_type',
            }
            or row.get('image_license') != 'CC0-1.0'
            or row.get('include_image_in_open_data') is not True
        ):
            raise CorrectionError('Unexpected sanitized image fields')
        reconstructed.append(
            {
                'source_url': row['source_url'],
                'external_id': row['external_id'],
                'checked_content_type': row['checked_content_type'],
                'image': {
                    '@type': 'ImageObject',
                    'license': CC0_URL,
                    'contentUrl': row['image_url'],
                    'creditText': row['image_credit'],
                    'url': row['image_source_url'],
                },
            }
        )
    if sanitize_reviews(reconstructed) != data:
        raise CorrectionError('Sanitized batch does not match its reviewed schema')
    return data, actual


def guard_settings():
    from django.conf import settings
    from django.db import connection

    database = connection.settings_dict
    validate_target(
        database['ENGINE'],
        database['NAME'],
        settings.FRONTEND_ORIGIN,
        database.get('HOST'),
        database.get('PORT'),
    )


def guard_connected_database():
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute('SELECT current_database(), inet_server_port()')
        name, port = cursor.fetchone()
    if name != DATABASE or port != 55433:
        raise CorrectionError('Connected database identity differs')


def table_counts():
    from django.db import connection

    output = {}
    for name in sorted(connection.introspection.table_names()):
        with connection.cursor() as cursor:
            cursor.execute('SELECT COUNT(*) FROM ' + connection.ops.quote_name(name))
            output[name] = cursor.fetchone()[0]
    return output


def protected_snapshot(targets, source):
    from apps.events.models import Event, EventDateChange, EventScheduleItem
    from apps.harvesting.models import Record, Revision, Source

    events = list(Event.objects.order_by('id').values())
    for event in events:
        if event['id'] in targets:
            for field in (*IMAGE_FIELDS, 'updated_at'):
                event.pop(field)
    return digest(
        {
            'events': events,
            'date_changes': list(EventDateChange.objects.order_by('pk').values()),
            'schedule': list(EventScheduleItem.objects.order_by('pk').values()),
            'source': list(Source.objects.filter(pk=source.pk).values()),
            'records': list(Record.objects.filter(source=source).order_by('pk').values()),
            'revisions': list(
                Revision.objects.filter(record__source=source).order_by('pk').values()
            ),
        }
    )


def correct_images(data, checksum, *, actor_username, source_slug, apply=False):
    from apps.events.models import Event, lock_event_writes
    from apps.harvesting.models import Record, Source
    from django.contrib.admin.models import CHANGE, LogEntry
    from django.contrib.auth import get_user_model
    from django.contrib.contenttypes.models import ContentType
    from django.db import transaction

    guard_settings()  # Before any DB connection/query: never even connect to production.
    with transaction.atomic():
        lock_event_writes()  # First database operation after BEGIN; same catalog write protocol.
        guard_connected_database()
        actor = get_user_model().objects.select_for_update().get(username=actor_username)
        if not actor.is_active or not actor.is_staff or not actor.has_perm('events.change_event'):
            raise CorrectionError('An active staff editor with events.change_event is required')
        source = Source.objects.select_for_update().get(slug=source_slug)
        parts = urlsplit(source.base_url)
        if (
            parts.scheme != 'https'
            or parts.hostname != 'luna.alf4.org'
            or parts.port not in (None, 443)
            or parts.username
            or parts.password
            or parts.query
            or parts.fragment
        ):
            raise CorrectionError('Harvest source is not the original Luna source')
        content_type = ContentType.objects.get(app_label='events', model='event')
        plans, targets = [], set()
        for item in data['images']:
            record = Record.objects.select_for_update().get(
                source=source,
                event__source_url=item['source_url'],
            )
            original_uuid = str(UUID(item['external_id'].removeprefix('urn:uuid:')))
            if record.external_id not in {item['external_id'], original_uuid}:
                raise CorrectionError('Original Luna URN/UUID differs; no remapping is allowed')
            event = (
                Event.objects.public()
                .select_for_update(of=('self',))
                .get(
                    pk=record.event_id,
                    source_url=item['source_url'],
                )
            )
            if event.pk != record.canonical_id or event.pk in targets:
                raise CorrectionError('Canonical identity differs or is duplicated')
            targets.add(event.pk)
            desired = {field: item[field] for field in IMAGE_FIELDS}
            current = {field: getattr(event, field) for field in IMAGE_FIELDS}
            empty = {
                'image_url': '',
                'image_license': Event.IMAGE_ALL_RIGHTS,
                'image_credit': '',
                'image_source_url': '',
                'include_image_in_open_data': False,
            }
            if current != desired and current != empty:
                raise CorrectionError('An existing different image/credit must not be overwritten')
            plans.append((event, desired, current == desired))
        before_counts = table_counts()
        before_protected = protected_snapshot(targets, source)
        changed, skipped = 0, 0
        for event, desired, unchanged in plans:
            if unchanged:
                skipped += 1
                continue
            for field, value in desired.items():
                setattr(event, field, value)
            event.full_clean()
            event.save(update_fields=(*IMAGE_FIELDS, 'updated_at'))
            LogEntry.objects.create(
                user_id=actor.pk,
                content_type_id=content_type.pk,
                object_id=str(event.pk),
                object_repr=str(event)[:200],
                action_flag=CHANGE,
                change_message=(
                    'Corrección editorial manual de imagen pública Luna CC0. '
                    'Sólo image_url, image_license, image_credit, image_source_url e '
                    'include_image_in_open_data. Revisión #37; lote SHA256=' + checksum
                ),
            )
            changed += 1
        after_protected = protected_snapshot(targets, source)
        after_counts = table_counts()
        expected_counts = dict(before_counts)
        expected_counts[LogEntry._meta.db_table] += changed
        if before_protected != after_protected or expected_counts != after_counts:
            raise CorrectionError(
                'A protected field, source/revision, history or row count changed'
            )
        for event, desired, _unchanged in plans:
            event.refresh_from_db()
            if any(getattr(event, field) != value for field, value in desired.items()):
                raise CorrectionError('Saved image metadata differs')
        report = {
            'ok': True,
            'mode': 'apply' if apply else 'dry_run_rolled_back',
            'database': DATABASE,
            'origin': ORIGIN,
            'targets': len(plans),
            'changed': changed,
            'skipped': skipped,
            'audit_entries': changed,
            'protected_fields_unchanged': True,
            'other_row_counts_unchanged': True,
            'protected_sha256': before_protected,
            'review_sha256': checksum,
            'source_record_revision_unchanged': True,
        }
        if not apply:
            transaction.set_rollback(True)
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend-root', type=Path, required=True)
    parser.add_argument('--images', type=Path, required=True)
    parser.add_argument('--expected-sha256', required=True)
    parser.add_argument('--source-slug', required=True)
    parser.add_argument('--actor', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', args.source_slug):
            raise CorrectionError('Invalid explicit Luna source slug')
        if not (args.backend_root / 'manage.py').is_file():
            raise CorrectionError('Use the already deployed test backend')
        data, checksum = load_batch(args.images, args.expected_sha256)
        sys.path.insert(0, str(args.backend_root.resolve()))
        import os

        os.environ['DJANGO_SETTINGS_MODULE'] = 'radar_api.settings'
        import django

        django.setup()
        report = correct_images(
            data,
            checksum,
            actor_username=args.actor,
            source_slug=args.source_slug,
            apply=args.apply,
        )
        print(json.dumps(report, sort_keys=True))
        return 0
    except Exception as error:
        # Never print settings, DSNs, driver errors or private user data.
        print(json.dumps({'ok': False, 'error': type(error).__name__}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

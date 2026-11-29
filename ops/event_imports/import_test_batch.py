#!/usr/bin/python3
import argparse
import json
import sys
import uuid
from datetime import datetime
from pathlib import Path


def guard_target(database, origin):
    if database != 'radar_community_test' or origin.rstrip('/') != 'https://test.radarcultural.mx':
        raise RuntimeError('This import is restricted to the Radar test database and test origin')


def import_batch(batch, *, apply=False):
    from apps.catalog.models import Category, ExternalIdentity, Place
    from apps.events.models import Event, lock_event_writes
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.db import IntegrityError, connection, transaction
    from django.utils.text import slugify

    guard_target(connection.settings_dict['NAME'], settings.FRONTEND_ORIGIN)
    if batch.get('version') != 1 or not 1 <= len(batch.get('events', [])) <= 20:
        raise ValueError('Expected a reviewed batch of 1 to 20 events')
    actor = get_user_model().objects.get(username='radar_admin_test', is_active=True, is_staff=True)
    report = {'applied': apply, 'created': [], 'skipped': [], 'database': 'radar_community_test'}
    with transaction.atomic():
        lock_event_writes()
        for row in batch['events']:
            event_id = uuid.uuid5(uuid.NAMESPACE_URL, 'radar-test-import:' + row['external_id'])
            if Event.objects.filter(id=event_id).exists():
                report['skipped'].append(str(event_id))
                continue
            start = datetime.fromisoformat(row['starts_at'])
            if start.utcoffset() is None:
                raise ValueError('Start time needs an explicit UTC offset')
            place_data = row['place'].copy()
            place_key = place_data.pop('external_id')
            qid = place_data.pop('wikidata_candidate', None)
            place_id = uuid.uuid5(uuid.NAMESPACE_URL, 'radar-test-import-place:' + place_key)
            place = Place.objects.filter(id=place_id).first()
            if place is None:
                place = Place(id=place_id, is_active=False, **place_data)
                try:
                    with transaction.atomic():
                        place.save()
                except IntegrityError:
                    # Different source URIs may describe the same normalized venue.
                    existing = Place.objects.filter(identity_key=place.identity_key).first()
                    if existing is None:
                        raise
                    place = existing
                place.full_clean()
            if qid and not ExternalIdentity.objects.filter(place=place, qid=qid).exists():
                identity = ExternalIdentity(
                    place=place,
                    qid=qid,
                    source_url=place_key,
                    state='suggested',
                    review_notes=(
                        'Candidato indicado por Artsdata; confirmar identidad y coordenadas '
                        'antes de publicar.'
                    ),
                )
                identity.full_clean()
                identity.save()
            category, _ = Category.objects.get_or_create(name=row['category'])
            event = Event(
                id=event_id,
                slug=slugify(row['title'])[:240] + '-' + event_id.hex[:8],
                title=row['title'],
                summary=row['summary'],
                description=row['description'],
                language_code=row.get('language_code', ''),
                time_zone=row['time_zone'],
                starts_at=start,
                ends_at=datetime.fromisoformat(row['ends_at']) if row.get('ends_at') else None,
                place=place,
                created_by=actor,
                external_organizer_name=row['organizer_name'],
                contribution_role=Event.CONTRIBUTION_PUBLIC_SOURCE,
                source_url=row['source_url'],
                description_license=Event.DESCRIPTION_CC0,
                admission_type=row['admission_type'],
                admission_options=row.get('admission_options', []),
                links=row['links'],
                accessibility=row['accessibility'],
                publication_status=Event.PUBLICATION_DRAFT,
            )
            event.full_clean()
            event.save()
            event.categories.add(category)
            assert not Event.objects.public().filter(id=event.pk).exists()
            report['created'].append(
                {
                    'id': str(event.pk),
                    'title': event.title,
                    'admin_path': f'/backend/admin/events/event/{event.pk}/change/',
                    'source': row['source_url'],
                }
            )
        if not apply:
            transaction.set_rollback(True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('batch')
    parser.add_argument('--backend', default='/opt/radar-community/current/backend')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--report')
    args = parser.parse_args()
    sys.path.insert(0, args.backend)
    import os

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'radar_api.settings')
    import django

    django.setup()
    result = import_batch(json.loads(Path(args.batch).read_text()), apply=args.apply)
    if args.report:
        destination = Path(args.report)
        destination.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'w') as output:
            json.dump(result, output, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False))

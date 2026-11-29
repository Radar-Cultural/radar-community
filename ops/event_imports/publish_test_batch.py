#!/usr/bin/env python3
"""Publish only an owner-requested, reviewed import batch in the Radar test DB."""

import argparse
import json
import sys
import time
import uuid
from pathlib import Path

from import_test_batch import guard_target


def publish_batch(batch, *, apply=False):
    from apps.events.models import Event, EventPublicationDecision, lock_event_writes
    from apps.events.services.publication import authorize_publication_transition
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.db import connection, transaction

    guard_target(connection.settings_dict['NAME'], settings.FRONTEND_ORIGIN)
    if batch.get('version') != 1 or not 1 <= len(batch.get('events', [])) <= 100:
        raise ValueError('Expected a reviewed batch of 1 to 100 events')
    actor = get_user_model().objects.get(username='radar_admin_test', is_active=True, is_staff=True)
    if not all(
        actor.has_perm('events.' + permission) for permission in ('review_event', 'publish_event')
    ):
        raise PermissionError('Test editorial actor lacks publication permissions')
    report = {
        'applied': apply,
        'published': [],
        'already_public': [],
        'database': 'radar_community_test',
    }
    started = time.perf_counter()
    with transaction.atomic():
        lock_event_writes()
        for row in batch['events']:
            identifier = uuid.uuid5(uuid.NAMESPACE_URL, 'radar-test-import:' + row['external_id'])
            event = (
                Event.objects.select_for_update(of=('self',))
                .select_related('place')
                .get(pk=identifier)
            )
            if event.source_url != row['source_url']:
                raise ValueError('Source changed since batch review; refusing publication')
            if event.visibility_status != Event.VISIBILITY_PUBLIC:
                raise ValueError('Refusing to override moderation visibility')
            if Event.objects.public().filter(pk=event.pk).exists():
                report['already_public'].append(str(event.pk))
                continue
            for target in (Event.PUBLICATION_REVIEW, Event.PUBLICATION_PUBLISHED):
                previous = event.publication_status
                if previous == target:
                    continue
                authorize_publication_transition(
                    previous_status=previous, new_status=target, actor=actor
                )
                event.publication_status = target
                if target == Event.PUBLICATION_PUBLISHED:
                    event.published_by = actor
                event.full_clean()
                event.save()
                EventPublicationDecision.objects.create(
                    event=event, actor=actor, previous_status=previous, new_status=target
                )
            if event.place and not event.place.is_active:
                event.place.is_active = True
                event.place.full_clean()
                event.place.save(update_fields=('is_active', 'updated_at'))
            if not Event.objects.public().filter(pk=event.pk).exists():
                raise ValueError('Reviewed event is still absent from the public queryset')
            report['published'].append({'id': str(event.pk), 'slug': event.slug})
        if not apply:
            transaction.set_rollback(True)
    report['seconds'] = round(time.perf_counter() - started, 4)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('batch', type=Path)
    parser.add_argument('--backend', default='/opt/radar-community/current/backend')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    sys.path.insert(0, args.backend)
    import os

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'radar_api.settings')
    import django

    django.setup()
    print(
        json.dumps(
            publish_batch(json.loads(args.batch.read_text()), apply=args.apply), ensure_ascii=False
        )
    )

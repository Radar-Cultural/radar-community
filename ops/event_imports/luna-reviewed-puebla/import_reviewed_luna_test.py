#!/usr/bin/env python3
"""Owner-run, test-only reviewed harvest. No network, no automatic execution on import."""

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID

EXPECTED_DATABASE = 'radar_community_test'
EXPECTED_ORIGIN = 'https://test.radarcultural.mx'
SOURCE_SLUG = 'luna-reviewed-puebla'


def guard_target(database, origin):
    if database != EXPECTED_DATABASE or origin != EXPECTED_ORIGIN:
        raise RuntimeError(
            'Refusing target: exact Radar test database AND test frontend origin required.'
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', required=True)
    parser.add_argument('--actor', required=True)
    parser.add_argument('--batch', type=Path, default=Path(__file__).with_name('batch.jsonld'))
    parser.add_argument('--config', type=Path, default=Path(__file__).with_name('source.json'))
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--apply', action='store_true')
    modes.add_argument('--dry-run', action='store_true')
    parser.add_argument(
        '--reviewed-publish',
        action='store_true',
        help='Explicit human-reviewed publication; dry-run simulates then rolls back.',
    )
    parser.add_argument('--reason', default='')
    parser.add_argument('--report', type=Path)
    options = parser.parse_args()
    if options.report and options.report.exists():
        parser.error('The report already exists; choose a new private report path.')
    if options.reviewed_publish and len(options.reason.strip()) < 20:
        parser.error('--reviewed-publish requires an explicit editorial --reason (20+ characters).')
    sys.path.insert(0, str(Path(options.backend).resolve()))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'radar_api.settings')
    import django

    django.setup()
    from apps.events.models import Event, lock_event_writes
    from apps.harvesting.documents import bounded_json, read_local_file
    from apps.harvesting.models import Record, Source
    from apps.harvesting.services import collect, configure_source, review
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.db import connection, transaction
    from django.test.utils import override_settings
    from django.urls import reverse

    guard_target(connection.settings_dict['NAME'], settings.FRONTEND_ORIGIN)
    if connection.vendor != 'postgresql':
        raise RuntimeError('The owner-run import requires the Radar test PostgreSQL database.')
    actor = get_user_model().objects.get(username=options.actor, is_active=True, is_staff=True)
    permissions = ['harvesting.configure_source', 'harvesting.collect_source']
    if options.reviewed_publish:
        permissions += [
            'harvesting.review_revision',
            'events.review_event',
            'events.publish_event',
        ]
    if not all(actor.has_perm(permission) for permission in permissions):
        raise RuntimeError('The selected test editor lacks an explicit required permission.')
    content, checksum = read_local_file(options.batch)
    document = bounded_json(content)
    config_content, _ = read_local_file(options.config)
    config = bounded_json(config_content)
    if config.get('slug') != SOURCE_SLUG or config.get('base_url') != 'https://luna.alf4.org/':
        raise RuntimeError('Unexpected source configuration.')
    nodes = document.get('@graph') if isinstance(document, dict) else None
    if not isinstance(nodes, list) or len(nodes) != 7:
        raise RuntimeError('This reviewed owner-run batch must contain exactly seven events.')
    identifiers, all_urls = [], set()
    for node in nodes:
        identifier = str(UUID(node['@id'].removeprefix('urn:uuid:')))
        if identifier in identifiers:
            raise RuntimeError('Repeated source identity.')
        identifiers.append(identifier)
        parsed = urlsplit(node['url'])
        if (
            parsed.scheme != 'https'
            or parsed.netloc != 'luna.alf4.org'
            or parsed.query
            or parsed.fragment
        ):
            raise RuntimeError('Unexpected canonical source URL.')
        all_urls.add(node['url'])
        all_urls.add(urlunsplit(('http', parsed.netloc, parsed.path, '', '')))
        if node.get('isAccessibleForFree') is not True or node.get('image'):
            raise RuntimeError('Only reviewed free, image-free events belong to this batch.')

    with override_settings(HARVESTING_ENABLED=True), transaction.atomic():
        lock_event_writes()
        guard_target(connection.settings_dict['NAME'], settings.FRONTEND_ORIGIN)
        existing = Source.objects.select_for_update().filter(slug=SOURCE_SLUG).first()
        desired = {
            key: config[key] for key in ('name', 'base_url', 'rights', 'authorization', 'time_zone')
        }
        desired['allowed_formats'] = sorted(config['formats'])
        if existing:
            if not existing.is_active or any(
                getattr(existing, key) != value for key, value in desired.items()
            ):
                raise RuntimeError(
                    'Existing source authorization differs; '
                    'review manually instead of overwriting it.'
                )
            source = existing
        else:
            source = configure_source(actor=actor, apply=True, **config)
        linked = set(
            Record.objects.filter(
                source=source, external_id__in=identifiers, event__isnull=False
            ).values_list('event_id', flat=True)
        )
        foreign = Event.objects.filter(source_url__in=all_urls).exclude(pk__in=linked)
        if foreign.exists():
            raise RuntimeError(
                'Canonical URLs already belong to other records; '
                'preserve their IDs and reconcile manually.'
            )
        for record in Record.objects.filter(source=source, external_id__in=identifiers):
            latest = record.revisions.order_by('-number').first()
            if latest and latest.run.file_sha256 != checksum:
                raise RuntimeError(
                    'A newer/different source file exists; this snapshot cannot overwrite it.'
                )
        before = {
            'events': Event.objects.count(),
            'public_events': Event.objects.public().count(),
        }
        collected = collect(
            actor=actor,
            source_slug=SOURCE_SLUG,
            format='jsonld',
            content=content,
            file_sha256=checksum,
            apply=True,
        )
        collected['applied'] = options.apply
        decisions = []
        for record in Record.objects.filter(source=source, external_id__in=identifiers).order_by(
            'external_id'
        ):
            proposal = record.revisions.order_by('-number').first()
            if (
                not proposal
                or proposal.run.file_sha256 != checksum
                or proposal.configuration_version != source.configuration_version
            ):
                raise RuntimeError(
                    'The latest revision does not belong to this exact reviewed snapshot.'
                )
            if proposal.state == 'quarantined':
                raise RuntimeError(
                    'Quarantined item: '
                    + str(record.external_id)
                    + ' '
                    + '; '.join(proposal.errors)
                )
            if options.reviewed_publish and proposal.state == 'pending_review':
                proposal = review(
                    actor=actor,
                    revision_id=proposal.pk,
                    accept=True,
                    reason=options.reason.strip(),
                )
            if proposal.state == 'rejected':
                raise RuntimeError(
                    'A human already rejected this revision; do not override that decision.'
                )
            record.refresh_from_db()
            decisions.append(
                {
                    'source_id': record.external_id,
                    'canonical_id': str(record.canonical_id),
                    'revision': proposal.number,
                    'state': proposal.state,
                    'event_path': reverse('public-event-page', kwargs={'slug': record.event.slug})
                    if record.event_id
                    else None,
                    'public': Event.objects.public().filter(pk=record.event_id).exists()
                    if record.event_id
                    else False,
                }
            )
        report = {
            'applied': options.apply,
            'database': EXPECTED_DATABASE,
            'source': SOURCE_SLUG,
            'sha256': checksum,
            'reviewed_publication_requested': options.reviewed_publish,
            'before': before,
            'projected_after': {
                'events': Event.objects.count(),
                'public_events': Event.objects.public().count(),
            },
            'collected': collected,
            'decisions': decisions,
            'notice': (
                'Historical dates are preserved; this is not a claim that every event is upcoming.'
            ),
        }
        if not options.apply:
            transaction.set_rollback(True)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if options.report:
        descriptor = os.open(options.report, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w') as output:
            output.write(encoded + '\n')
    print(encoded)


if __name__ == '__main__':
    main()

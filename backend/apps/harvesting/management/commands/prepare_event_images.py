"""Prepare licensed queue images and migrate existing public images to WebP in TEST."""

import json
from urllib.error import URLError

from django.conf import settings
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.events.models import Event, lock_event_writes
from apps.events.services.image_cache import prepare, prepared_url
from apps.harvesting.models import Revision
from apps.harvesting.services import authorize


class Command(BaseCommand):
    help = 'Convierte imágenes con licencia y crédito a WebP; sólo TEST, sin publicar revisiones.'

    def add_arguments(self, parser):
        parser.add_argument('--actor', required=True)
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        if (
            settings.FRONTEND_ORIGIN.rstrip('/') != 'https://test.radarcultural.mx'
            or settings.DATABASES['default']['NAME'] != 'radar_community_test'
            or settings.DATABASES['default']['ENGINE'] != 'django.db.backends.postgresql'
            or str(settings.DATABASES['default']['PORT']) != '55433'
            or settings.DATABASES['default']['HOST'] not in ('127.0.0.1', 'localhost')
        ):
            raise CommandError('Sólo se permite preparar imágenes en PostgreSQL de TEST.')
        actor = authorize(
            get_user_model().objects.get(username=options['actor']), 'events.review_event'
        )
        urls = set()
        for image in Event.objects.public().filter(include_image_in_open_data=True):
            if image.image_license != Event.IMAGE_ALL_RIGHTS and image.image_credit:
                urls.add(image.image_url)
        for payload in Revision.objects.filter(state='pending_review').values_list(
            'payload', flat=True
        ):
            event = payload.get('event') or {}
            if event.get('include_image_in_open_data') and event.get('image_credit'):
                urls.add(event['image_url'])
        results, prepared = [], set()
        for url in sorted(urls):
            if url.startswith(settings.FRONTEND_ORIGIN.rstrip('/') + '/backend/media/events/'):
                continue
            try:
                result = prepare(url, apply=options['apply'])
                prepared.add(url)
                results.append(result)
            except (ValidationError, OSError, URLError, ValueError) as error:
                results.append({'status': 'skipped', 'reason': type(error).__name__})
        changed = 0
        if options['apply']:
            with transaction.atomic():
                lock_event_writes()
                actor = authorize(actor, 'events.review_event')
                for event in (
                    Event.objects.public()
                    .select_for_update(of=('self',))
                    .filter(image_url__in=prepared, include_image_in_open_data=True)
                ):
                    replacement = prepared_url(event.image_url)
                    if replacement == event.image_url:
                        continue
                    event.image_url = replacement
                    event.full_clean()
                    event.save(update_fields=['image_url', 'updated_at'])
                    LogEntry.objects.log_actions(
                        user_id=actor.pk,
                        queryset=Event.objects.filter(pk=event.pk),
                        action_flag=CHANGE,
                        change_message=(
                            'Imagen autorizada convertida a WebP; fuente y crédito conservados.'
                        ),
                    )
                    changed += 1
        self.stdout.write(
            json.dumps(
                {
                    'applied': options['apply'],
                    'images': results,
                    'public_images_updated': changed,
                    'publication': 'unchanged',
                }
            )
        )

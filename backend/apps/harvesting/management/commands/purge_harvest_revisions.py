from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.events.models import lock_event_writes
from apps.harvesting.models import Revision
from apps.harvesting.services import authorize


class Command(BaseCommand):
    help = 'Limpia payloads cerrados >180 días; conserva IDs/decisiones. Dry-run por defecto.'

    def add_arguments(self, parser):
        parser.add_argument('--actor', required=True)
        parser.add_argument('--limit', type=int, default=100)
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--dry-run', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        if not 1 <= options['limit'] <= 1000 or (options['apply'] and options['dry_run']):
            raise CommandError('Usa un límite entre 1 y 1000 y sólo un modo.')
        try:
            actor = get_user_model().objects.get(username=options['actor'])
            authorize(actor, 'harvesting.review_revision')
        except (ObjectDoesNotExist, PermissionDenied) as error:
            raise CommandError(str(error)) from error
        lock_event_writes()
        revisions = list(
            Revision.objects.select_for_update()
            .filter(
                state__in=('accepted', 'rejected'),
                reviewed_at__lt=timezone.now() - timedelta(days=180),
                purged_at__isnull=True,
            )
            .order_by('created_at', 'id')[: options['limit']]
        )
        if options['apply']:
            for revision in revisions:
                bindings = revision.payload.get('applied_schedule', [])
                revision.payload = {'applied_schedule': bindings} if bindings else {}
                revision.errors, revision.warnings = [], []
                revision.review_note, revision.reviewed_by, revision.purged_at = (
                    '',
                    None,
                    timezone.now(),
                )
                revision.save(
                    update_fields=(
                        'payload',
                        'errors',
                        'warnings',
                        'review_note',
                        'reviewed_by',
                        'purged_at',
                    )
                )
        self.stdout.write(f'{"Limpiadas" if options["apply"] else "Candidatas"}: {len(revisions)}')

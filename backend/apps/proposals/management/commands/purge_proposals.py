from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.proposals.models import Proposal


class Command(BaseCommand):
    help = (
        'Suprime borradores inactivos >90 días y contenido retirado >180 días, en lotes acotados.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=100)
        parser.add_argument('--dry-run', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        limit = options['limit']
        if not 1 <= limit <= 1000:
            from django.core.management.base import CommandError

            raise CommandError('--limit debe estar entre 1 y 1000.')
        now = timezone.now()
        drafts = list(
            Proposal.objects.select_for_update()
            .filter(state=Proposal.STATE_DRAFT, updated_at__lt=now - timedelta(days=90))
            .order_by('updated_at')
            .values_list('pk', flat=True)[:limit]
        )
        withdrawn = list(
            Proposal.objects.filter(
                state=Proposal.STATE_WITHDRAWN,
                withdrawn_at__lt=now - timedelta(days=180),
                purged_at__isnull=True,
            )
            .order_by('withdrawn_at')
            .values_list('pk', flat=True)[:limit]
        )
        if not options['dry_run']:
            # Re-check mutable states in each statement: a recent submit/edit must survive.
            Proposal.objects.filter(
                pk__in=drafts, state=Proposal.STATE_DRAFT, updated_at__lt=now - timedelta(days=90)
            ).delete()
            for proposal in Proposal.objects.select_for_update().filter(
                pk__in=withdrawn,
                state=Proposal.STATE_WITHDRAWN,
                withdrawn_at__lt=now - timedelta(days=180),
                purged_at__isnull=True,
            ):
                proposal.title = ''
                proposal.body = ''
                proposal.links = []
                proposal.fingerprint = ''
                proposal.author = None
                proposal.consented_at = None
                proposal.terms_version = ''
                proposal.conduct_version = ''
                proposal.github_issue_url = ''
                proposal.purged_at = now
                proposal.save()
                proposal.transitions.update(actor=None, reason='')
        self.stdout.write(
            f'Borradores vencidos: {len(drafts)}; retirados para suprimir: {len(withdrawn)}; '
            f'validación sin cambios: {options["dry_run"]}'
        )

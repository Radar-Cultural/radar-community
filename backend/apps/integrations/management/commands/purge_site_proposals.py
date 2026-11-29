from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.events.models import lock_event_writes
from apps.integrations.models import EventProposal, SiteChange


class Command(BaseCommand):
    help = (
        'Expira propuestas pendientes y elimina payloads rechazados de más de 180 días, por lotes.'
    )

    @transaction.atomic
    def handle(self, *args, **options):
        lock_event_writes()
        cutoff = timezone.now() - timedelta(days=180)
        proposals = list(
            EventProposal.objects.select_for_update()
            .filter(created_at__lt=cutoff, state__in=('pending_review', 'rejected'))
            .exclude(payload={})
            .order_by('created_at', 'id')[:200]
        )
        for proposal in proposals:
            proposal.payload = {}
            fields = ['payload']
            if proposal.state == 'pending_review':
                proposal.state = 'rejected'
                proposal.reviewed_at = timezone.now()
                proposal.review_note = (
                    'Rechazo automático por vencimiento de retención de 180 días.'
                )
                fields += ['state', 'reviewed_at', 'review_note']
                SiteChange.objects.create(binding=proposal.binding)
            proposal.save(update_fields=fields)
        self.stdout.write(f'Payloads de propuestas vencidas depurados: {len(proposals)}')

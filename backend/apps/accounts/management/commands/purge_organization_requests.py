"""Bounded retention, with the same owner-first lock order as intake/review."""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import OrganizationRequest, OrganizationRequestDecision, User


class Command(BaseCommand):
    help = 'Elimina borradores obsoletos, caduca envíos y anonimiza solicitudes cerradas.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=100)

    def handle(self, *args, **options):
        limit = options['limit']
        if not 1 <= limit <= 1000:
            raise CommandError('limit debe estar entre 1 y 1000.')
        now = timezone.now()
        draft_deadline, closed_deadline = now - timedelta(days=90), now - timedelta(days=180)
        due = (
            Q(state='draft', updated_at__lt=draft_deadline)
            | Q(state='submitted', expires_at__lte=now)
            | Q(state__in=OrganizationRequest.TERMINAL_STATES, closed_at__lt=closed_deadline)
        )
        candidates = list(
            OrganizationRequest.objects.filter(due)
            .order_by('updated_at', 'id')
            .values_list('pk', 'requester_id')[:limit]
        )
        counts = {'drafts_deleted': 0, 'expired': 0, 'anonymized': 0}
        for pk, owner_id in candidates:
            with transaction.atomic():
                if owner_id:
                    User.objects.select_for_update(no_key=True).filter(pk=owner_id).first()
                item = OrganizationRequest.objects.select_for_update().filter(pk=pk).first()
                if item is None or item.requester_id != owner_id:
                    continue
                if item.state == 'draft' and item.updated_at < draft_deadline:
                    item.delete()
                    counts['drafts_deleted'] += 1
                elif item.state == 'submitted' and item.expires_at and item.expires_at <= now:
                    item.state, item.closed_at = 'expired', now
                    item.save(update_fields=['state', 'closed_at', 'updated_at'])
                    counts['expired'] += 1
                elif (
                    item.state in item.TERMINAL_STATES
                    and item.closed_at
                    and item.closed_at < closed_deadline
                ):
                    OrganizationRequestDecision.objects.filter(request=item).delete()
                    # Only retention anonymizes these records; preserve cultural/team data.
                    OrganizationRequest.objects.filter(pk=pk).update(
                        requester=None,
                        organization=None,
                        state='purged',
                        name='',
                        description='',
                        website='',
                        affiliation='',
                        evidence_urls=[],
                        fingerprint='',
                        email_stamp='',
                        credential_stamp='',
                        terms_version='',
                        privacy_version='',
                        accuracy_accepted_at=None,
                        authority_accepted_at=None,
                        updated_at=now,
                    )
                    counts['anonymized'] += 1
        self.stdout.write(' '.join(f'{key}={value}' for key, value in counts.items()))

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import AccountChallenge, AccountDelivery, AccountSecurityQuota
from apps.accounts.services.account_security import delivery_usable


class Command(BaseCommand):
    help = 'Purga acotada de pruebas caducadas, payloads y cuotas; no necesita proveedor.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=100)

    def handle(self, *args, **options):
        limit = options['limit']
        if not 1 <= limit <= 1000:
            raise CommandError('limit debe estar entre 1 y 1000.')
        now = timezone.now()
        query = AccountDelivery.objects.filter(state__in=('queued', 'processing'))
        cleared = 0
        for delivery in query.select_related('challenge__user').order_by('created_at')[:limit]:
            if not delivery_usable(delivery, now, require_enabled=False):
                cleared += query.filter(pk=delivery.pk).update(
                    state='cancelled',
                    encrypted_payload='',
                    lease_id=None,
                    lease_until=None,
                    finished_at=now,
                    error_code='proof_unavailable',
                )
        ids = list(
            AccountChallenge.objects.filter(created_at__lt=now - timedelta(days=7))
            .order_by('created_at')
            .values_list('pk', flat=True)[:limit]
        )
        AccountChallenge.objects.filter(pk__in=ids).delete()
        keys = list(
            AccountSecurityQuota.objects.filter(expires_at__lte=now)
            .order_by('expires_at')
            .values_list('pk', flat=True)[:limit]
        )
        AccountSecurityQuota.objects.filter(pk__in=keys).delete()
        self.stdout.write(f'payloads={cleared} challenges={len(ids)} quotas={len(keys)}')

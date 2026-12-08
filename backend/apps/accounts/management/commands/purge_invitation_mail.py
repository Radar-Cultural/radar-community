from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import InvitationDelivery


class Command(BaseCommand):
    help = 'Borra payloads de invitaciones caducadas, aceptadas o revocadas, incluso sin proveedor.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=100)

    def handle(self, *args, **options):
        if not 1 <= options['limit'] <= 1000:
            raise CommandError('limit debe estar entre 1 y 1000.')
        query = InvitationDelivery.objects.filter(state__in=('queued', 'processing')).filter(
            Q(invitation__expires_at__lte=timezone.now())
            | Q(invitation__revoked_at__isnull=False)
            | Q(invitation__accepted_at__isnull=False)
        )
        ids = list(query.order_by('created_at').values_list('pk', flat=True)[: options['limit']])
        count = query.filter(pk__in=ids).update(
            state='cancelled',
            encrypted_payload='',
            error_code='invitation_unavailable',
            lease_id=None,
            lease_until=None,
            finished_at=timezone.now(),
        )
        self.stdout.write(str(count))

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import DiscoverySnapshot


class Command(BaseCommand):
    help = 'Elimina recorridos de descubrimiento caducados; programar cada 15 minutos.'

    def handle(self, *args, **options):
        count = 0
        while True:
            expired = list(
                DiscoverySnapshot.objects.filter(expires_at__lte=timezone.now()).values_list(
                    'pk', flat=True
                )[:1000]
            )
            if not expired:
                break
            deleted, _ = DiscoverySnapshot.objects.filter(pk__in=expired).delete()
            count += deleted
        self.stdout.write(f'Recorridos caducados eliminados: {count}')

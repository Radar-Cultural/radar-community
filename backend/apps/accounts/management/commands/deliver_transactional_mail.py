import json
from collections import Counter

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.services.mail import available, deliver_one


class Command(BaseCommand):
    help = (
        'Procesa hasta 100 mensajes privados cifrados; requiere correo configurado explícitamente.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=20)

    def handle(self, *args, **options):
        limit = options['limit']
        if not 1 <= limit <= 100:
            raise CommandError('limit debe estar entre 1 y 100.')
        if not available():
            raise CommandError(
                'Correo transaccional desactivado o incompleto; no se ha enviado nada.'
            )
        counts = Counter()
        for _ in range(limit):
            result = deliver_one()
            if result is None:
                break
            counts[result] += 1
        self.stdout.write(json.dumps(dict(counts), sort_keys=True))

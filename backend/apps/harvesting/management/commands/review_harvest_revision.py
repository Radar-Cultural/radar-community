import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.harvesting.services import review


class Command(BaseCommand):
    help = 'Decide explícitamente una revisión privada; aceptar publica o retira el evento.'

    def add_arguments(self, parser):
        parser.add_argument('revision_id')
        parser.add_argument('--actor', required=True)
        parser.add_argument('--decision', choices=('accept', 'reject'), required=True)
        parser.add_argument('--reason', required=True)

    def handle(self, *args, **options):
        try:
            actor = get_user_model().objects.get(username=options['actor'])
            revision = review(
                actor=actor,
                revision_id=options['revision_id'],
                accept=options['decision'] == 'accept',
                reason=options['reason'],
            )
        except (ObjectDoesNotExist, PermissionDenied, ValidationError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps({'id': str(revision.pk), 'state': revision.state}))

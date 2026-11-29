import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.harvesting.documents import FORMATS, read_local_file
from apps.harvesting.services import collect


class Command(BaseCommand):
    help = 'Recopila un archivo local para revisión; dry-run por defecto y nunca autopublica.'

    def add_arguments(self, parser):
        parser.add_argument('--actor', required=True)
        parser.add_argument('--source', required=True)
        parser.add_argument('--format', choices=sorted(FORMATS), required=True)
        parser.add_argument('--file', required=True)
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        try:
            actor = get_user_model().objects.get(username=options['actor'])
            content, checksum = read_local_file(options['file'])
            report = collect(
                actor=actor,
                source_slug=options['source'],
                format=options['format'],
                content=content,
                file_sha256=checksum,
                apply=options['apply'],
            )
        except (ObjectDoesNotExist, PermissionDenied, ValidationError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps(report, ensure_ascii=False))

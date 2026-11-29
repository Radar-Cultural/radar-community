import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import OrganizationProfile
from apps.harvesting.documents import bounded_json, read_local_file
from apps.harvesting.services import configure_source


class Command(BaseCommand):
    help = 'Planifica o registra una fuente editorial explícita; no escribe sin --apply.'

    def add_arguments(self, parser):
        parser.add_argument('--actor', required=True)
        parser.add_argument('--slug', required=True)
        parser.add_argument('--name', required=True)
        parser.add_argument('--base-url', required=True)
        parser.add_argument('--format', action='append', dest='formats', required=True)
        parser.add_argument('--rights-file', required=True)
        parser.add_argument('--authorization', required=True)
        parser.add_argument('--time-zone', default='')
        parser.add_argument('--disable', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--publisher', help='Slug de la organización publicadora verificada.')

    def handle(self, *args, **options):
        try:
            actor = get_user_model().objects.get(username=options['actor'])
            rights, _checksum = read_local_file(options['rights_file'])
            source = configure_source(
                actor=actor,
                slug=options['slug'],
                name=options['name'],
                base_url=options['base_url'],
                formats=options['formats'],
                rights=bounded_json(rights),
                authorization=options['authorization'],
                time_zone=options['time_zone'],
                active=not options['disable'],
                apply=options['apply'],
                publisher=OrganizationProfile.objects.get(slug=options['publisher'])
                if options['publisher']
                else None,
            )
        except (ObjectDoesNotExist, PermissionDenied, ValidationError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(
            json.dumps(
                {
                    'applied': options['apply'],
                    'source': source.slug,
                    'configuration_version': source.configuration_version,
                }
            )
        )

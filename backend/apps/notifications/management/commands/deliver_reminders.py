import json

from django.core.management.base import BaseCommand

from apps.notifications.services import available, deliver, scan_reminders


class Command(BaseCommand):
    help = 'Queue and deliver bounded private reminders; no endpoint or personal data in output.'

    def handle(self, *args, **options):
        if not available():
            self.stdout.write(json.dumps({'disabled': True}))
            return
        queued = scan_reminders()
        self.stdout.write(json.dumps({'queued': queued, **deliver()}))

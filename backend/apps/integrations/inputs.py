from rest_framework import serializers

from apps.api.contribution_views import EventDraftInput
from apps.events.models import Event


class SiteEventDraftInput(EventDraftInput):
    event_status = serializers.ChoiceField(choices=Event.STATUS_CHOICES, required=False)

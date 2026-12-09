from django.db.models import Prefetch

from apps.catalog.models import ExternalIdentity
from apps.events.models import Event, EventScheduleItem, Performer


def public_event_queryset():
    identities = ExternalIdentity.objects.filter(
        state='verified',
        reviewed_at__isnull=False,
        reviewed_by__isnull=False,
        checked_at__isnull=False,
    ).only(
        'qid', 'place_id', 'organization_id', 'work_id', 'performer_id', 'audience_id', 'event_id'
    )
    return (
        Event.objects.public()
        .select_related('place', 'place__parent', 'organizer', 'parent', 'work', 'publisher')
        .prefetch_related(
            'categories',
            'audiences',
            Prefetch(
                'schedule_items',
                queryset=EventScheduleItem.objects.select_related(
                    'place', 'place__parent'
                ).prefetch_related(
                    Prefetch(
                        'place__external_identities',
                        queryset=identities,
                        to_attr='verified_identities',
                    )
                ),
            ),
            'date_changes',
            *[
                Prefetch(path, queryset=identities, to_attr='verified_identities')
                for path in [
                    'external_identities',
                    'place__external_identities',
                    'organizer__external_identities',
                    'work__external_identities',
                    'publisher__external_identities',
                    'audiences__external_identities',
                ]
            ],
            Prefetch(
                'performers',
                queryset=Performer.objects.filter(is_public=True).prefetch_related(
                    Prefetch(
                        'external_identities', queryset=identities, to_attr='verified_identities'
                    )
                ),
                to_attr='public_performers',
            ),
        )
    )


def public_performers(event):
    if hasattr(event, 'public_performers'):
        return event.public_performers
    return event.performers.filter(is_public=True)

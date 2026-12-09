"""Keep the public event cursor in sync with related editorial changes."""

from django.db import transaction
from django.db.models import Q
from django.db.models.signals import m2m_changed, post_delete, post_save, pre_delete, pre_save
from django.dispatch import receiver
from django.utils import timezone

from apps.accounts.models import OrganizationProfile
from apps.catalog.models import Audience, Category, ExternalIdentity, Place

from .models import CreativeWork, Event, EventScheduleItem, Performer, lock_event_writes


def _touch_events(event_ids, using):
    with transaction.atomic(using=using):
        lock_event_writes(using=using)
        Event.objects.using(using).filter(pk__in=event_ids).update(updated_at=timezone.now())


@receiver(pre_delete, sender=Event)
@receiver(pre_delete, sender=Category)
@receiver(pre_delete, sender=Audience)
@receiver(pre_delete, sender=Place)
@receiver(pre_delete, sender=OrganizationProfile)
@receiver(pre_delete, sender=CreativeWork)
@receiver(pre_delete, sender=Performer)
@receiver(pre_delete, sender=EventScheduleItem)
@receiver(pre_delete, sender=ExternalIdentity)
def lock_before_catalog_deletion(sender, instance, using, **kwargs):
    # Django's deletion Collector already wraps pre_delete and its writes atomically.
    lock_event_writes(using=using)


@receiver(m2m_changed, sender=Event.categories.through)
@receiver(m2m_changed, sender=Event.audiences.through)
@receiver(m2m_changed, sender=Event.performers.through)
def lock_before_membership_write(sender, action, using, **kwargs):
    if action in {'pre_add', 'pre_remove', 'pre_clear'}:
        lock_event_writes(using=using)


@receiver(pre_save, sender=EventScheduleItem)
def remember_previous_schedule_event(sender, instance, using, **kwargs):
    instance._previous_event_id = (
        sender.objects.using(using)
        .filter(pk=instance.pk)
        .values_list('event_id', flat=True)
        .first()
        if instance.pk
        else None
    )


@receiver(post_save, sender=EventScheduleItem)
def touch_event_after_schedule_save(sender, instance, using, **kwargs):
    event_ids = {instance.event_id, getattr(instance, '_previous_event_id', None)}
    _touch_events(event_ids - {None}, using)


@receiver(post_delete, sender=EventScheduleItem)
def touch_event_after_schedule_delete(sender, instance, using, **kwargs):
    _touch_events((instance.event_id,), using)


def _touch_membership(action, instance, reverse, pk_set, using, relation):
    if action in {'post_add', 'post_remove'}:
        _touch_events(pk_set if reverse else (instance.pk,), using)
    elif action == 'post_clear' and not reverse:
        _touch_events((instance.pk,), using)
    elif action == 'pre_clear' and reverse:
        # post_clear has no pk_set; capture the affected events before the join rows disappear.
        event_ids = (
            Event.objects.using(using).filter(**{relation: instance}).values_list('pk', flat=True)
        )
        _touch_events(event_ids, using)


@receiver(m2m_changed, sender=Event.categories.through)
def touch_events_after_category_membership(
    sender, action, instance, reverse, pk_set, using, **kwargs
):
    _touch_membership(action, instance, reverse, pk_set, using, 'categories')


@receiver(m2m_changed, sender=Event.audiences.through)
def touch_events_after_audience_membership(
    sender, action, instance, reverse, pk_set, using, **kwargs
):
    _touch_membership(action, instance, reverse, pk_set, using, 'audiences')


@receiver(post_save, sender=Category)
@receiver(pre_delete, sender=Category)
def touch_events_after_category_edit(sender, instance, using, **kwargs):
    event_ids = Event.objects.using(using).filter(categories=instance).values_list('pk', flat=True)
    _touch_events(event_ids, using)


@receiver(post_save, sender=Audience)
@receiver(pre_delete, sender=Audience)
def touch_events_after_audience_edit(sender, instance, using, **kwargs):
    event_ids = Event.objects.using(using).filter(audiences=instance).values_list('pk', flat=True)
    _touch_events(event_ids, using)


@receiver(post_save, sender=Place)
def touch_events_after_place_edit(sender, instance, using, **kwargs):
    event_ids = (
        Event.objects.using(using)
        .filter(
            Q(place_id=instance.pk)
            | Q(place__parent_id=instance.pk)
            | Q(schedule_items__place_id=instance.pk)
            | Q(schedule_items__place__parent_id=instance.pk)
        )
        .values_list('pk', flat=True)
    )
    _touch_events(event_ids, using)


@receiver(post_save, sender=OrganizationProfile)
def touch_events_after_organization_edit(sender, instance, using, **kwargs):
    event_ids = (
        Event.objects.using(using)
        .filter(Q(organizer_id=instance.pk) | Q(publisher_id=instance.pk))
        .values_list('pk', flat=True)
    )
    _touch_events(event_ids, using)


@receiver(m2m_changed, sender=Event.performers.through)
def touch_events_after_performer_membership(
    sender, action, instance, reverse, pk_set, using, **kwargs
):
    _touch_membership(action, instance, reverse, pk_set, using, 'performers')


@receiver(post_save, sender=CreativeWork)
@receiver(pre_delete, sender=CreativeWork)
def touch_events_after_work_edit(sender, instance, using, **kwargs):
    ids = Event.objects.using(using).filter(work_id=instance.pk).values_list('pk', flat=True)
    _touch_events(ids, using)


@receiver(post_save, sender=Performer)
@receiver(pre_delete, sender=Performer)
def touch_events_after_performer_edit(sender, instance, using, **kwargs):
    ids = Event.objects.using(using).filter(performers=instance).values_list('pk', flat=True)
    _touch_events(ids, using)


IDENTITY_EVENT_PATHS = {
    'event_id': ('pk',),
    'place_id': (
        'place_id',
        'place__parent_id',
        'schedule_items__place_id',
        'schedule_items__place__parent_id',
    ),
    'organization_id': ('organizer_id', 'publisher_id'),
    'work_id': ('work_id',),
    'performer_id': ('performers__pk',),
    'audience_id': ('audiences__pk',),
}


@receiver(pre_save, sender=ExternalIdentity)
def remember_previous_identity_target(sender, instance, using, **kwargs):
    instance._previous_targets = (
        sender.objects.using(using).filter(pk=instance.pk).values(*IDENTITY_EVENT_PATHS).first()
        or {}
    )


@receiver(post_save, sender=ExternalIdentity)
@receiver(pre_delete, sender=ExternalIdentity)
def touch_events_after_identity_edit(sender, instance, using, **kwargs):
    query = Q(pk__in=[])
    current = {name: getattr(instance, name) for name in IDENTITY_EVENT_PATHS}
    for targets in (current, getattr(instance, '_previous_targets', {})):
        for name, paths in IDENTITY_EVENT_PATHS.items():
            if targets.get(name):
                for path in paths:
                    query |= Q(**{path: targets[name]})
    ids = Event.objects.using(using).filter(query).values_list('pk', flat=True)
    _touch_events(ids, using)

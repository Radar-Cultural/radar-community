"""Durable notices for own catalog records, including ancestor withdrawals."""

from django.db import transaction
from django.db.models import F, Q
from django.db.models.signals import m2m_changed, post_delete, post_save, pre_delete
from django.dispatch import receiver

from apps.accounts.models import OrganizationProfile
from apps.catalog.models import Audience, Category, ExternalIdentity, Place
from apps.events.models import CreativeWork, Event, EventScheduleItem, Performer, lock_event_writes
from apps.events.signals import IDENTITY_EVENT_PATHS

from .models import EventBinding, SiteChange


def mark_bindings(event_filter, using='default'):
    with transaction.atomic(using=using):
        lock_event_writes(using=using)
        bindings = EventBinding.objects.using(using).filter(
            event__in=Event.objects.using(using).filter(event_filter)
        )
        ids = list(bindings.values_list('pk', flat=True))
        if ids:
            bindings.update(radar_revision=F('radar_revision') + 1)
            SiteChange.objects.using(using).bulk_create(
                [SiteChange(binding_id=pk) for pk in ids], batch_size=200
            )


@receiver(post_save, sender=Event)
def changed_event(sender, instance, using, **kwargs):
    mark_bindings(
        Q(pk=instance.pk)
        | Q(parent_id=instance.pk)
        | Q(parent__parent_id=instance.pk)
        | Q(parent__parent__parent_id=instance.pk),
        using,
    )


@receiver(pre_delete, sender=Event)
def removed_event(sender, instance, using, **kwargs):
    changed_event(sender, instance, using)


@receiver(post_save, sender=EventScheduleItem)
@receiver(post_delete, sender=EventScheduleItem)
def changed_schedule(sender, instance, using, **kwargs):
    ids = {instance.event_id, getattr(instance, '_previous_event_id', None)} - {None}
    mark_bindings(Q(pk__in=ids), using)


@receiver(m2m_changed, sender=Event.categories.through)
@receiver(m2m_changed, sender=Event.audiences.through)
@receiver(m2m_changed, sender=Event.performers.through)
def changed_memberships(sender, instance, action, reverse, pk_set, using, **kwargs):
    if action in {'post_add', 'post_remove'}:
        mark_bindings(Q(pk__in=pk_set) if reverse else Q(pk=instance.pk), using)
    elif action == 'post_clear' and not reverse:
        mark_bindings(Q(pk=instance.pk), using)
    elif action == 'pre_clear' and reverse:
        relation = {Category: 'categories', Audience: 'audiences', Performer: 'performers'}[
            type(instance)
        ]
        mark_bindings(Q(**{relation: instance}), using)


@receiver(post_save, sender=Place)
def changed_place(sender, instance, using, **kwargs):
    mark_bindings(
        Q(place=instance)
        | Q(place__parent=instance)
        | Q(schedule_items__place=instance)
        | Q(schedule_items__place__parent=instance),
        using,
    )


@receiver(post_save, sender=OrganizationProfile)
def changed_organization(sender, instance, using, **kwargs):
    mark_bindings(Q(organizer=instance) | Q(publisher=instance), using)


@receiver(post_save, sender=Category)
@receiver(pre_delete, sender=Category)
@receiver(post_save, sender=Audience)
@receiver(pre_delete, sender=Audience)
@receiver(post_save, sender=CreativeWork)
@receiver(pre_delete, sender=CreativeWork)
@receiver(post_save, sender=Performer)
@receiver(pre_delete, sender=Performer)
def changed_catalog(sender, instance, using, **kwargs):
    relation = {
        Category: 'categories',
        Audience: 'audiences',
        CreativeWork: 'work',
        Performer: 'performers',
    }[sender]
    mark_bindings(Q(**{relation: instance}), using)


@receiver(post_save, sender=ExternalIdentity)
@receiver(pre_delete, sender=ExternalIdentity)
def changed_identity(sender, instance, using, **kwargs):
    query = Q(pk__in=[])
    current = {name: getattr(instance, name) for name in IDENTITY_EVENT_PATHS}
    for targets in (current, getattr(instance, '_previous_targets', {})):
        for name, paths in IDENTITY_EVENT_PATHS.items():
            if targets.get(name):
                for path in paths:
                    query |= Q(**{path: targets[name]})
    mark_bindings(query, using)

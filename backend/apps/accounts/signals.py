from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import OrganizationAudit, OrganizationMembership, OrganizationProfile


@receiver(post_save, sender=OrganizationProfile)
def bootstrap_legacy_organization(sender, instance, created, raw=False, **kwargs):
    if not created or raw or not instance.user_id:
        return
    membership, added = OrganizationMembership.objects.get_or_create(
        organization=instance, user_id=instance.user_id, defaults={'role': 'admin'}
    )
    if added:
        OrganizationAudit.objects.create(
            organization=instance,
            actor_id=instance.user_id,
            action='legacy_bootstrap',
            subject_id=membership.pk,
        )

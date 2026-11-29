from django.conf import settings
from django.db.models.signals import pre_delete
from django.dispatch import receiver
from django.utils import timezone

from .models import Proposal, ProposalTransition


@receiver(pre_delete, sender=settings.AUTH_USER_MODEL)
def withdraw_before_account_deletion(sender, instance, using, **kwargs):
    """An erased account cannot leave pending submissions for later auto-publication."""
    # Keep author -> proposal lock order, also when deleting an account concurrently.
    sender.objects.using(using).select_for_update().filter(pk=instance.pk).first()
    for proposal in (
        Proposal.objects.using(using)
        .select_for_update()
        .filter(author=instance)
        .exclude(state=Proposal.STATE_WITHDRAWN)
    ):
        previous = proposal.state
        proposal.state = Proposal.STATE_WITHDRAWN
        proposal.withdrawn_at = timezone.now()
        proposal.save(using=using, update_fields=('state', 'withdrawn_at', 'updated_at'))
        ProposalTransition.objects.using(using).create(
            proposal=proposal,
            actor=None,
            action=ProposalTransition.ACTION_WITHDRAW,
            previous_state=previous,
            new_state=Proposal.STATE_WITHDRAWN,
            reason='Retirada al eliminar la cuenta de origen.',
        )

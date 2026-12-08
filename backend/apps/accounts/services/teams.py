import hashlib
import secrets
from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.accounts.models import (
    OrganizationAudit,
    OrganizationInvitation,
    OrganizationMembership,
    OrganizationProfile,
    User,
)


def has_membership(user, organization, *, admin=False):
    query = OrganizationMembership.objects.filter(
        user=user, user__is_active=True, organization=organization, is_active=True
    )
    if admin:
        query = query.filter(role='admin')
    return query.exists()


def locked_organization(slug, user, *, admin=True, require_verified=False):
    organization = get_object_or_404(OrganizationProfile.objects.select_for_update(), slug=slug)
    if not has_membership(user, organization, admin=admin):
        from django.http import Http404

        raise Http404()
    if require_verified and not organization.is_verified:
        raise PermissionDenied('La organización debe mantener su verificación.')
    return organization


def audit(organization, actor, action, subject_id, **details):
    OrganizationAudit.objects.create(
        organization=organization,
        actor=actor,
        action=action,
        subject_id=subject_id,
        details=details,
    )


class InvitationLimit(Exception):
    pass


@transaction.atomic
def invite(slug, *, actor, email, role, delivery='manual'):
    from . import mail

    organization = locked_organization(slug, actor, require_verified=True)
    if role not in dict(OrganizationMembership.ROLE_CHOICES):
        raise ValidationError('Rol de equipo inválido.')
    if delivery not in ('manual', 'email'):
        raise ValidationError('Forma de entrega inválida.')
    if delivery == 'email' and not mail.available():
        raise mail.MailUnavailable()
    if (
        OrganizationInvitation.objects.filter(
            organization=organization,
            revoked_at__isnull=True,
            accepted_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).count()
        >= 100
    ):
        raise InvitationLimit()
    token = secrets.token_urlsafe(32)
    invitation = OrganizationInvitation.objects.create(
        organization=organization,
        email=email.strip().casefold(),
        role=role,
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        invited_by=actor,
        expires_at=timezone.now() + timedelta(days=7),
    )
    audit(organization, actor, 'invited', invitation.pk, role=role)
    if delivery == 'email':
        mail.queue_invitation(invitation, token)
    return invitation, token


@transaction.atomic
def accept(token, *, actor):
    if actor.account_type != User.ACCOUNT_PERSON:
        raise PermissionDenied('La invitación se acepta desde una cuenta personal.')
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    invitation = OrganizationInvitation.objects.filter(token_hash=token_hash).first()
    if invitation is None:
        raise ValidationError('Invitación no disponible.')
    # Lock organization before invitation everywhere to keep lock order consistent.
    organization = OrganizationProfile.objects.select_for_update().get(
        pk=invitation.organization_id
    )
    invitation = OrganizationInvitation.objects.select_for_update().get(pk=invitation.pk)
    if (
        invitation.revoked_at
        or invitation.accepted_at
        or invitation.expires_at <= timezone.now()
        or not organization.is_verified
        or not invitation.invited_by_id
        or not has_membership(invitation.invited_by, organization, admin=True)
    ):
        raise ValidationError('Invitación caducada, revocada o no disponible.')
    if actor.email.casefold() != invitation.email:
        raise PermissionDenied('Esta invitación corresponde a otra cuenta.')
    membership, created = OrganizationMembership.objects.get_or_create(
        organization=organization, user=actor, defaults={'role': invitation.role}
    )
    if not created and membership.is_active:
        raise ValidationError(
            'La persona ya pertenece al equipo; cambia su rol desde la gestión de miembros.'
        )
    membership.role = invitation.role
    membership.is_active = True
    membership.revoked_at = None
    membership.save()
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=('accepted_at',))
    from .mail import cancel_pending

    cancel_pending(invitation)
    audit(organization, actor, 'accepted', membership.pk, role=membership.role)
    return membership


@transaction.atomic
def change_member(slug, *, actor, member_id=None, action='revoke', leaving=False):
    organization = locked_organization(slug, actor, admin=not leaving)
    query = OrganizationMembership.objects.select_for_update().filter(
        organization=organization, is_active=True
    )
    member = (
        get_object_or_404(query, user=actor) if leaving else get_object_or_404(query, pk=member_id)
    )
    if action not in {'promote', 'demote', 'revoke'}:
        raise ValidationError('Acción inválida.')
    if member.role == 'admin' and action in {'demote', 'revoke'}:
        if (
            not OrganizationMembership.objects.filter(
                organization=organization, is_active=True, user__is_active=True, role='admin'
            )
            .exclude(pk=member.pk)
            .exists()
        ):
            raise ValidationError(
                'Transfiere la responsabilidad antes de retirar al último administrador.'
            )
    previous = member.role
    if action == 'revoke':
        member.is_active = False
        member.revoked_at = timezone.now()
    else:
        member.role = 'admin' if action == 'promote' else 'editor'
    member.save()
    audit(
        organization,
        actor,
        'left' if leaving else action,
        member.pk,
        previous_role=previous,
        role=member.role,
    )
    return member


@transaction.atomic
def revoke_invitation(slug, *, actor, invitation_id):
    organization = locked_organization(slug, actor)
    invitation = get_object_or_404(
        OrganizationInvitation.objects.select_for_update(),
        pk=invitation_id,
        organization=organization,
    )
    invitation.revoked_at = timezone.now()
    invitation.save(update_fields=('revoked_at',))
    from .mail import cancel_pending

    cancel_pending(invitation)
    audit(organization, actor, 'invitation_revoked', invitation.pk)

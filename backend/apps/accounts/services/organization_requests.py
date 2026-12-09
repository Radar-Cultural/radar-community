"""Private intake; human review grants only initial team access, never event publication."""

import hashlib
import unicodedata
from datetime import timedelta
from urllib.parse import parse_qsl, urlsplit

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from apps.accounts.models import (
    OrganizationAudit,
    OrganizationMembership,
    OrganizationProfile,
    OrganizationRequest,
    OrganizationRequestDecision,
    User,
)
from apps.accounts.services.account_security import credential_fingerprint, email_fingerprint
from apps.events.models import lock_event_writes
from apps.proposals.validation import plain_text, public_url


class RequestConflict(Exception):
    pass


class RequestQuota(Exception):
    pass


def available():
    legal = settings.DEBUG or all(
        (
            settings.LEGAL_CONTROLLER_NAME,
            settings.LEGAL_CONTROLLER_ADDRESS,
            settings.LEGAL_CONTACT_EMAIL,
        )
    )
    return bool(
        settings.ORGANIZATION_REQUESTS_ENABLED
        and settings.COMMUNITY_CONTRIBUTIONS_ENABLED
        and legal
    )


def _actor(actor, *, writing=False):
    if not actor.is_authenticated or not actor.is_active:
        raise PermissionDenied('Se requiere una cuenta activa.')
    actor = get_object_or_404(
        User.objects.select_for_update(no_key=True), pk=actor.pk, is_active=True
    )
    if writing and (
        not available() or actor.account_type != User.ACCOUNT_PERSON or not actor.is_organizer
    ):
        raise PermissionDenied(
            'Activa el perfil difusor y comprueba la disponibilidad de solicitudes.'
        )
    return actor


def _own(actor, pk):
    return get_object_or_404(
        OrganizationRequest.objects.select_for_update(),
        pk=pk,
        requester=actor,
        state__in=(*OrganizationRequest.ACTIVE_STATES, *OrganizationRequest.TERMINAL_STATES),
    )


def _optional_text(value, field, maximum):
    if isinstance(value, str) and not value.strip():
        return ''
    return plain_text(value, field=field, maximum=maximum)


def public_link(value):
    value = public_url(value)
    parsed = urlsplit(value)
    fields = (*parse_qsl(parsed.query), *parse_qsl(parsed.fragment))
    if any(
        key.casefold()
        in {
            'token',
            'access_token',
            'api_key',
            'signature',
            'password',
            'secret',
            'authorization',
            'auth_token',
            'reset',
            'verify',
        }
        for key, _ in fields
    ):
        raise ValidationError('Usa fuentes públicas sin credenciales o enlaces privados.')
    return value


def links(values):
    if not isinstance(values, list) or len(values) > 5:
        raise ValidationError({'evidence_urls': 'Incluye como máximo cinco fuentes públicas.'})
    result = []
    for value in values:
        try:
            value = public_link(value)
        except ValidationError as error:
            raise ValidationError({'evidence_urls': error.messages}) from error
        result.append(value)
    if len(set(result)) != len(result):
        raise ValidationError({'evidence_urls': 'No repitas fuentes.'})
    return result


def _content(item, fields):
    if item.kind == 'claim' and set(fields) & {'name', 'description', 'website'}:
        raise ValidationError('La identidad reclamada no se edita desde esta solicitud.')
    for key, maximum in (('name', 255), ('description', 5000), ('affiliation', 2000)):
        if key in fields:
            setattr(item, key, _optional_text(fields[key], key, maximum))
    if 'website' in fields:
        try:
            item.website = public_link(fields['website']) if fields['website'] else ''
        except ValidationError as error:
            raise ValidationError({'website': error.messages}) from error
        if len(item.website) > 200:
            raise ValidationError({'website': 'El sitio puede tener hasta 200 caracteres.'})
    if 'evidence_urls' in fields:
        item.evidence_urls = links(fields['evidence_urls'])
    identity = (
        str(item.organization_id)
        if item.kind == 'claim'
        else ' '.join(unicodedata.normalize('NFKC', item.name).casefold().split())
    )
    item.fingerprint = hashlib.sha256(f'{item.kind}:{identity}'.encode()).hexdigest()


def _save(item):
    if (
        OrganizationRequest.objects.filter(
            requester_id=item.requester_id,
            fingerprint=item.fingerprint,
            state__in=OrganizationRequest.ACTIVE_STATES,
        )
        .exclude(pk=item.pk)
        .exists()
    ):
        raise RequestConflict('Ya tienes una solicitud activa para esta identidad.')
    try:
        with transaction.atomic():
            item.full_clean()
            item.save()
    except IntegrityError as error:
        raise RequestConflict('Ya tienes una solicitud activa para esta identidad.') from error


@transaction.atomic
def create(actor, fields):
    actor = _actor(actor, writing=True)
    query = OrganizationRequest.objects.filter(requester=actor)
    if (
        query.filter(state__in=OrganizationRequest.ACTIVE_STATES).count() >= 20
        or query.filter(created_at__gte=timezone.now() - timedelta(hours=1)).count() >= 10
    ):
        raise RequestQuota('Alcanzaste el límite de solicitudes. Retoma las que ya tienes.')
    kind = fields.get('kind')
    if kind not in dict(OrganizationRequest.KIND_CHOICES):
        raise ValidationError({'kind': 'Selecciona alta o acceso inicial.'})
    item = OrganizationRequest(requester=actor, kind=kind)
    if kind == 'claim':
        item.organization = get_object_or_404(
            OrganizationProfile, pk=fields.get('organization_id'), is_verified=True
        )
        item.name = item.organization.official_name
        if OrganizationMembership.objects.filter(
            organization=item.organization, user=actor, is_active=True
        ).exists():
            raise ValidationError('Ya tienes acceso a este equipo.')
    elif fields.get('organization_id') is not None:
        raise ValidationError('El alta no debe indicar una organización existente.')
    _content(item, {k: v for k, v in fields.items() if k not in {'kind', 'organization_id'}})
    _save(item)
    return item


@transaction.atomic
def update(actor, pk, fields):
    actor = _actor(actor, writing=True)
    item = _own(actor, pk)
    if item.state != 'draft':
        raise ValidationError(
            'Sólo se edita un borrador. Retira el envío y prepara otra solicitud.'
        )
    _content(item, fields)
    _save(item)
    return item


@transaction.atomic
def submit(actor, pk, *, confirms_accuracy, confirms_authority):
    actor = _actor(actor, writing=True)
    item = _own(actor, pk)
    if item.state != 'draft':
        raise ValidationError('Sólo se envía un borrador.')
    if confirms_accuracy is not True or confirms_authority is not True:
        raise ValidationError(
            'Confirma la exactitud y tu autorización para representar a la organización.'
        )
    if len(item.name) < 2 or len(item.affiliation) < 20 or not item.evidence_urls:
        raise ValidationError(
            'Completa nombre, vínculo con la organización y al menos una fuente pública.'
        )
    if (
        item.kind == 'claim'
        and not OrganizationProfile.objects.filter(
            pk=item.organization_id, is_verified=True
        ).exists()
    ):
        raise ValidationError('La identidad pública ya no está disponible.')
    now = timezone.now()
    if (
        OrganizationRequest.objects.filter(
            requester=actor, submitted_at__gte=now - timedelta(hours=24)
        ).count()
        >= 5
    ):
        raise RequestQuota('Puedes enviar hasta cinco solicitudes en 24 horas.')
    item.state = 'submitted'
    item.submitted_at = item.accuracy_accepted_at = item.authority_accepted_at = now
    item.expires_at = now + timedelta(days=90)
    item.terms_version = settings.PUBLICATION_TERMS_VERSION
    item.privacy_version = settings.PRIVACY_NOTICE_VERSION
    item.email_stamp = email_fingerprint(actor.email)
    item.credential_stamp = credential_fingerprint(actor)
    _save(item)
    return item


@transaction.atomic
def withdraw(actor, pk):
    actor = _actor(actor)
    item = _own(actor, pk)
    if item.state == 'withdrawn':
        return
    if item.state not in OrganizationRequest.ACTIVE_STATES:
        raise ValidationError('Esta solicitud ya terminó. Gestiona los accesos desde el equipo.')
    item.state = 'withdrawn'
    item.closed_at = timezone.now()
    item.save(update_fields=['state', 'closed_at', 'updated_at'])


def can_review(actor):
    return bool(
        actor.is_authenticated
        and actor.is_active
        and actor.is_staff
        and actor.has_perm('accounts.review_organizationrequest')
    )


@transaction.atomic
def decide(
    pk,
    *,
    actor,
    decision,
    feedback,
    method='',
    internal_note='',
    sources=None,
    confirms_identity=False,
    confirms_authority=False,
):
    if not can_review(actor):
        raise PermissionDenied('No tienes permiso para revisar solicitudes de organización.')
    feedback = plain_text(feedback, maximum=1000, field='feedback')
    if len(feedback) < 10 or decision not in ('approved', 'rejected'):
        raise ValidationError(
            'Selecciona una decisión y escribe una respuesta de al menos diez caracteres.'
        )
    snapshot = get_object_or_404(
        OrganizationRequest.objects.values('requester_id', 'organization_id', 'kind'), pk=pk
    )
    if snapshot['requester_id'] == actor.pk:
        raise PermissionDenied('No revises tu propia solicitud.')
    if not snapshot['requester_id']:
        raise ValidationError('La cuenta solicitante ya no está disponible.')
    owner = get_object_or_404(
        User.objects.select_for_update(no_key=True), pk=snapshot['requester_id']
    )
    lock_event_writes()
    organization = (
        OrganizationProfile.objects.select_for_update()
        .filter(pk=snapshot['organization_id'])
        .first()
        if snapshot['organization_id']
        else None
    )
    item = get_object_or_404(OrganizationRequest.objects.select_for_update(), pk=pk)
    if (
        any(getattr(item, key) != value for key, value in snapshot.items())
        or item.state != 'submitted'
    ):
        raise ValidationError('La solicitud cambió o ya tiene una decisión. Recarga la página.')
    if item.expires_at is None or item.expires_at <= timezone.now():
        raise ValidationError('La solicitud caducó; debe prepararse un envío nuevo.')
    if decision == 'approved':
        permissions = ['accounts.verify_organization', 'accounts.add_organizationmembership']
        if item.kind == 'create':
            permissions.append('accounts.add_organizationprofile')
        if not available() or not actor.has_perms(permissions):
            raise PermissionDenied(
                'La aprobación requiere recepción activa y permisos de identidad y membresía.'
            )
        if (
            not owner.is_active
            or owner.account_type != User.ACCOUNT_PERSON
            or not owner.is_organizer
            or not constant_time_compare(item.email_stamp, email_fingerprint(owner.email))
            or not constant_time_compare(item.credential_stamp, credential_fingerprint(owner))
        ):
            raise ValidationError(
                'La cuenta o su credencial cambiaron. Solicita un envío nuevo antes de aprobar.'
            )
        if confirms_identity is not True or confirms_authority is not True:
            raise ValidationError('Comprueba control de cuenta y representación antes de aprobar.')
        if method not in {'public_sources', 'direct_confirmation'}:
            raise ValidationError('Indica el método de verificación humana.')
        internal_note = plain_text(internal_note, maximum=2000, field='internal_note')
        sources = links(sources or [])
        if len(internal_note) < 20 or not sources:
            raise ValidationError('Documenta la comprobación humana y sus fuentes públicas.')
        if item.kind == 'create':
            if OrganizationProfile.objects.filter(official_name__iexact=item.name).exists():
                raise RequestConflict(
                    'La identidad ya existe. No crees un duplicado; revisa el acceso inicial.'
                )
            organization = OrganizationProfile(
                official_name=item.name,
                description=item.description,
                website=item.website,
                contact_email=owner.email,
                is_verified=True,
                verified_by=actor,
                verified_at=timezone.now(),
            )
            organization.full_clean()
            organization.save()
            item.organization = organization
        elif organization is None or not organization.is_verified:
            raise ValidationError('La organización ya no está verificada o disponible.')
        if (
            organization.user_id
            or OrganizationMembership.objects.filter(organization=organization).exists()
        ):
            raise RequestConflict(
                'La organización ya tiene historial de equipo. '
                'Usa invitaciones o revisión de accesos.'
            )
        membership = OrganizationMembership(organization=organization, user=owner, role='admin')
        membership.full_clean()
        membership.save()
        OrganizationAudit.objects.create(
            organization=organization,
            actor=actor,
            action='organization_request_approved',
            subject_id=membership.pk,
            details={'request_id': str(item.pk), 'kind': item.kind, 'method': method},
        )
    else:
        internal_note = _optional_text(internal_note, 'internal_note', 2000)
        sources = links(sources or [])
        method = ''
    OrganizationRequestDecision.objects.create(
        request=item,
        reviewer=actor,
        decision=decision,
        feedback=feedback,
        method=method,
        internal_note=internal_note,
        sources=sources,
    )
    item.state = decision
    item.closed_at = timezone.now()
    item.save(update_fields=['organization', 'state', 'closed_at', 'updated_at'])
    return item

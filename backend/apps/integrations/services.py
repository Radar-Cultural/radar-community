import hashlib
import ipaddress
import json
import re
import secrets
from datetime import timedelta
from types import SimpleNamespace
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from rest_framework.exceptions import APIException

from apps.accounts.models import OrganizationProfile
from apps.accounts.services.teams import has_membership, locked_organization
from apps.api.contribution_views import _save_draft
from apps.events.models import (
    Event,
    EventPublicationDecision,
    PublicationAcceptance,
    lock_event_writes,
)
from apps.events.services.publication import authorize_publication_transition

from .inputs import SiteEventDraftInput
from .models import (
    EventBinding,
    EventProposal,
    ExchangeLog,
    SiteChange,
    SiteCredential,
    SiteIntegration,
)

SCOPES = frozenset({'events:propose', 'events:sync'})
CURSOR_SALT = 'radar.site-changes.v1'


class Conflict(APIException):
    status_code = 409
    default_detail = (
        'La revisión o el contenido están en conflicto. Sincroniza antes de reintentar.'
    )


class QuotaExceeded(APIException):
    status_code = 429
    default_detail = 'Se alcanzó la cuota de esta integración.'


def enabled():
    return bool(getattr(settings, 'SITE_INTEGRATIONS_ENABLED', False))


def require_enabled():
    if not enabled():
        raise PermissionDenied('La recepción de sitios aún no está habilitada.')


def public_domain(value):
    if not isinstance(value, str) or len(value) > 253:
        raise ValidationError('Indica un nombre DNS público válido.')
    value = value.strip().rstrip('.').lower()
    try:
        value = value.encode('idna').decode('ascii')
        ipaddress.ip_address(value)
    except ValueError:
        pass
    except UnicodeError as error:
        raise ValidationError('Dominio inválido.') from error
    else:
        raise ValidationError('No se permiten direcciones IP.')
    labels = value.split('.')
    if (
        len(labels) < 2
        or value.endswith(('.local', '.localhost', '.internal', '.invalid', '.test', '.example'))
        or labels[-1].isdigit()
        or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label) for label in labels)
    ):
        raise ValidationError('Usa un dominio público sin puerto, ruta ni credenciales.')
    return value


def public_url(value, *, domain=None):
    if not isinstance(value, str) or any(ord(character) < 32 for character in value):
        raise ValidationError('URL pública inválida.')
    try:
        parts = urlsplit(value)
        invalid = (
            parts.scheme != 'https'
            or parts.username
            or parts.password
            or parts.port not in (None, 443)
        )
    except ValueError as error:
        raise ValidationError('URL pública inválida.') from error
    if invalid:
        raise ValidationError('Los enlaces del sitio requieren HTTPS público sin credenciales.')
    host = public_domain(parts.hostname or '')
    if domain and host != domain:
        raise ValidationError('La fuente debe pertenecer exactamente al dominio verificado.')
    return value


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def dns_proves_control(integration):
    query = urlencode({'name': '_radar-verification.' + integration.domain, 'type': 'TXT'})
    request = Request(
        'https://cloudflare-dns.com/dns-query?' + query,
        headers={
            'Accept': 'application/dns-json',
            'User-Agent': 'RadarCulturalDomainVerification/1.0',
        },
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=4) as response:
            raw = response.read(65_537)
        if len(raw) > 65_536:
            return False
        data = json.loads(raw)
        if (
            not isinstance(data, dict)
            or type(data.get('Status')) is not int
            or not isinstance(data.get('Answer', []), list)
        ):
            return False
        expected_name = '_radar-verification.' + integration.domain
        expected_value = 'radar-verification=' + integration.challenge
        return data.get('Status') == 0 and any(
            isinstance(answer, dict)
            and answer.get('type') == 16
            and str(answer.get('name', '')).rstrip('.').lower() == expected_name
            and constant_time_compare(str(answer.get('data', '')).strip('"'), expected_value)
            for answer in data.get('Answer', [])
        )
    except (URLError, OSError, ValueError, TypeError):
        return False


def domain_current(integration):
    return bool(
        integration.verified_at and integration.verified_at > timezone.now() - timedelta(days=30)
    )


def record(integration, operation, result, origin_id='', *, actor=None, credential=None):
    now = timezone.now()
    SiteIntegration.objects.filter(pk=integration.pk).update(
        last_exchange_at=now, last_result=result
    )
    ExchangeLog.objects.create(
        integration=integration,
        operation=operation,
        result=result,
        origin_id=origin_id,
        actor=actor or (credential.issued_by if credential else None),
        credential=credential,
    )


@transaction.atomic
def create(slug, actor, name, domain):
    require_enabled()
    organization = locked_organization(slug, actor, require_verified=True)
    domain = public_domain(domain)
    if SiteIntegration.objects.filter(organization=organization).count() >= 10:
        raise QuotaExceeded()
    if SiteIntegration.objects.filter(organization=organization, domain=domain).exists():
        raise ValidationError('Ya existe una conexión para ese dominio.')
    integration = SiteIntegration.objects.create(
        organization=organization,
        created_by=actor,
        name=name,
        domain=domain,
        challenge=secrets.token_urlsafe(32),
    )
    record(integration, 'created', 'domain_pending', actor=actor)
    return integration


def managed(slug, integration_id, actor, *, verified=False):
    organization = locked_organization(slug, actor, require_verified=verified)
    return get_object_or_404(
        SiteIntegration.objects.select_for_update().select_related('organization'),
        pk=integration_id,
        organization=organization,
    )


def verify(slug, integration_id, actor):
    require_enabled()
    with transaction.atomic():
        integration = managed(slug, integration_id, actor, verified=True)
        if integration.revoked_at:
            raise PermissionDenied('La conexión está revocada.')
    if not dns_proves_control(integration):
        record(integration, 'verify', 'dns_not_verified', actor=actor)
        raise ValidationError('No se encontró el TXT esperado en el DNS público.')
    with transaction.atomic():
        integration = managed(slug, integration_id, actor, verified=True)
        if integration.revoked_at:
            raise PermissionDenied('La conexión se revocó durante la verificación.')
        integration.verified_at = timezone.now()
        integration.save(update_fields=('verified_at',))
        record(integration, 'verify', 'domain_verified', actor=actor)
    return integration


@transaction.atomic
def revoke(slug, integration_id, actor):
    integration = managed(slug, integration_id, actor)
    integration.revoked_at = integration.revoked_at or timezone.now()
    integration.save(update_fields=('revoked_at',))
    integration.credentials.filter(revoked_at__isnull=True).update(revoked_at=timezone.now())
    record(integration, 'revoked', 'revoked', actor=actor)


def credential_allowed(credential):
    integration = credential.integration
    return bool(
        enabled()
        and not credential.revoked_at
        and credential.expires_at > timezone.now()
        and not integration.revoked_at
        and integration.organization.is_verified
        and domain_current(integration)
        and credential.issued_by_id
        and credential.issued_by.is_active
        and has_membership(credential.issued_by, integration.organization, admin=True)
    )


@transaction.atomic
def issue(slug, integration_id, actor, scopes, expires_in_days=30, rotate_id=None):
    require_enabled()
    integration = managed(slug, integration_id, actor, verified=True)
    if integration.revoked_at or not domain_current(integration):
        raise PermissionDenied('Verifica de nuevo el dominio de una conexión vigente.')
    if not scopes or len(scopes) != len(set(scopes)) or not set(scopes) <= SCOPES:
        raise ValidationError('Ámbitos de cliente inválidos.')
    if not 1 <= expires_in_days <= 90:
        raise ValidationError('La credencial debe vencer entre uno y 90 días.')
    if rotate_id:
        previous = get_object_or_404(integration.credentials.select_for_update(), pk=rotate_id)
        if previous.revoked_at:
            raise PermissionDenied('La credencial ya está revocada.')
        previous.revoked_at = timezone.now()
        previous.save(update_fields=('revoked_at',))
    if (
        integration.credentials.filter(
            revoked_at__isnull=True, expires_at__gt=timezone.now()
        ).count()
        >= 5
    ):
        raise QuotaExceeded()
    credential = SiteCredential(
        integration=integration,
        issued_by=actor,
        scopes=sorted(scopes),
        expires_at=timezone.now() + timedelta(days=expires_in_days),
    )
    token = 'rcs_' + credential.pk.hex + '_' + secrets.token_urlsafe(32)
    credential.token_hash = hashlib.sha256(token.encode()).hexdigest()
    credential.save()
    record(
        integration,
        'rotated' if rotate_id else 'issued',
        'credential_issued',
        actor=actor,
        credential=credential,
    )
    return credential, token


@transaction.atomic
def revoke_credential(slug, integration_id, credential_id, actor):
    integration = managed(slug, integration_id, actor)
    credential = get_object_or_404(integration.credentials.select_for_update(), pk=credential_id)
    credential.revoked_at = credential.revoked_at or timezone.now()
    credential.save(update_fields=('revoked_at',))
    record(integration, 'credential_revoked', 'revoked', actor=actor, credential=credential)


def validated_event(payload, credential):
    if not isinstance(payload, dict):
        raise ValidationError('La propuesta requiere un objeto event.')
    if set(payload) - set(SiteEventDraftInput().fields):
        raise ValidationError('El evento contiene campos no admitidos.')
    integration = credential.integration
    if payload.get('publisher_id') not in (None, str(integration.organization_id)):
        raise PermissionDenied('No puedes proponer en otra organización.')
    values = dict(payload, publisher_id=str(integration.organization_id))
    serializer = SiteEventDraftInput(
        data=values, context={'request': SimpleNamespace(user=credential.issued_by)}
    )
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    if (
        data.get('parent_id')
        and not Event.objects.filter(
            pk=data['parent_id'], publisher_id=integration.organization_id
        ).exists()
    ):
        raise PermissionDenied('La agrupación debe pertenecer a la organización de esta conexión.')
    if (
        data.get('organizer_id')
        and data.get('contribution_role', Event.CONTRIBUTION_ORGANIZER)
        == Event.CONTRIBUTION_ORGANIZER
        and data['organizer_id'] != integration.organization_id
    ):
        raise PermissionDenied('La credencial sólo representa a su propia organización.')
    public_url(data['source_url'], domain=integration.domain)
    if data.get('online_url'):
        public_url(data['online_url'])
    if not data.get('organizer_id') and not data.get('external_organizer_name', '').strip():
        raise ValidationError('Identifica al organizador real de la fuente.')
    if data.get('admission_type', Event.ADMISSION_FREE) == Event.ADMISSION_PAID:
        for offer in data.get('admission_options', []):
            if not isinstance(offer, dict):
                raise ValidationError('Tarifa inválida.')
            public_url(str(offer.get('url', '')))
    # Model validation protects structured fields before accepting any persistent proposal.
    temporary = Event(
        created_by=credential.issued_by, description_license=Event.DESCRIPTION_PERMISSION
    )
    for key, value in data.items():
        if key not in {'place', 'category_ids'}:
            setattr(temporary, key, value)
    if data.get('place'):
        from apps.catalog.models import Place

        temporary.place = Place(**data['place'])
    temporary.full_clean(exclude=('place',))
    return json.loads(json.dumps(data, cls=DjangoJSONEncoder))


@transaction.atomic
def propose(credential, *, origin_id, revision, action, base_radar_revision=0, event=None):
    require_enabled()
    if (
        not isinstance(origin_id, str)
        or not re.fullmatch(r'[A-Za-z0-9._:-]{1,200}', origin_id)
        or origin_id in {'.', '..'}
        or type(revision) is not int
        or not 1 <= revision <= 2_147_483_647
        or type(base_radar_revision) is not int
        or not 0 <= base_radar_revision <= 9_223_372_036_854_775_807
        or action not in {'upsert', 'withdraw'}
    ):
        raise ValidationError('Identificador o revisión de origen inválidos.')
    # Match the catalog lock order: global event graph -> organization -> integration -> binding.
    lock_event_writes()
    OrganizationProfile.objects.select_for_update().get(pk=credential.integration.organization_id)
    integration = (
        SiteIntegration.objects.select_for_update()
        .select_related('organization')
        .get(pk=credential.integration_id)
    )
    credential = SiteCredential.objects.select_related('issued_by').get(pk=credential.pk)
    credential.integration = integration
    if not credential_allowed(credential) or 'events:propose' not in credential.scopes:
        raise PermissionDenied('Credencial sin permiso vigente para proponer.')
    # Hash the received JSON object, not mutable catalog validation results. A later
    # category withdrawal must not turn an identical retry into a new failed submission.
    payload = event if action == 'upsert' else {}
    encoded = json.dumps(
        {'action': action, 'event': payload, 'base_radar_revision': base_radar_revision},
        sort_keys=True,
        separators=(',', ':'),
    )
    digest = hashlib.sha256(encoded.encode()).hexdigest()
    binding = (
        EventBinding.objects.select_for_update()
        .filter(integration=integration, origin_id=origin_id)
        .first()
    )
    if binding:
        existing = binding.proposals.filter(revision=revision).first()
        if existing:
            if not constant_time_compare(existing.payload_hash, digest):
                raise Conflict()
            record(integration, 'proposal', 'idempotent', origin_id, credential=credential)
            return binding, False
        if revision <= binding.source_revision or base_radar_revision != binding.radar_revision:
            raise Conflict()
        if binding.proposals.filter(state='pending_review').exists():
            raise Conflict('La propuesta anterior aún espera una decisión editorial.')
    else:
        if action != 'upsert' or base_radar_revision != 0:
            raise Conflict('Primero envía una propuesta de creación con base cero.')
        if integration.bindings.count() >= 10_000:
            raise QuotaExceeded()
        binding = EventBinding.objects.create(integration=integration, origin_id=origin_id)
    if (
        EventProposal.objects.filter(
            binding__integration=integration, created_at__gte=timezone.now() - timedelta(days=1)
        ).count()
        >= 100
    ):
        raise QuotaExceeded()
    if action == 'upsert':
        validated_event(payload, credential)
    EventProposal.objects.create(
        binding=binding,
        credential=credential,
        revision=revision,
        base_radar_revision=base_radar_revision,
        action=action,
        payload=payload,
        payload_hash=digest,
        terms_version=settings.PUBLICATION_TERMS_VERSION,
        conduct_version=settings.PUBLICATION_CONDUCT_VERSION,
        confirms_accuracy=True,
        confirms_rights=True,
    )
    binding.source_revision = revision
    binding.save(update_fields=('source_revision',))
    SiteChange.objects.create(binding=binding)
    record(integration, 'proposal', 'pending_review', origin_id, credential=credential)
    return binding, True


@transaction.atomic
def review(proposal_id, *, actor, accept, note):
    if not actor.is_active or not actor.has_perm('integrations.review_eventproposal'):
        raise PermissionDenied('Se requiere permiso editorial de integración.')
    if len(note.strip()) < 10:
        raise ValidationError('Documenta la revisión con al menos diez caracteres.')
    initial = get_object_or_404(
        EventProposal.objects.select_related('binding__integration'), pk=proposal_id
    )
    lock_event_writes()
    OrganizationProfile.objects.select_for_update().get(
        pk=initial.binding.integration.organization_id
    )
    binding = (
        EventBinding.objects.select_for_update()
        .select_related('integration__organization')
        .get(pk=initial.binding_id)
    )
    proposal = (
        EventProposal.objects.select_for_update()
        .select_related('credential__issued_by')
        .get(pk=proposal_id)
    )
    if proposal.state != 'pending_review':
        raise Conflict('La propuesta ya tiene una decisión.')
    if accept:
        if not actor.has_perm('events.publish_event') or not actor.has_perm('events.review_event'):
            raise PermissionDenied('Aceptar requiere permiso de revisión y publicación de eventos.')
        if binding.integration.revoked_at or not binding.integration.organization.is_verified:
            raise PermissionDenied('La organización o conexión ya no está autorizada.')
        if proposal.base_radar_revision != binding.radar_revision:
            raise Conflict(
                'El catálogo cambió desde la propuesta. Rechaza y solicita una nueva revisión.'
            )
        event = (
            Event.objects.select_for_update().filter(pk=binding.event_id).first()
            if binding.event_id
            else None
        )
        if event and event.visibility_status != Event.VISIBILITY_PUBLIC:
            raise PermissionDenied('No se puede sobrescribir una retirada de moderación.')
        if proposal.action == 'withdraw':
            if event:
                previous = event.publication_status
                if previous != Event.PUBLICATION_ARCHIVED:
                    authorize_publication_transition(
                        previous_status=previous, new_status=Event.PUBLICATION_ARCHIVED, actor=actor
                    )
                    event.publication_status = Event.PUBLICATION_ARCHIVED
                    event.save(update_fields=('publication_status', 'updated_at'))
                    EventPublicationDecision.objects.create(
                        event=event,
                        actor=actor,
                        previous_status=previous,
                        new_status=Event.PUBLICATION_ARCHIVED,
                    )
        else:
            proposal.credential.integration = binding.integration
            data = validated_event(proposal.payload, proposal.credential)
            serializer = SiteEventDraftInput(
                data=data, context={'request': SimpleNamespace(user=proposal.credential.issued_by)}
            )
            serializer.is_valid(raise_exception=True)
            if event is None:
                event = Event(
                    created_by=proposal.credential.issued_by,
                    description_license=Event.DESCRIPTION_PERMISSION,
                )
                if binding.canonical_id:
                    event.pk = binding.canonical_id
            # Keep readers on the old committed version until this atomic review finishes.
            previous = event.publication_status
            if (
                event.pk
                and Event.objects.filter(pk=event.pk).exists()
                and previous == Event.PUBLICATION_PUBLISHED
            ):
                event.publication_status = Event.PUBLICATION_REVIEW
                event.save(update_fields=('publication_status', 'updated_at'))
                EventPublicationDecision.objects.create(
                    event=event,
                    actor=actor,
                    previous_status=previous,
                    new_status=Event.PUBLICATION_REVIEW,
                )
            if event.publication_status == Event.PUBLICATION_ARCHIVED:
                event.publication_status = Event.PUBLICATION_DRAFT
                event.save(update_fields=('publication_status', 'updated_at'))
                EventPublicationDecision.objects.create(
                    event=event,
                    actor=actor,
                    previous_status=Event.PUBLICATION_ARCHIVED,
                    new_status=Event.PUBLICATION_DRAFT,
                )
            event.event_status = serializer.validated_data.get('event_status', event.event_status)
            _save_draft(event, serializer.validated_data)
            PublicationAcceptance.objects.create(
                event=event,
                accepted_by=proposal.credential.issued_by,
                terms_version=proposal.terms_version,
                conduct_version=proposal.conduct_version,
                description_license=event.description_license,
                confirms_accuracy=proposal.confirms_accuracy,
                confirms_rights=proposal.confirms_rights,
            )
            binding.event = event
            binding.canonical_id = event.pk
            binding.save(update_fields=('event', 'canonical_id'))
            for target in (Event.PUBLICATION_REVIEW, Event.PUBLICATION_PUBLISHED):
                previous = event.publication_status
                if previous != target:
                    authorize_publication_transition(
                        previous_status=previous, new_status=target, actor=actor
                    )
                    event.publication_status = target
                    if target == Event.PUBLICATION_PUBLISHED:
                        event.published_by = actor
                    event.full_clean()
                    event.save()
                    EventPublicationDecision.objects.create(
                        event=event, actor=actor, previous_status=previous, new_status=target
                    )
            if event.place and not event.place.is_active:
                event.place.is_active = True
                event.place.save(update_fields=('is_active', 'updated_at'))
        binding.refresh_from_db()
        proposal.state = 'accepted'
    else:
        proposal.state = 'rejected'
    proposal.reviewed_by = actor
    proposal.reviewed_at = timezone.now()
    proposal.review_note = note.strip()
    proposal.save(update_fields=('state', 'reviewed_by', 'reviewed_at', 'review_note'))
    SiteChange.objects.create(binding=binding)
    record(binding.integration, 'review', proposal.state, binding.origin_id, actor=actor)
    return proposal


def changes(integration, cursor, page_size, *, credential=None):
    maximum = (
        SiteChange.objects.filter(binding__integration=integration).aggregate(maximum=Max('pk'))[
            'maximum'
        ]
        or 0
    )
    if cursor:
        try:
            state = signing.loads(cursor, salt=CURSOR_SALT)
            if (
                state['integration'] != str(integration.pk)
                or type(state['after']) is not int
                or type(state['upper']) is not int
            ):
                raise ValueError()
            after, upper = state['after'], state['upper']
            if after < 0 or upper < after:
                raise ValueError()
            if after == upper:
                upper = maximum
        except (signing.BadSignature, KeyError, TypeError, ValueError) as error:
            raise ValidationError('Cursor de integración inválido.') from error
    else:
        after, upper = 0, maximum
    rows = list(
        SiteChange.objects.filter(binding__integration=integration, pk__gt=after, pk__lte=upper)
        .select_related('binding')
        .order_by('pk')[: page_size + 1]
    )
    has_more = len(rows) > page_size
    page = rows[:page_size]
    position = page[-1].pk if has_more else upper
    next_cursor = signing.dumps(
        {'integration': str(integration.pk), 'after': position, 'upper': upper},
        salt=CURSOR_SALT,
        compress=True,
    )
    record(integration, 'sync', 'ok', credential=credential)
    return page, next_cursor, has_more

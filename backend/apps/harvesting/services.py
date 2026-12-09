"""Editorial ingestion; all mutations use the catalog lock before source/record/event."""

import copy
import json
from datetime import UTC, timedelta
from decimal import Decimal
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import validate_slug
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.accounts.models import OrganizationProfile
from apps.catalog.models import Place
from apps.events.models import (
    Event,
    EventPublicationDecision,
    EventScheduleItem,
    PublicationAcceptance,
    lock_event_writes,
)
from apps.events.services.publication import authorize_publication_transition
from apps.events.validators import validate_iana_time_zone
from apps.proposals.validation import plain_text

from .documents import FORMATS, digest, document_items
from .models import Record, Revision, Run, Source
from .normalization import normalize, public_url, validate_rights


class HarvestConflict(ValidationError):
    pass


def authorize(actor, permission):
    current = get_user_model().objects.filter(pk=actor.pk).first() if actor else None
    if (
        not current
        or not current.is_active
        or not current.is_staff
        or not current.has_perm(permission)
    ):
        raise PermissionDenied('Se requiere personal editorial activo con permiso explícito.')
    return current


def require_enabled():
    if not getattr(settings, 'HARVESTING_ENABLED', False):
        raise PermissionDenied('La recopilación editorial está deshabilitada.')


@transaction.atomic
def configure_source(
    *,
    actor,
    slug,
    name,
    base_url,
    formats,
    rights,
    authorization,
    time_zone='',
    active=True,
    apply=False,
    publisher=None,
):
    actor = authorize(actor, 'harvesting.configure_source')
    validate_slug(slug)
    if len(slug) > 80 or not slug:
        raise ValidationError('Usa un slug de hasta ochenta caracteres.')
    name = plain_text(name, maximum=160, field='name')
    base_url = public_url(base_url)
    parsed = urlsplit(base_url)
    if (
        parsed.scheme != 'https'
        or parsed.query
        or parsed.fragment
        or parsed.port not in (None, 443)
    ):
        raise ValidationError('El origen debe ser HTTPS, sin query ni fragmento.')
    if not isinstance(formats, list) or not formats or set(formats) - FORMATS:
        raise ValidationError('Selecciona formatos locales documentados.')
    formats = sorted(set(formats))
    rights = validate_rights(rights)
    authorization = plain_text(authorization, maximum=2000, field='authorization')
    if len(authorization) < 20:
        raise ValidationError(
            'Documenta la autorización de la fuente con al menos veinte caracteres.'
        )
    if time_zone:
        validate_iana_time_zone(time_zone)
    if type(active) is not bool:
        raise ValidationError('active debe ser booleano.')
    lock_event_writes()
    actor = authorize(actor, 'harvesting.configure_source')
    if publisher is not None:
        publisher = OrganizationProfile.objects.select_for_update().get(pk=publisher.pk)
    if publisher is not None and (
        not publisher.is_verified or not actor.has_perm('accounts.verify_organization')
    ):
        raise PermissionDenied(
            'La publicadora requiere organización verificada y permiso editorial.'
        )
    source = Source.objects.select_for_update().filter(slug=slug).first()
    if source and source.base_url != base_url and source.records.exists():
        raise HarvestConflict('No cambies el origen de una fuente que ya tiene registros.')
    if source is None:
        source = Source(slug=slug)
    else:
        source.configuration_version += 1
    source.name, source.base_url, source.allowed_formats = name, base_url, formats
    source.rights, source.authorization, source.time_zone = rights, authorization, time_zone
    source.is_active, source.configured_by = active, actor
    if publisher is not None:
        source.publisher = publisher
    source.full_clean()
    if apply:
        source.save()
    return source


def event_snapshot(event):
    if not event:
        return ''
    values = {field.attname: getattr(event, field.attname) for field in Event._meta.fields}
    for field in ('categories', 'audiences', 'performers'):
        values[field] = sorted(str(pk) for pk in getattr(event, field).values_list('pk', flat=True))
    if event.place_id:
        values['place_content'] = {
            field.attname: getattr(event.place, field.attname) for field in Place._meta.fields
        }
    values['schedule'] = list(event.schedule_items.order_by('id').values())
    return digest(json.loads(json.dumps(values, cls=DjangoJSONEncoder)))


def _prepare_model(payload, actor, *, canonical_id=None):
    from apps.events.services.image_cache import prepared_url

    event = Event(created_by=actor, contribution_role=Event.CONTRIBUTION_PUBLIC_SOURCE)
    if canonical_id:
        event.pk = canonical_id
    data = copy.deepcopy(payload['event'])
    if data.get('include_image_in_open_data') and data.get('image_url'):
        data['image_url'] = prepared_url(data['image_url'])
    for field, value in data.items():
        if field in {'starts_at', 'ends_at'}:
            value = parse_datetime(value) if value else None
        setattr(event, field, value)
    place = Place(is_active=False, **payload['place']) if payload.get('place') else None
    if place:
        place.full_clean(exclude=('slug', 'normalized_name', 'identity_key'))
        event.place = place
    event.full_clean(exclude=('place', 'parent'))
    for specification in payload.get('schedule') or []:
        program_item = EventScheduleItem(event=event, **_program_values(specification))
        program_item.full_clean(
            exclude=('event',), validate_unique=False, validate_constraints=False
        )
    return event


def _program_values(specification):
    return {
        'title': specification['title'],
        'starts_at': parse_datetime(specification['starts_at']),
        'ends_at': parse_datetime(specification['ends_at']) if specification['ends_at'] else None,
        'position': specification['position'],
    }


def _program_hash(item):
    return digest(
        {
            'title': item.title,
            'starts_at': item.starts_at.astimezone(UTC).isoformat(),
            'ends_at': item.ends_at.astimezone(UTC).isoformat() if item.ends_at else None,
            'position': item.position,
        }
    )


def _program_binding(item):
    return {'id': item.pk, 'position': item.position, 'sha256': _program_hash(item)}


def _same_program(item, values):
    return all(getattr(item, field) == value for field, value in values.items())


def _apply_program(event, proposal):
    current = list(EventScheduleItem.objects.select_for_update().filter(event=event))
    previous = (
        proposal.record.revisions.filter(state='accepted', action='upsert')
        .order_by('-number')
        .first()
    )
    bindings = previous.payload.get('applied_schedule', []) if previous else []
    known = {binding['id']: binding['sha256'] for binding in bindings}
    # A person can edit an imported row. It immediately becomes editorially protected.
    owned = {item.pk for item in current if known.get(item.pk) == _program_hash(item)}
    incoming = proposal.payload.get('schedule')
    if incoming is None:
        for item in current:
            item.event = event
            item.full_clean()
        return [_program_binding(item) for item in current if item.pk in owned]
    desired = {
        specification['position']: _program_values(specification) for specification in incoming
    }
    by_position = {item.position: item for item in current}
    retained = {
        item.position for item in current if item.pk not in owned or item.position in desired
    }
    if len(retained | set(desired)) > 100:
        raise HarvestConflict('El programa combinado superaría cien actividades.')
    # Position is not a stable source identity. A removed/reordered source row must
    # never take another function's editorially verified room with it.
    for item in current:
        if item.pk in owned and item.place_id:
            values = desired.get(item.position)
            if values is None or not _same_program(item, values):
                raise HarvestConflict(
                    'La fuente modifica una función con sede editorial; '
                    'revísala sin sobrescribirla.'
                )
    for item in current:
        if (
            item.pk not in owned
            and item.position in desired
            and not _same_program(item, desired[item.position])
        ):
            raise HarvestConflict(
                'La fuente colisiona con una actividad editorial; revísala sin sobrescribirla.'
            )
    for item in current:
        if item.pk in owned and item.position not in desired:
            if item.place_id:
                raise HarvestConflict(
                    'La fuente elimina una función con sede editorial; revísala sin borrarla.'
                )
            item.delete()
    result = []
    for position, values in desired.items():
        item = by_position.get(position)
        if item is None:
            item = EventScheduleItem(event=event, **values)
            item.full_clean()
            item.save()
            result.append(_program_binding(item))
        elif item.pk in owned:
            for field, value in values.items():
                setattr(item, field, value)
            item.event = event
            item.full_clean()
            item.save()
            result.append(_program_binding(item))
        else:
            item.event = event
            item.full_clean()
    for item in current:
        if item.pk not in owned and item.position not in desired:
            item.event = event
            item.full_clean()
    return result


def _normalize_items(items, source, actor, format):
    output, seen = [], {}
    for item in items:
        normalized = normalize(item, source, luna=format == 'luna-v1')
        if normalized['action'] == 'upsert' and not normalized['errors']:
            try:
                _prepare_model(normalized['payload'], actor)
            except (ValidationError, TypeError, ValueError) as error:
                fields = (
                    sorted(error.message_dict)
                    if isinstance(error, ValidationError) and hasattr(error, 'message_dict')
                    else ['event']
                )
                normalized['errors'].extend(
                    f'{field}: validación del modelo pendiente.' for field in fields
                )
        content_hash = digest(
            {
                'payload': normalized['payload'],
                'errors': normalized['errors'],
                'warnings': normalized['warnings'],
            }
        )
        key = normalized['external_id']
        if key in seen:
            if seen[key] != content_hash:
                raise HarvestConflict('El archivo repite un ID con contenido diferente.')
            continue
        seen[key] = content_hash
        normalized['digest'] = content_hash
        normalized['upstream_sha256'] = digest(item) if format == 'luna-v1' else ''
        output.append(normalized)
    return output


def collect(*, actor, source_slug, format, content, file_sha256, apply=False):
    actor = authorize(actor, 'harvesting.collect_source')
    if format not in FORMATS:
        raise ValidationError('Formato no admitido.')
    if apply:
        require_enabled()
    # Parse and expand untrusted documents before taking the shared catalog lock.
    source = Source.objects.get(slug=source_slug)
    if not source.is_active or format not in source.allowed_formats:
        raise PermissionDenied('La fuente o el formato no están autorizados.')
    items = document_items(content, format, source)
    normalized = _normalize_items(items, source, actor, format)
    return _persist(
        actor=actor,
        source=source,
        format=format,
        normalized=normalized,
        file_sha256=file_sha256,
        apply=apply,
    )


@transaction.atomic
def _persist(*, actor, source, format, normalized, file_sha256, apply):
    actor = authorize(actor, 'harvesting.collect_source')
    if apply:
        require_enabled()
    expected_version = source.configuration_version
    lock_event_writes()
    actor = authorize(actor, 'harvesting.collect_source')
    source = Source.objects.select_for_update().get(pk=source.pk)
    if not source.is_active or format not in source.allowed_formats:
        raise PermissionDenied('La fuente o el formato ya no están autorizados.')
    if source.configuration_version != expected_version:
        raise HarvestConflict(
            'La fuente cambió durante el análisis; repite con la configuración actual.'
        )
    run = Run.objects.create(
        source=source,
        actor=actor,
        format=format,
        file_sha256=file_sha256,
        configuration_version=source.configuration_version,
        total=len(normalized),
    )
    report = {
        'applied': apply,
        'run_id': str(run.pk) if apply else None,
        'source': source.slug,
        'total': len(normalized),
        'created': 0,
        'unchanged': 0,
        'quarantined': 0,
        'revisions': [],
    }
    for data in normalized:
        record = (
            Record.objects.select_for_update()
            .filter(source=source, external_id=data['external_id'])
            .first()
        )
        if record:
            latest = record.revisions.order_by('-number').first()
            if data['upstream_revision'] is not None:
                existing = (
                    record.revisions.filter(upstream_revision=data['upstream_revision'])
                    .order_by('-number')
                    .first()
                )
                if existing:
                    if existing.upstream_sha256 != data['upstream_sha256']:
                        raise HarvestConflict(
                            'La misma revisión de origen tiene contenido diferente.'
                        )
                    if existing.configuration_version == source.configuration_version:
                        report['unchanged'] += 1
                        continue
                if (
                    record.latest_upstream_revision
                    and data['upstream_revision'] < record.latest_upstream_revision
                ):
                    raise HarvestConflict('La revisión de origen es anterior a la conocida.')
            if (
                latest
                and latest.payload_sha256 == data['digest']
                and latest.configuration_version == source.configuration_version
            ):
                report['unchanged'] += 1
                continue
            if record.revisions.filter(state='pending_review').exists():
                raise HarvestConflict(
                    'Resuelve la propuesta pendiente antes de recopilar otra versión.'
                )
        else:
            if source.records.count() >= 10_000:
                raise ValidationError('La fuente alcanzó el límite de diez mil IDs.')
            record = Record.objects.create(source=source, external_id=data['external_id'])
        if (
            Revision.objects.filter(
                record__source=source, created_at__gte=timezone.now() - timedelta(days=1)
            ).count()
            >= 100
        ):
            raise ValidationError('La fuente alcanzó cien propuestas en veinticuatro horas.')
        if data['action'] == 'withdraw' and not record.event_id:
            data['errors'].append('withdraw: no existe una ficha aceptada para este ID.')
        record.latest_revision += 1
        if data['upstream_revision'] is not None:
            record.latest_upstream_revision = data['upstream_revision']
        record.save(update_fields=('latest_revision', 'latest_upstream_revision'))
        proposal = Revision.objects.create(
            record=record,
            run=run,
            number=record.latest_revision,
            upstream_revision=data['upstream_revision'],
            action=data['action'],
            payload=data['payload'],
            payload_sha256=data['digest'],
            upstream_sha256=data['upstream_sha256'],
            configuration_version=source.configuration_version,
            event_snapshot=event_snapshot(record.event),
            errors=data['errors'],
            warnings=data['warnings'],
            state='quarantined' if data['errors'] else 'pending_review',
        )
        report['created'] += 1
        report['quarantined'] += bool(data['errors'])
        report['revisions'].append(
            {
                'id': str(proposal.pk) if apply else None,
                'number': proposal.number,
                'external_id': record.external_id,
                'state': proposal.state,
                'errors': data['errors'],
                'warnings': data['warnings'],
            }
        )
    run.created, run.unchanged, run.quarantined = (
        report['created'],
        report['unchanged'],
        report['quarantined'],
    )
    run.save(update_fields=('created', 'unchanged', 'quarantined'))
    if not apply:
        transaction.set_rollback(True)
    return report


def _transition(event, target, actor, *, new=False):
    previous = None if new else event.publication_status
    authorize_publication_transition(previous_status=previous, new_status=target, actor=actor)
    event.publication_status = target
    if target == Event.PUBLICATION_PUBLISHED:
        event.published_by = actor
    event.full_clean()
    event.save()
    if previous is not None:
        EventPublicationDecision.objects.create(
            event=event, actor=actor, previous_status=previous, new_status=target
        )


@transaction.atomic
def review(*, actor, revision_id, accept, reason):
    actor = authorize(actor, 'harvesting.review_revision')
    if type(accept) is not bool:
        raise ValidationError('La decisión debe ser booleana.')
    reason = plain_text(reason, maximum=2000, field='reason')
    if len(reason) < 10:
        raise ValidationError('Documenta la revisión con al menos diez caracteres.')
    lock_event_writes()
    actor = authorize(actor, 'harvesting.review_revision')
    initial = Revision.objects.select_related('record').get(pk=revision_id)
    source = Source.objects.select_for_update().get(pk=initial.record.source_id)
    record = Record.objects.select_for_update().get(pk=initial.record_id)
    proposal = Revision.objects.select_for_update().get(pk=revision_id)
    if proposal.state not in {'pending_review', 'quarantined'}:
        raise HarvestConflict('La revisión ya tiene una decisión.')
    if accept:
        require_enabled()
        authorize(actor, 'events.review_event')
        authorize(actor, 'events.publish_event')
        if not source.is_active or proposal.configuration_version != source.configuration_version:
            raise HarvestConflict(
                'La autorización de la fuente cambió; recopila y revisa otra vez.'
            )
        if proposal.state == 'quarantined' or proposal.errors:
            raise ValidationError(
                'Corrige la fuente y recopila una nueva revisión; la cuarentena no se publica.'
            )
        if proposal.number != record.latest_revision:
            raise HarvestConflict('Existe una revisión posterior de esta fuente.')
        event = (
            Event.objects.select_for_update().filter(pk=record.event_id).first()
            if record.event_id
            else None
        )
        if event_snapshot(event) != proposal.event_snapshot:
            raise HarvestConflict('La ficha fue editada desde la recopilación.')
        if event and event.visibility_status != Event.VISIBILITY_PUBLIC:
            raise PermissionDenied('Una retirada de moderación no puede sobrescribirse.')
        if proposal.action == 'withdraw':
            if not event:
                raise HarvestConflict('No existe ficha aceptada que retirar.')
            if event.publication_status != Event.PUBLICATION_ARCHIVED:
                _transition(event, Event.PUBLICATION_ARCHIVED, actor)
        else:
            prepared = _prepare_model(proposal.payload, actor)
            if (
                prepared.include_image_in_open_data
                and prepared.image_url == proposal.payload['event'].get('image_url')
                and not prepared.image_url.startswith(
                    settings.FRONTEND_ORIGIN.rstrip('/') + '/backend/media/events/'
                )
            ):
                raise ValidationError(
                    'Prepara la imagen autorizada en WebP antes de aprobar esta revisión.'
                )
            if event:
                if event.publication_status == Event.PUBLICATION_ARCHIVED:
                    raise HarvestConflict(
                        'Reactivar una ficha archivada requiere una decisión manual independiente.'
                    )
                if event.publication_status == Event.PUBLICATION_PUBLISHED:
                    _transition(event, Event.PUBLICATION_REVIEW, actor)
            else:
                event = Event(id=record.canonical_id, created_by=actor)
            for field in proposal.payload['event']:
                setattr(event, field, getattr(prepared, field))
            if source.publisher_id:
                if not source.publisher.is_verified:
                    raise PermissionDenied('La organización publicadora ya no está verificada.')
                event.publisher_id = source.publisher_id
            event.contribution_role = Event.CONTRIBUTION_PUBLIC_SOURCE
            # Remove an earlier imported image when the new source no longer authorizes it.
            if not proposal.payload['event'].get('include_image_in_open_data'):
                event.image_url, event.image_credit, event.image_source_url = '', '', ''
                event.image_license, event.include_image_in_open_data = (
                    Event.IMAGE_ALL_RIGHTS,
                    False,
                )
            parent_id = proposal.payload.get('parent_external_id')
            parent = (
                Record.objects.filter(source=source, external_id=parent_id)
                .select_related('event')
                .first()
                if parent_id
                else None
            )
            if parent_id and (
                not parent
                or not parent.event_id
                or not Event.objects.public().filter(pk=parent.event_id).exists()
            ):
                raise HarvestConflict(
                    'Revisa y publica primero la agrupación de esta misma fuente.'
                )
            event.parent = parent.event if parent else None
            if prepared.place:
                place_data = proposal.payload['place']
                candidate = Place(is_active=True, **place_data)
                # Derive the same normalized identity before choosing an existing venue.
                try:
                    with transaction.atomic():
                        candidate.save()
                except IntegrityError:
                    existing = Place.objects.filter(identity_key=candidate.identity_key).first()
                    if existing is None:
                        raise
                    for coordinate in ('latitude', 'longitude'):
                        if getattr(candidate, coordinate) is not None and (
                            getattr(existing, coordinate) is None
                            or Decimal(str(getattr(candidate, coordinate)))
                            != getattr(existing, coordinate)
                        ):
                            raise HarvestConflict(
                                'La sede compartida tiene coordenadas diferentes; '
                                'revísala por separado.'
                            ) from None
                    candidate = existing
                    if not candidate.is_active:
                        candidate.is_active = True
                        candidate.save(update_fields=('is_active', 'updated_at'))
                event.place = candidate
            else:
                event.place = None
            is_new = event._state.adding
            if is_new:
                _transition(event, Event.PUBLICATION_DRAFT, actor, new=True)
            else:
                event.full_clean()
                event.save()
            proposal.payload['applied_schedule'] = _apply_program(event, proposal)
            PublicationAcceptance.objects.create(
                event=event,
                accepted_by=actor,
                terms_version=settings.PUBLICATION_TERMS_VERSION,
                conduct_version=settings.PUBLICATION_CONDUCT_VERSION,
                description_license=event.description_license,
                confirms_accuracy=True,
                confirms_rights=True,
            )
            if event.publication_status != Event.PUBLICATION_REVIEW:
                _transition(event, Event.PUBLICATION_REVIEW, actor)
            _transition(event, Event.PUBLICATION_PUBLISHED, actor)
            record.event = event
            record.save(update_fields=('event',))
        proposal.state = 'accepted'
    else:
        proposal.state = 'rejected'
    proposal.reviewed_by, proposal.reviewed_at, proposal.review_note = actor, timezone.now(), reason
    proposal.save(update_fields=('state', 'reviewed_by', 'reviewed_at', 'review_note', 'payload'))
    return proposal

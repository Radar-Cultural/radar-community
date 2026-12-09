"""Public organization identity and bounded agenda, independent of private membership."""

from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import OrganizationProfile
from apps.catalog.models import ExternalIdentity
from apps.events.models import Event
from apps.events.services.public_query import public_event_queryset


class OrganizationQueryError(ValueError):
    pass


def verified_organizations():
    identities = ExternalIdentity.objects.filter(
        state='verified',
        reviewed_at__isnull=False,
        reviewed_by__isnull=False,
        checked_at__isnull=False,
    )
    return (
        OrganizationProfile.objects.filter(is_verified=True)
        .prefetch_related(
            Prefetch('external_identities', queryset=identities, to_attr='verified_identities')
        )
        .order_by('official_name', 'id')
    )


def public_website(value):
    if not isinstance(value, str) or any(char.isspace() for char in value):
        return None
    try:
        URLValidator(schemes=['http', 'https'])(value)
        parts = urlsplit(value)
        if parts.username is not None or parts.password is not None:
            return None
    except (ValidationError, ValueError):
        return None
    return value


def agenda_selection(params):
    selection = {
        'q': params.get('q', '').strip(),
        'role': params.get('role', 'all').strip(),
        'period': params.get('period', 'upcoming').strip(),
        'event_kind': params.get('event_kind', Event.KIND_OCCURRENCE).strip(),
    }
    errors = {}
    if len(selection['q']) > 120:
        errors['q'] = 'La búsqueda no puede exceder 120 caracteres.'
    for key, values in (
        ('role', ('all', 'organizer', 'publisher')),
        ('period', ('upcoming', 'past', 'all')),
        ('event_kind', dict(Event.KIND_CHOICES)),
    ):
        if selection[key] not in values:
            errors[key] = 'Usa una opción permitida por el contrato.'
    if errors:
        raise OrganizationQueryError(errors)
    return selection


def organization_events(organization, selection, *, source_ids=None):
    role = selection['role']
    relation = Q(organizer=organization) if role == 'organizer' else Q(publisher=organization)
    if role == 'all':
        relation |= Q(organizer=organization)
    if source_ids is not None:
        # Internal extension contract: bounded verified public identities, never tenants
        # or memberships. Caller still applies its private installation permission.
        source_ids = list(dict.fromkeys(source_ids))
        if len(source_ids) > 20:
            raise OrganizationQueryError({'sources': 'Selecciona hasta veinte organizaciones.'})
        relation = Q(organizer_id__in=source_ids, organizer__is_verified=True)
        if role == 'publisher':
            relation = Q(publisher_id__in=source_ids, publisher__is_verified=True)
        elif role == 'all':
            relation |= Q(publisher_id__in=source_ids, publisher__is_verified=True)
    queryset = public_event_queryset().filter(relation, event_kind=selection['event_kind'])
    if query := selection['q']:
        queryset = queryset.filter(
            Q(title__icontains=query)
            | Q(summary__icontains=query)
            | Q(description__icontains=query)
        )
    now = timezone.now()
    upcoming = (
        Q(starts_at__gte=now)
        | Q(ends_at__gte=now)
        | Q(schedule_items__starts_at__gte=now)
        | Q(schedule_items__ends_at__gte=now)
    )
    if selection['event_kind'] != Event.KIND_OCCURRENCE and selection['period'] != 'all':
        descendants = (
            Event.objects.public()
            .filter(
                Q(parent_id=OuterRef('pk'))
                | Q(parent__parent_id=OuterRef('pk'))
                | Q(parent__parent__parent_id=OuterRef('pk'))
            )
            .filter(upcoming)
        )
        queryset = queryset.annotate(_agenda_future_child=Exists(descendants))
        upcoming |= Q(_agenda_future_child=True)
    if selection['period'] == 'upcoming':
        queryset = queryset.filter(upcoming)
    elif selection['period'] == 'past':
        queryset = queryset.exclude(upcoming)
    return queryset.distinct().order_by(
        '-starts_at' if selection['period'] == 'past' else 'starts_at', 'id'
    )


def organization_schema(organization, request):
    result = {
        '@context': 'https://schema.org',
        '@type': 'Organization',
        '@id': f'urn:uuid:{organization.pk}',
        'name': organization.official_name,
        'url': request.build_absolute_uri(
            reverse('public-organization-page', kwargs={'slug': organization.slug})
        ),
        'sameAs': organization.authority_urls,
    }
    if organization.description:
        result['description'] = organization.description
    return result

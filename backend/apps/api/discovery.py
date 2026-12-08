"""Bounded, temporary snapshots keep random pages stable without tracking guests."""

import math
from collections import Counter, deque
from datetime import timedelta
from uuid import uuid4

from django.core import signing
from django.db.models import Case, CharField, Exists, IntegerField, OuterRef, Q, Value, When
from django.db.models.functions import MD5, Cast, Concat
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import DiscoveryPreferences, DiscoverySnapshot
from apps.events.models import Event, EventScheduleItem

from .geography import distance_km_expression
from .preference_views import preference_data

SALT = 'radar.discovery.v1'
TTL = 15 * 60
MAX_CANDIDATES = 500
FILTERS = {
    'q',
    'category',
    'audience',
    'place',
    'parent',
    'organizer',
    'from',
    'to',
    'not_finished_at',
    'has_image',
    'status',
    'attendance_mode',
    'updated_since',
}


def eligible(queryset):
    now = timezone.now()
    upcoming_program = EventScheduleItem.objects.filter(event_id=OuterRef('pk')).filter(
        Q(starts_at__gte=now) | Q(ends_at__gte=now)
    )
    return (
        queryset.filter(event_kind=Event.KIND_OCCURRENCE)
        .exclude(event_status__in=[Event.STATUS_CANCELLED, Event.STATUS_POSTPONED])
        .filter(Q(starts_at__gte=now) | Q(ends_at__gte=now) | Exists(upcoming_program))
    )


def home_area(request):
    context = request.query_params.get('context', 'general')
    if context not in {'home', 'general'}:
        raise ValidationError({'context': 'Usa general o home.'})
    coordinates = {'lat', 'lon'} & set(request.query_params)
    if coordinates or 'radius_km' in request.query_params:
        if context != 'home' or coordinates != {'lat', 'lon'}:
            raise ValidationError({'lat': 'Usa lat y lon juntos, únicamente con context=home.'})
        position = []
        for key, minimum, maximum, default in (
            ('lat', -90, 90, None),
            ('lon', -180, 180, None),
            ('radius_km', 1, 500, 50),
        ):
            try:
                value = float(request.query_params.get(key, default))
            except (TypeError, ValueError) as error:
                raise ValidationError({key: 'Indica un número válido.'}) from error
            if not math.isfinite(value) or not minimum <= value <= maximum:
                raise ValidationError({key: f'Usa un valor entre {minimum} y {maximum}.'})
            position.append(round(value, 2) if key != 'radius_km' else value)
        return 'selected', position
    return ('puebla', None) if context == 'home' else (None, None)


def _build_snapshot(view, filters, page_size, requested_mode, area, position):
    request = view.request
    seed = str(uuid4())
    preferences = (
        preference_data(DiscoveryPreferences.objects.filter(user=request.user).first())
        if request.user.is_authenticated
        else preference_data(None)
    )
    query = eligible(view.get_queryset(params=filters))
    local = Q(place__is_active=True, place__country_code__iexact='MX') & (
        Q(place__locality__iexact='Puebla')
        | Q(place__locality__iexact='Puebla de Zaragoza')
        | Q(place__locality__iexact='Heroica Puebla de Zaragoza')
        | Q(place__locality__iexact='Puebla, Pue.')
        | Q(place__locality__iexact='Puebla City')
    )
    if position:
        lat, lon, radius = position
        query = query.annotate(_home_distance=distance_km_expression(lat, lon))
        local = Q(place__is_active=True, _home_distance__lte=radius)
    query = query.annotate(
        _discovery_local=(
            Case(When(local, then=Value(0)), default=Value(1), output_field=IntegerField())
            if area
            else Value(0)
        )
    )
    candidate_score = Value(0, output_field=IntegerField())
    if area and preferences['enabled'] and requested_mode != 'random':
        language_match = Q(pk__isnull=True)
        for language in preferences['languages']:
            language_match |= Q(language_code__iexact=language)
        for condition, weight in (
            (
                Exists(
                    Event.categories.through.objects.filter(
                        event_id=OuterRef('pk'), category_id__in=preferences['category_ids']
                    )
                ),
                8,
            ),
            (Q(place_id__in=preferences['place_ids']), 4),
            (language_match, 2),
            (Q(attendance_mode__in=preferences['attendance_modes']), 2),
        ):
            candidate_score += Case(When(condition, then=Value(weight)), default=Value(0))
    selection = query.annotate(
        _discovery_score=candidate_score,
        shuffle=MD5(Concat(Cast('id', CharField()), Value(seed))),
    )
    fields = (
        'id',
        'organizer_id',
        'publisher_id',
        'external_organizer_name',
        'parent_id',
        'place_id',
        'language_code',
        'attendance_mode',
        '_discovery_local',
        '_discovery_score',
    )
    # Sorting by a salted hash samples across the whole eligible set, not just the earliest dates.
    rows = list(
        selection.order_by('_discovery_local', '-_discovery_score', 'shuffle', 'id').values(
            *fields
        )[: MAX_CANDIDATES + 1]
    )
    sampled = len(rows) > MAX_CANDIDATES
    rows = rows[:MAX_CANDIDATES]
    # Keep a small exploration pool even when matching functions alone fill the cap.
    # Only the last included zone can be incomplete; never trade a local for a distant one.
    if sampled and area and preferences['enabled'] and requested_mode != 'random':
        tier = rows[-1]['_discovery_local']
        zone = [row for row in rows if row['_discovery_local'] == tier]
        target = math.ceil(len(zone) / 5)
        missing = target - sum(row['_discovery_score'] == 0 for row in zone)
        if missing > 0:
            existing_ids = {row['id'] for row in rows}
            alternatives = list(
                selection.filter(_discovery_local=tier, _discovery_score=0)
                .order_by('shuffle', 'id')
                .values(*fields)[:target]
            )
            additions = [row for row in alternatives if row['id'] not in existing_ids][:missing]
            discard = len(additions)
            kept = []
            for row in reversed(rows):
                if discard and row['_discovery_local'] == tier and row['_discovery_score']:
                    discard -= 1
                else:
                    kept.append(row)
            rows = list(reversed(kept)) + additions
    categories = set(preferences['category_ids'])
    matching = set()
    if categories and preferences['enabled']:
        matching = set(
            Event.categories.through.objects.filter(
                event_id__in=[row['id'] for row in rows], category_id__in=categories
            ).values_list('event_id', flat=True)
        )
    reasons = {}
    scores = {}
    languages = {language.casefold() for language in preferences['languages']}
    for row in rows:
        score = 0
        labels = []
        for match, points, label in [
            (row['id'] in matching, 8, 'categoría cultural'),
            (str(row['place_id']) in preferences['place_ids'], 4, 'lugar'),
            ((row['language_code'] or '').casefold() in languages, 2, 'idioma'),
            (row['attendance_mode'] in preferences['attendance_modes'], 2, 'modalidad'),
        ]:
            if match:
                score += points
                labels.append(label)
        if requested_mode == 'random' or not preferences['enabled']:
            score = 0
        scores[row['id']] = score
        reasons[str(row['id'])] = (
            ('Coincide con tus gustos declarados: ' + ', '.join(labels) + '.')
            if score
            else 'Exploración aleatoria del catálogo público.'
        )
        if area:
            location_reason = (
                ('En Puebla, Puebla, México. ' if area == 'puebla' else 'En la zona que elegiste. ')
                if row['_discovery_local'] == 0
                else 'Más lugares por descubrir. '
            )
            reasons[str(row['id'])] = location_reason + reasons[str(row['id'])]
    mode = 'personalized' if any(scores.values()) else 'random'
    # Reserve exploration positions for functions outside the declared preferences.
    # Matching functions already live in `preferred`; including them in both queues
    # could fill every reserved position with another match despite alternatives.
    ranked = []
    for tier in (0, 1) if area else (0,):
        candidates = [row for row in rows if row['_discovery_local'] == tier]
        preferred = deque(
            sorted(
                [row for row in candidates if scores[row['id']]],
                key=lambda row: -scores[row['id']],
            )
        )
        exploratory = deque(row for row in candidates if not scores[row['id']])
        zone_ranked = []
        while exploratory or preferred:
            queue = exploratory if len(zone_ranked) % 5 == 4 or not preferred else preferred
            if not queue:
                queue = exploratory if queue is preferred else preferred
            zone_ranked.append(queue.popleft())
        ranked.extend(zone_ranked)
    # Pack pages with explicit diversity quotas; defer rather than discard functions.
    pages = []
    while ranked:
        page = []
        remaining = []
        organizations = Counter()
        parents = Counter()
        deferred_local = False
        for row in ranked:
            organization = str(
                row['publisher_id']
                or row['organizer_id']
                or row['external_organizer_name'].strip().casefold()
            )
            parent = str(row['parent_id']) if row['parent_id'] else None
            if (
                len(page) >= page_size
                or organizations[organization] >= 3
                or (parent and parents[parent] >= 1)
                or (area and row['_discovery_local'] and deferred_local)
            ):
                remaining.append(row)
                if row['_discovery_local'] == 0:
                    deferred_local = True
                continue
            page.append(str(row['id']))
            organizations[organization] += 1
            if parent:
                parents[parent] += 1
        pages.append(page)
        ranked = remaining
    expired = list(
        DiscoverySnapshot.objects.filter(expires_at__lt=timezone.now()).values_list(
            'pk', flat=True
        )[:100]
    )
    DiscoverySnapshot.objects.filter(pk__in=expired).delete()
    return DiscoverySnapshot.objects.create(
        owner=request.user if request.user.is_authenticated else None,
        expires_at=timezone.now() + timedelta(seconds=TTL),
        payload={
            'pages': pages,
            'reasons': reasons,
            'mode': mode,
            'sampled': sampled,
            'filters': filters,
            'count': len(rows),
            'area': area,
            'local_count': sum(row['_discovery_local'] == 0 for row in rows) if area else 0,
        },
    )


def discovery_response(view):
    request = view.request
    allowed = FILTERS | {
        'cursor',
        'page_size',
        'mode',
        'format',
        'context',
        'lat',
        'lon',
        'radius_km',
    }
    if set(request.query_params) - allowed:
        raise ValidationError(
            {'query': 'Usa únicamente los filtros documentados de descubrimiento.'}
        )
    cursor = request.query_params.get('cursor')
    if cursor and set(request.query_params) - {'cursor', 'format'}:
        raise ValidationError(
            {'cursor': 'Para cambiar filtros o tamaño, inicia un recorrido nuevo.'}
        )
    if cursor:
        if len(cursor) > 512:
            raise ValidationError({'cursor': 'Cursor inválido.'})
        try:
            data = signing.loads(cursor, salt=SALT, max_age=TTL)
            snapshot = DiscoverySnapshot.objects.get(
                pk=data['snapshot'], expires_at__gt=timezone.now()
            )
            index = data['page']
            if not isinstance(index, int) or index < 0 or index >= len(snapshot.payload['pages']):
                raise ValueError()
        except (
            signing.BadSignature,
            DiscoverySnapshot.DoesNotExist,
            KeyError,
            ValueError,
            TypeError,
        ) as error:
            raise ValidationError(
                {'cursor': 'El recorrido caducó o cambió. Inicia uno nuevo.'}
            ) from error
        if snapshot.owner_id and (
            not request.user.is_authenticated or request.user.pk != snapshot.owner_id
        ):
            raise PermissionDenied('Este recorrido pertenece a otra cuenta.')
    else:
        try:
            page_size = int(request.query_params.get('page_size', 20))
        except (ValueError, TypeError) as error:
            raise ValidationError({'page_size': 'Usa un entero entre 1 y 50.'}) from error
        if not 1 <= page_size <= 50:
            raise ValidationError({'page_size': 'Usa un entero entre 1 y 50.'})
        mode = request.query_params.get('mode', 'auto')
        if mode not in {'auto', 'random'}:
            raise ValidationError({'mode': 'Usa auto o random.'})
        filters = {key: request.query_params[key] for key in FILTERS if key in request.query_params}
        area, position = home_area(request)
        snapshot = _build_snapshot(view, filters, page_size, mode, area, position)
        index = 0
    payload = snapshot.payload
    ids = payload['pages'][index] if payload['pages'] else []
    # Recheck publication, ancestors, time and filters; a snapshot never grants visibility.
    events = {
        str(event.pk): event
        for event in eligible(view.get_queryset(params=payload['filters'])).filter(pk__in=ids)
    }
    results = [
        dict(view.get_serializer(events[pk]).data, recommendation_reason=payload['reasons'][pk])
        for pk in ids
        if pk in events
    ]
    next_url = None
    if index + 1 < len(payload['pages']):
        token = signing.dumps({'snapshot': str(snapshot.pk), 'page': index + 1}, salt=SALT)
        next_url = request.build_absolute_uri(reverse('event-discover') + '?cursor=' + token)
    return Response(
        {
            'count': payload['count'],
            'sampled': payload['sampled'],
            'mode': payload['mode'],
            'area': payload.get('area'),
            'local_count': payload.get('local_count', 0),
            'next': next_url,
            'results': results,
        }
    )

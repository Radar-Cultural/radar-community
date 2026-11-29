"""Bounded, temporary snapshots keep random pages stable without tracking guests."""

from collections import Counter, deque
from datetime import timedelta
from uuid import uuid4

from django.core import signing
from django.db.models import CharField, Exists, OuterRef, Q, Value
from django.db.models.functions import MD5, Cast, Concat
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import DiscoveryPreferences, DiscoverySnapshot
from apps.events.models import Event, EventScheduleItem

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


def _build_snapshot(view, filters, page_size, requested_mode):
    request = view.request
    seed = str(uuid4())
    query = eligible(view.get_queryset(params=filters))
    # Sorting by a salted hash samples across the whole eligible set, not just the earliest dates.
    rows = list(
        query.annotate(shuffle=MD5(Concat(Cast('id', CharField()), Value(seed))))
        .order_by('shuffle', 'id')
        .values(
            'id',
            'organizer_id',
            'publisher_id',
            'external_organizer_name',
            'parent_id',
            'place_id',
            'language_code',
            'attendance_mode',
        )[: MAX_CANDIDATES + 1]
    )
    sampled = len(rows) > MAX_CANDIDATES
    rows = rows[:MAX_CANDIDATES]
    preferences = (
        preference_data(DiscoveryPreferences.objects.filter(user=request.user).first())
        if request.user.is_authenticated
        else preference_data(None)
    )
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
    mode = 'personalized' if any(scores.values()) else 'random'
    preferred = deque(
        sorted([row for row in rows if scores[row['id']]], key=lambda row: -scores[row['id']])
    )
    # Reserve exploration positions for functions outside the declared preferences.
    # Matching functions already live in `preferred`; including them in both queues
    # could fill every reserved position with another match despite alternatives.
    exploratory = deque(row for row in rows if not scores[row['id']])
    ranked = []
    used = set()
    while exploratory or preferred:
        queue = exploratory if len(ranked) % 5 == 4 or not preferred else preferred
        while queue and queue[0]['id'] in used:
            queue.popleft()
        if not queue:
            queue = exploratory if queue is preferred else preferred
            while queue and queue[0]['id'] in used:
                queue.popleft()
        if not queue:
            break
        row = queue.popleft()
        used.add(row['id'])
        ranked.append(row)
    # Pack pages with explicit diversity quotas; defer rather than discard functions.
    pages = []
    while ranked:
        page = []
        remaining = []
        organizations = Counter()
        parents = Counter()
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
            ):
                remaining.append(row)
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
        },
    )


def discovery_response(view):
    request = view.request
    allowed = FILTERS | {'cursor', 'page_size', 'mode', 'format'}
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
        snapshot = _build_snapshot(view, filters, page_size, mode)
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
            'next': next_url,
            'results': results,
        }
    )

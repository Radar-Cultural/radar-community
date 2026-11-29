import hashlib
import json
import re
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import ExternalIdentity, IdentityDecision


class ProviderUnavailable(Exception):
    pass


def _get(params):
    query = urlencode({'format': 'json', 'formatversion': 2, **params})
    request = Request(
        'https://www.wikidata.org/w/api.php?' + query,
        headers={'User-Agent': settings.WIKIDATA_USER_AGENT, 'Accept': 'application/json'},
    )
    try:
        with urlopen(request, timeout=4) as response:
            payload = response.read(1_000_001)
        if len(payload) > 1_000_000:
            raise ProviderUnavailable('Respuesta demasiado grande.')
        data = json.loads(payload)
        if not isinstance(data, dict) or data.get('error'):
            raise ProviderUnavailable('Respuesta no disponible.')
        return data
    except (URLError, TimeoutError, ValueError, OSError) as error:
        raise ProviderUnavailable('Wikidata no está disponible; intenta más tarde.') from error


def _object(value):
    if not isinstance(value, dict):
        raise ProviderUnavailable('Wikidata devolvió un objeto inválido.')
    return value


def _array(value):
    if not isinstance(value, list):
        raise ProviderUnavailable('Wikidata devolvió una lista inválida.')
    return value


def _claim_value(claims, property_id):
    values = _array(claims.get(property_id, []))
    if not values:
        return {}
    snak = _object(_object(values[0]).get('mainsnak', {}))
    return _object(_object(snak.get('datavalue', {})).get('value', {}))


def item(qid):
    if not re.fullmatch(r'Q[1-9][0-9]{0,30}', qid):
        raise ValidationError('Usa un QID de Wikidata válido.')
    data = _get(
        {
            'action': 'wbgetentities',
            'ids': qid,
            'props': 'labels|descriptions|claims',
            'languages': 'es|en',
        }
    )
    entity = _object(_object(data.get('entities', {})).get(qid, {}))
    if not entity or 'missing' in entity or entity.get('id') != qid:
        raise ValidationError('El QID no existe o cambió; revisa la entidad actual.')
    return entity


def search(query):
    query = query.strip()
    if not 2 <= len(query) <= 80:
        raise ValidationError('La búsqueda debe tener entre 2 y 80 caracteres.')
    key = 'wd-search:' + hashlib.sha256(query.casefold().encode()).hexdigest()
    candidates = cache.get(key)
    if candidates is not None:
        return candidates
    data = _get(
        {
            'action': 'wbsearchentities',
            'search': query,
            'language': 'es',
            'uselang': 'es',
            'type': 'item',
            'limit': 5,
        }
    )
    candidates = []
    for result in _array(data.get('search', []))[:5]:
        result = _object(result)
        qid = result.get('id', '')
        if not isinstance(qid, str) or not re.fullmatch(r'Q[1-9][0-9]{0,30}', qid):
            continue
        candidates.append(
            {
                'qid': qid,
                'name': result.get('label') if isinstance(result.get('label'), str) else qid,
                'description': (
                    result.get('description') if isinstance(result.get('description'), str) else ''
                ),
                'url': f'https://www.wikidata.org/wiki/{qid}',
                'type': None,
                'location': None,
                'source': 'Wikidata',
                'verified': False,
            }
        )
    # One bounded batch enriches candidates with type and coordinates, if available.
    if candidates:
        entities = _get(
            {
                'action': 'wbgetentities',
                'ids': '|'.join(c['qid'] for c in candidates),
                'props': 'claims',
                'languages': 'es|en',
            }
        ).get('entities', {})
        entities = _object(entities)
        for candidate in candidates:
            claims = _object(_object(entities.get(candidate['qid'], {})).get('claims', {}))
            type_id = _claim_value(claims, 'P31').get('id')
            if isinstance(type_id, str) and re.fullmatch(r'Q[1-9][0-9]{0,30}', type_id):
                candidate['type'] = type_id
            coordinates = _claim_value(claims, 'P625')
            latitude, longitude = coordinates.get('latitude'), coordinates.get('longitude')
            if (
                type(latitude) in (int, float)
                and type(longitude) in (int, float)
                and -90 <= latitude <= 90
                and -180 <= longitude <= 180
            ):
                candidate['location'] = {'latitude': latitude, 'longitude': longitude}
    cache.set(key, candidates, timeout=900)
    return candidates


@transaction.atomic
def review(identity, *, actor, state, notes=''):
    if not actor.is_active or not actor.has_perm('catalog.verify_externalidentity'):
        raise PermissionDenied('Se requiere permiso editorial para conciliar identidades.')
    if state not in dict(ExternalIdentity.STATE_CHOICES):
        raise ValidationError('Estado de conciliación inválido.')
    previous = ExternalIdentity.objects.select_for_update().get(pk=identity.pk)
    keys = [
        'qid',
        'source_url',
        'place_id',
        'organization_id',
        'work_id',
        'performer_id',
        'event_id',
        'audience_id',
    ]
    if any(getattr(previous, key) != getattr(identity, key) for key in keys):
        raise ValidationError('Guarda el candidato y vuelve a revisarlo antes de confirmar.')
    if state == 'verified':
        if len(notes.strip()) < 10:
            raise ValidationError('Documenta por qué es la misma entidad (al menos 10 caracteres).')
        item(identity.qid)  # Existence is necessary; identity is still a human decision.
        identity.checked_at = timezone.now()
    identity.state = state
    identity.review_notes = notes
    identity.reviewed_by = actor
    identity.reviewed_at = timezone.now()
    identity.full_clean()
    identity.save()
    IdentityDecision.objects.create(
        identity=identity,
        actor=actor,
        previous_state=previous.state,
        new_state=state,
        qid=identity.qid,
        source_url=identity.source_url,
        notes=notes,
    )
    return identity


def verified_urls(entity):
    if hasattr(entity, 'verified_identities'):
        return [f'https://www.wikidata.org/wiki/{link.qid}' for link in entity.verified_identities]
    return [
        f'https://www.wikidata.org/wiki/{qid}'
        for qid in entity.external_identities.filter(
            state='verified',
            reviewed_at__isnull=False,
            reviewed_by__isnull=False,
            checked_at__isnull=False,
        ).values_list('qid', flat=True)
    ]

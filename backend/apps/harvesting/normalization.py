"""Map a local, bounded Schema.org subset without guessing missing facts or rights."""

import re
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.events.models import Event
from apps.events.validators import validate_admission_price, validate_iana_time_zone
from apps.proposals.validation import plain_text
from apps.proposals.validation import public_url as validated_public_url

from .documents import digest, schema_type

OPEN_IMAGES = {'CC0-1.0', 'CC-BY-4.0', 'CC-BY-SA-4.0'}
LICENSE_IDS = {'CC0-1.0', 'permission-recorded'} | OPEN_IMAGES
MAPPED_KEYS = {
    '@context',
    '@type',
    '@id',
    'url',
    'name',
    'description',
    'abstract',
    'startDate',
    'endDate',
    'eventSchedule',
    'eventStatus',
    'eventAttendanceMode',
    'organizer',
    'location',
    'offers',
    'isAccessibleForFree',
    'inLanguage',
    'superEvent',
    'subEvent',
    'image',
    'sameAs',
    'license',
    'subjectOf',
    'performer',
    'workPerformed',
    'audience',
    'keywords',
    'previousStartDate',
}


def public_url(value):
    value = plain_text(value, maximum=500, field='url')
    value = validated_public_url(value)
    sensitive = {
        'api_key',
        'apikey',
        'access_token',
        'token',
        'authorization',
        'password',
        'client_secret',
        'secret',
        'signature',
    }
    if any(key.casefold() in sensitive for key, _value in parse_qsl(urlsplit(value).query)):
        raise ValidationError('No se permiten credenciales ni enlaces privados firmados.')
    return value


def source_url(value, source):
    value = public_url(value)
    parsed, base = urlsplit(value), urlsplit(source.base_url)
    if parsed.scheme != 'https' or (parsed.hostname, parsed.port or 443) != (
        base.hostname,
        base.port or 443,
    ):
        raise ValidationError('La URL debe pertenecer al origen HTTPS autorizado.')
    return value


def external_id(value, source, *, luna=False):
    if luna:
        try:
            return str(UUID(str(value)))
        except (ValueError, TypeError, AttributeError) as error:
            raise ValidationError('source_id debe ser un UUID estable.') from error
    value = plain_text(value, maximum=500, field='external_id')
    try:
        return str(UUID(value))
    except ValueError:
        pass
    if value.startswith('urn:uuid:'):
        try:
            UUID(value[9:])
        except ValueError as error:
            raise ValidationError('El URN requiere un UUID válido.') from error
        return str(UUID(value[9:]))
    value = source_url(value, source)
    parsed = urlsplit(value)
    luna_path = re.fullmatch(r'/oleexport/v1/events/([0-9A-Fa-f-]{36})/?', parsed.path)
    if luna_path and parsed.fragment == 'event' and not parsed.query:
        return str(UUID(luna_path.group(1)))
    return value


def validate_rights(rights):
    if not isinstance(rights, dict) or set(rights) - {'facts', 'description', 'image'}:
        raise ValidationError('Derechos: usa facts, description e image explícitos.')
    output = {}
    for field, declaration in rights.items():
        if declaration is None:
            output[field] = None
            continue
        if not isinstance(declaration, dict) or set(declaration) - {
            'id',
            'evidence',
            'credit',
            'url',
        }:
            raise ValidationError('Cada declaración requiere id, evidence y crédito opcional.')
        license_id = declaration.get('id')
        if not isinstance(license_id, str) or license_id not in LICENSE_IDS:
            raise ValidationError('Licencia no representable en esta fase.')
        evidence = plain_text(declaration.get('evidence'), maximum=500, field='evidence')
        if evidence.startswith(('https://', 'http://')):
            evidence = public_url(evidence)
        output[field] = {'id': license_id, 'evidence': evidence}
        if declaration.get('credit'):
            output[field]['credit'] = plain_text(declaration['credit'], maximum=255, field='credit')
    return output


def _term(value):
    if not isinstance(value, str):
        return ''
    value = value.removeprefix('https://schema.org/').removeprefix('http://schema.org/')
    return value if '/' not in value and ':' not in value else ''


def normalize_schedule(node, event, *, instant, errors, warnings, luna):
    if node.get('eventSchedule'):
        errors.append(
            'eventSchedule: la recurrencia necesita fechas explícitas; no se puede omitir.'
        )
    if 'subEvent' not in node:
        return None
    children = node['subEvent']
    children = [children] if isinstance(children, dict) else children
    if not isinstance(children, list) or len(children) > 100:
        errors.append('subEvent: usa una lista de hasta cien horarios internos.')
        return []
    if event['event_kind'] != Event.KIND_OCCURRENCE:
        if luna and children:
            errors.append('subEvent: las funciones de una agrupación requieren recibos propios.')
        return None
    result = []
    for position, child in enumerate(children):
        if not isinstance(child, dict):
            errors.append('subEvent: cada horario requiere un objeto.')
            continue
        if schema_type(child.get('@type')) not in {
            'Event',
            'MusicEvent',
            'TheaterEvent',
            'DanceEvent',
            'PerformingArtsEvent',
            'ScreeningEvent',
            'LiteraryEvent',
        }:
            errors.append('subEvent: el programa básico requiere un tipo Event de ocurrencia.')
        if any(child.get(key) for key in ('subEvent', 'eventSchedule', 'duration', 'doorTime')):
            errors.append('subEvent: anidamiento/recurrencia no representable en programa básico.')
        for field, reference in (
            ('eventStatus', event.get('event_status')),
            ('eventAttendanceMode', event.get('attendance_mode')),
        ):
            if field in child and _term(child[field]) != reference:
                errors.append(f'subEvent.{field}: necesita una función independiente.')
        for field in ('location', 'offers', 'isAccessibleForFree'):
            if field in child and digest(child[field]) != digest(node.get(field)):
                errors.append(f'subEvent.{field}: necesita sede o entrada independiente.')
        if child.get('superEvent') not in (None, {'@id': node.get('@id')}):
            errors.append('subEvent.superEvent: relación distinta de esta ficha.')
        if child.get('url') and child['url'] != node.get('url'):
            errors.append('subEvent.url: una ficha independiente no es programa interno.')
        if child.get('@id'):
            identifier = child['@id']
            try:
                identifier = plain_text(identifier, maximum=500, field='subEvent.@id')
                if not identifier.startswith('#') and (
                    '#' not in identifier
                    or identifier.split('#', 1)[0] != str(node.get('@id', '')).split('#', 1)[0]
                ):
                    raise ValidationError('Identidad independiente.')
            except ValidationError:
                errors.append('subEvent.@id: identidad independiente o no válida.')
        try:
            title = plain_text(child.get('name'), maximum=255, field='subEvent.name')
            starts_at = instant(child.get('startDate'))
            ends_at = instant(child['endDate']) if child.get('endDate') else None
        except (ValidationError, TypeError, ValueError, OverflowError):
            errors.append('subEvent: faltan título/fechas válidas con offset y zona revisada.')
            continue
        result.append(
            {'title': title, 'starts_at': starts_at, 'ends_at': ends_at, 'position': position}
        )
        if any(child.get(key) for key in ('workPerformed', 'performer', 'audience')):
            warnings.append('subEvent: obra/intérpretes/público requieren conciliación posterior.')
    return result


def normalize(item, source, *, luna=False):
    errors, warnings = [], []
    node = item.get('event', {})
    if not isinstance(node, dict):
        raise ValidationError('event debe ser un objeto Schema.org.')
    identifier = external_id(item.get('source_id') if luna else node.get('@id'), source, luna=luna)
    revision = item.get('source_revision') if luna else None
    if luna and (type(revision) is not int or not 1 <= revision <= 9_223_372_036_854_775_807):
        raise ValidationError('source_revision debe ser un entero positivo acotado.')
    source_updated_at = None
    if luna:
        value = item.get('updated_at')
        try:
            stamp = parse_datetime(value) if isinstance(value, str) and len(value) <= 64 else None
            if stamp is None or timezone.is_naive(stamp):
                raise ValueError()
            source_updated_at = stamp.isoformat()
        except (ValueError, OverflowError) as error:
            raise ValidationError('updated_at requiere una fecha ISO con offset.') from error
    status = item.get('status')
    if status not in {'published', 'withdrawn'}:
        raise ValidationError('Estado de recibo no reconocido.')
    if status == 'withdrawn':
        return {
            'external_id': identifier,
            'upstream_revision': revision,
            'action': 'withdraw',
            'errors': [],
            'warnings': [],
            'payload': {
                'action': 'withdraw',
                'receipt_sha256': digest(item) if luna else None,
                'source_updated_at': source_updated_at,
            },
        }
    if luna and item.get('content_sha256') != digest(node):
        raise ValidationError('El hash del evento Luna no coincide con su contenido.')
    payload = {
        'action': 'upsert',
        'event': {},
        'place': None,
        'parent_external_id': '',
        'rights': {},
        'references': {},
        'schedule': None,
        'source_updated_at': source_updated_at,
        'source_content_sha256': digest(node),
        'receipt_sha256': digest(item) if luna else None,
    }
    event = payload['event']

    def checked(label, function, *args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (ValidationError, TypeError, ValueError, OverflowError, InvalidOperation):
            errors.append(f'{label}: valor ausente, inválido o no autorizado.')
            return None

    def text(field, value, maximum, required=True):
        if not required and value in (None, ''):
            return ''
        return checked(field, plain_text, value, maximum=maximum, field=field)

    if not schema_type(node.get('@type')):
        errors.append('type: tipo de evento no admitido.')
    unknown = sorted(set(node) - MAPPED_KEYS)
    if unknown:
        warnings.append('Propiedades no mapeadas: ' + ', '.join(key[:60] for key in unknown[:20]))
    for key in (
        'performer',
        'workPerformed',
        'audience',
        'keywords',
        'previousStartDate',
    ):
        if node.get(key):
            warnings.append(f'{key}: requiere conciliación editorial; no se copia al catálogo.')
    event['event_kind'] = {'EventSeries': Event.KIND_SERIES, 'Festival': Event.KIND_FESTIVAL}.get(
        schema_type(node.get('@type')), Event.KIND_OCCURRENCE
    )
    event['title'] = text('name', node.get('name'), 255)
    event['description'] = text('description', node.get('description'), 10_000)
    event['summary'] = text(
        'abstract',
        node.get('abstract', node.get('description', ''))[:500]
        if isinstance(node.get('abstract', node.get('description', '')), str)
        else None,
        500,
    )
    event['source_url'] = checked(
        'url', source_url, item.get('source_url') if luna else node.get('url'), source
    )
    if luna and item.get('verification_url'):
        payload['verification_url'] = checked(
            'verification_url', public_url, item['verification_url']
        )
    zone = item.get('time_zone') if luna else source.time_zone
    try:
        validate_iana_time_zone(zone)
        valid_zone = True
    except (ValidationError, TypeError):
        errors.append('time_zone: falta una zona IANA válida explícita.')
        valid_zone = False
    event['time_zone'] = zone if isinstance(zone, str) else ''

    def instant(value):
        if not isinstance(value, str) or len(value) > 64:
            raise ValidationError('Fecha ausente.')
        result = parse_datetime(value)
        if result is None or timezone.is_naive(result):
            raise ValidationError('Se requiere fecha ISO con offset.')
        if not valid_zone:
            raise ValidationError('Falta zona IANA.')
        if zone:
            if result.utcoffset() != result.astimezone(ZoneInfo(zone)).utcoffset():
                raise ValidationError('El offset no coincide con la zona IANA declarada.')
        return result.isoformat()

    event['starts_at'] = checked('startDate', instant, node.get('startDate'))
    event['ends_at'] = checked('endDate', instant, node['endDate']) if node.get('endDate') else None
    event['event_status'] = (
        _term(node['eventStatus']) if 'eventStatus' in node else Event.STATUS_SCHEDULED
    )
    if event['event_status'] not in dict(Event.STATUS_CHOICES):
        errors.append('eventStatus: estado no admitido.')
    event['attendance_mode'] = _term(node.get('eventAttendanceMode'))
    if event['attendance_mode'] not in dict(Event.ATTENDANCE_CHOICES):
        errors.append('eventAttendanceMode: declara la modalidad explícita.')
    event['language_code'] = text('inLanguage', node.get('inLanguage'), 35, required=False)
    organizer = node.get('organizer')
    event['external_organizer_name'] = text(
        'organizer', organizer.get('name') if isinstance(organizer, dict) else organizer, 255
    )
    location = node.get('location', [])
    locations = location if isinstance(location, list) else [location]
    if len(locations) > 2:
        errors.append('location: una función admite una sede física y un enlace virtual.')
    for location in locations[:2]:
        if not isinstance(location, dict):
            errors.append('location: requiere un objeto estructurado.')
            continue
        if _term(location.get('@type')) == 'VirtualLocation':
            if event.get('online_url'):
                errors.append('location: enlace virtual duplicado.')
            event['online_url'] = checked('online_url', public_url, location.get('url'))
        elif _term(location.get('@type')) == 'Place':
            if payload['place']:
                errors.append('location: sede física duplicada.')
            address = location.get('address', {})
            if not isinstance(address, dict):
                address = {}
            country = address.get('addressCountry', '')
            if not isinstance(country, str) or not re.fullmatch(r'[A-Za-z]{2}', country):
                errors.append('addressCountry: requiere un código ISO de dos letras.')
                country = ''
            place = {
                'name': text('place.name', location.get('name'), 255),
                'country_code': country.upper(),
            }
            for local, key, limit in (
                ('address', 'streetAddress', 500),
                ('locality', 'addressLocality', 160),
                ('region', 'addressRegion', 160),
                ('postal_code', 'postalCode', 20),
            ):
                place[local] = text('place.' + local, address.get(key), limit, required=False)
            geo = location.get('geo', {})
            if isinstance(geo, dict) and geo:
                for key, bound in (('latitude', 90), ('longitude', 180)):

                    def coordinate(value, bound=bound):
                        if isinstance(value, bool) or len(str(value)) > 24:
                            raise ValueError()
                        result = Decimal(str(value))
                        if not result.is_finite() or not -bound <= result <= bound:
                            raise ValueError()
                        return format(result.quantize(Decimal('0.000001')), 'f')

                    place[key] = checked('geo.' + key, coordinate, geo.get(key))
            payload['place'] = place
    if event['event_kind'] == Event.KIND_OCCURRENCE:
        mode = event['attendance_mode']
        if mode in (Event.ATTENDANCE_OFFLINE, Event.ATTENDANCE_MIXED) and not payload['place']:
            errors.append('location: falta sede física.')
        if mode in (Event.ATTENDANCE_ONLINE, Event.ATTENDANCE_MIXED) and not event.get(
            'online_url'
        ):
            errors.append('location: falta enlace virtual.')
    event.setdefault('online_url', '')
    parent = node.get('superEvent')
    if parent:
        payload['parent_external_id'] = checked(
            'superEvent',
            external_id,
            parent.get('@id') if isinstance(parent, dict) else parent,
            source,
        )
        if (
            luna
            and payload['parent_external_id']
            and payload['parent_external_id'].startswith('urn:uuid:')
        ):
            payload['parent_external_id'] = payload['parent_external_id'][9:]
    offers = node.get('offers', [])
    offers = [offers] if isinstance(offers, dict) else offers
    if not isinstance(offers, list) or len(offers) > 20:
        errors.append('offers: hasta veinte ofertas estructuradas.')
        offers = []
    event['admission_type'] = Event.ADMISSION_FREE
    event['admission_options'] = []
    free = node.get('isAccessibleForFree')
    if free is not True and free is not False:
        errors.append('isAccessibleForFree: declara un booleano explícito.')
    if free is True:
        for offer in offers:
            if not isinstance(offer, dict):
                errors.append('offers: formato de tarifa no válido.')
                continue
            price = checked('offer.price', validate_admission_price, offer.get('price'))
            if price is None or price != 0:
                errors.append('offers: contradice la declaración de entrada gratuita.')
    if free is False:
        event['admission_type'] = Event.ADMISSION_PAID
        if not offers:
            errors.append('offers: faltan tarifas.')
        for offer in offers:
            if not isinstance(offer, dict):
                errors.append('offers: formato de tarifa no válido.')
                continue
            price = checked('offer.price', validate_admission_price, offer.get('price'))
            option = {
                'name': text('offer.name', offer.get('name'), 160),
                'price': format(price, 'f') if price is not None else '',
                'price_currency': text('offer.priceCurrency', offer.get('priceCurrency'), 3) or '',
            }
            if not re.fullmatch(r'[A-Za-z]{3}', option['price_currency']):
                errors.append('offer.priceCurrency: requiere un código de moneda de tres letras.')
            if offer.get('url'):
                option['url'] = checked('offer.url', public_url, offer['url'])
            if offer.get('availability'):
                option['availability'] = _term(offer['availability'])
                if option['availability'] not in {
                    'InStock',
                    'SoldOut',
                    'PreOrder',
                    'LimitedAvailability',
                    'OnlineOnly',
                    'OfflineOnly',
                }:
                    errors.append('offer.availability: disponibilidad desconocida.')
            event['admission_options'].append(option)
    payload['schedule'] = normalize_schedule(
        node, event, instant=instant, errors=errors, warnings=warnings, luna=luna
    )
    if luna:
        rights = {}
        licenses = item.get('licenses', {})
        if not isinstance(licenses, dict):
            licenses = {}
        for field in ('facts', 'description', 'image'):
            declaration = licenses.get(field)
            if isinstance(declaration, dict):
                rights[field] = {
                    'id': declaration.get('id'),
                    'evidence': event.get('source_url') or source.base_url,
                }
                if field == 'image' and isinstance(node.get('image'), dict):
                    rights[field]['credit'] = node['image'].get('creditText', '')
            else:
                rights[field] = None
    else:
        rights = item.get('rights', source.rights)
    payload['rights'] = checked('rights', validate_rights, rights) or {}
    for field in ('facts', 'description'):
        declaration = payload['rights'].get(field)
        if not declaration or declaration.get('id') not in {'CC0-1.0', 'permission-recorded'}:
            errors.append(f'rights.{field}: faltan derechos representables y evidencia.')
    event['description_license'] = (payload['rights'].get('description') or {}).get(
        'id', Event.DESCRIPTION_PERMISSION
    )
    if payload.get('verification_url'):
        event['links'] = [{'label': 'Fuente verificada', 'url': payload['verification_url']}]
    image = node.get('image')
    if image:
        image_rights = payload['rights'].get('image') or {}
        if (
            isinstance(image, dict)
            and image_rights.get('id') in OPEN_IMAGES
            and image_rights.get('credit')
            and image.get('acquireLicensePage')
            and image.get('contentUrl')
        ):
            try:
                event.update(
                    image_url=public_url(image['contentUrl']),
                    image_source_url=public_url(image['acquireLicensePage']),
                    image_credit=image_rights['credit'],
                    image_license=image_rights['id'],
                    include_image_in_open_data=True,
                )
            except ValidationError:
                warnings.append('image: omitida por URL no válida.')
        else:
            warnings.append('image: omitida por falta de licencia, crédito o fuente.')
    if node.get('sameAs'):
        warnings.append('sameAs: referencias no verificadas, sin publicación automática.')
        references = node['sameAs'] if isinstance(node['sameAs'], list) else [node['sameAs']]
        urls = []
        for value in references[:10]:
            try:
                urls.append(public_url(value))
            except ValidationError:
                warnings.append('sameAs: referencia inválida omitida.')
        payload['references']['same_as'] = urls
    return {
        'external_id': identifier,
        'upstream_revision': revision,
        'action': 'upsert',
        'errors': sorted(set(errors)),
        'warnings': warnings,
        'payload': payload,
    }

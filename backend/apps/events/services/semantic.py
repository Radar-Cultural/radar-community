from datetime import UTC
from zoneinfo import ZoneInfo

from django.urls import reverse

from apps.catalog.services.wikidata import verified_urls
from apps.events.models import Event
from apps.events.services.public_fields import public_admission_options
from apps.events.services.public_query import public_performers

LICENSE_URLS = {
    Event.DESCRIPTION_CC0: 'https://creativecommons.org/publicdomain/zero/1.0/',
    Event.DESCRIPTION_PERMISSION: None,
    Event.IMAGE_CC0: 'https://creativecommons.org/publicdomain/zero/1.0/',
    Event.IMAGE_CC_BY: 'https://creativecommons.org/licenses/by/4.0/',
    Event.IMAGE_CC_BY_SA: 'https://creativecommons.org/licenses/by-sa/4.0/',
}


def license_url(value):
    return LICENSE_URLS[value]


def _absolute(request, route_name, **kwargs):
    return request.build_absolute_uri(reverse(route_name, kwargs=kwargs))


def _place_schema(place, location_details):
    data = {
        '@type': 'Place',
        '@id': f'urn:uuid:{place.id}',
        'name': place.name,
        'address': {
            '@type': 'PostalAddress',
            'streetAddress': place.address,
            'addressLocality': place.locality,
            'addressRegion': place.region,
            'postalCode': place.postal_code,
            'addressCountry': place.country_code,
        },
    }
    if location_details:
        data['description'] = location_details
    if place.authority_url:
        data['sameAs'] = place.authority_url
    if place.latitude is not None and place.longitude is not None:
        data['geo'] = {
            '@type': 'GeoCoordinates',
            'latitude': str(place.latitude),
            'longitude': str(place.longitude),
        }
    if place.parent_id:
        data['containedInPlace'] = {
            '@type': 'Place',
            '@id': f'urn:uuid:{place.parent_id}',
            'name': place.parent.name,
        }
    return data


def _organizer_schema(event, request):
    if not event.organizer_id:
        return {
            '@type': 'Organization',
            'name': event.external_organizer_name,
            'url': event.source_url,
        }
    organizer = event.organizer
    if not organizer.is_verified:
        return {
            '@type': 'Organization',
            '@id': f'urn:uuid:{organizer.id}',
            'name': organizer.official_name,
            'url': event.source_url,
        }
    data = {
        '@type': 'Organization',
        '@id': f'urn:uuid:{organizer.id}',
        'name': organizer.official_name,
        'url': _absolute(request, 'public-organization-page', slug=organizer.slug),
    }
    if organizer.authority_urls:
        data['sameAs'] = organizer.authority_urls
    return data


def _offers(event, event_url):
    if event.admission_type == Event.ADMISSION_FREE:
        return [
            {
                '@type': 'Offer',
                'name': 'Entrada gratuita',
                'price': '0',
                'url': event_url,
                'validFrom': event.published_at.isoformat(),
            }
        ]
    return [
        {
            '@type': 'Offer',
            'name': option['name'],
            'price': option['price'],
            'priceCurrency': option['price_currency'],
            'url': option.get('url', event_url),
            'validFrom': event.published_at.isoformat(),
            **(
                {'availability': 'https://schema.org/' + option['availability']}
                if option.get('availability')
                else {}
            ),
        }
        for option in public_admission_options(event.admission_options)
    ]


def build_event_schema(event, request):
    event_url = _absolute(request, 'public-event-page', slug=event.slug)
    event_zone = ZoneInfo(event.time_zone) if event.time_zone else UTC
    data = {
        '@context': 'https://schema.org',
        '@type': {'series': 'EventSeries', 'festival': 'Festival'}.get(event.event_kind, 'Event'),
        '@id': f'urn:uuid:{event.id}',
        'url': event_url,
        'name': event.title,
        'description': event.description
        + (f'\nAccesibilidad: {event.accessibility}' if event.accessibility else ''),
        'startDate': event.starts_at.astimezone(event_zone).isoformat(),
        'eventStatus': f'https://schema.org/{event.event_status}',
        'eventAttendanceMode': f'https://schema.org/{event.attendance_mode}',
        'organizer': _organizer_schema(event, request),
        'isAccessibleForFree': event.admission_type == Event.ADMISSION_FREE,
        **(
            {'offers': _offers(event, event_url)}
            if event.event_kind == Event.KIND_OCCURRENCE
            else {}
        ),
        'subjectOf': {'@type': 'WebPage', 'url': event.source_url},
    }
    performers = [
        {
            '@type': performer.schema_type,
            '@id': f'urn:uuid:{performer.pk}',
            'name': performer.name,
            'url': performer.source_url,
        }
        for performer in public_performers(event)
    ]
    for data_performer, performer in zip(performers, public_performers(event), strict=True):
        if urls := verified_urls(performer):
            data_performer['sameAs'] = urls
    if performers:
        data['performer'] = performers
    if event.parent_id and Event.objects.public().filter(pk=event.parent_id).exists():
        data['superEvent'] = _event_reference(event.parent, request)
    if event.event_status == Event.STATUS_RESCHEDULED:
        previous = [
            item.previous_start.astimezone(event_zone).isoformat()
            for item in event.date_changes.all()
        ]
        if previous:
            data['previousStartDate'] = previous
    if event.work_id and event.work.is_public:
        data['workPerformed'] = {
            '@type': 'CreativeWork',
            '@id': f'urn:uuid:{event.work_id}',
            'name': event.work.title,
            'description': event.work.description,
            'url': event.work.source_url,
        }
    if event.work_id and event.work.is_public and (urls := verified_urls(event.work)):
        data['workPerformed']['sameAs'] = urls
    canonical_page = {
        '@type': 'WebPage',
        '@id': event_url,
        'url': event_url,
        'abstract': event.summary,
        'mainEntity': {'@type': data['@type'], '@id': data['@id']},
    }
    if description_license := license_url(event.description_license):
        canonical_page['license'] = description_license
    if event.publisher_id and event.publisher.is_verified:
        canonical_page['publisher'] = {
            '@type': 'Organization',
            '@id': f'urn:uuid:{event.publisher_id}',
            'name': event.publisher.official_name,
        }
    data['subjectOf'] = [data['subjectOf'], canonical_page]
    if event.ends_at:
        data['endDate'] = event.ends_at.astimezone(event_zone).isoformat()
    if event.language_code:
        data['inLanguage'] = event.language_code
    locations = []
    if event.place_id:
        locations.append(_place_schema(event.place, event.location_details))
    if event.online_url:
        locations.append({'@type': 'VirtualLocation', 'url': event.online_url})
    if locations:
        data['location'] = locations[0] if len(locations) == 1 else locations
    audiences = []
    for audience in event.audiences.all():
        item = {'@type': 'Audience', 'name': audience.name}
        if urls := verified_urls(audience):
            item['sameAs'] = urls
        audiences.append(item)
    if audiences:
        data['audience'] = audiences
    categories = list(event.categories.all())
    if categories:
        data['keywords'] = [category.name for category in categories]
    schedule_items = list(event.schedule_items.all())
    if schedule_items:
        data['subEvent'] = [
            {
                '@type': 'Event',
                '@id': f'{event_url}#schedule-{item.pk}',
                'name': item.title,
                'startDate': item.starts_at.astimezone(event_zone).isoformat(),
                **(
                    {'endDate': item.ends_at.astimezone(event_zone).isoformat()}
                    if item.ends_at
                    else {}
                ),
                'eventStatus': f'https://schema.org/{event.event_status}',
                'eventAttendanceMode': f'https://schema.org/{event.attendance_mode}',
                'url': event_url,
                **(
                    {'location': _schedule_place_schema(item.place)}
                    if item.has_verified_place
                    else {}
                ),
            }
            for item in schedule_items
        ]
    public_children = Event.objects.public().filter(parent=event).order_by('starts_at', 'id')[:100]
    child_refs = [_event_reference(child, request) for child in public_children]
    if child_refs:
        data['subEvent'] = data.get('subEvent', []) + child_refs
    if urls := verified_urls(event):
        data['sameAs'] = urls
    reusable_image_licenses = {Event.IMAGE_CC0, Event.IMAGE_CC_BY, Event.IMAGE_CC_BY_SA}
    if (
        event.include_image_in_open_data
        and event.image_url
        and event.image_license in reusable_image_licenses
    ):
        data['image'] = {
            '@type': 'ImageObject',
            'contentUrl': event.image_url,
            'license': license_url(event.image_license),
            'creditText': event.image_credit,
            'acquireLicensePage': event.image_source_url,
        }
    return data


def _schedule_place_schema(place):
    # Only this room's reviewed data: no parent address/coordinates as a fallback.
    data = _place_schema(place, '')
    data.pop('containedInPlace', None)
    address = {key: value for key, value in data['address'].items() if value}
    if len(address) > 1:
        data['address'] = address
    else:
        data.pop('address')
    return data


def _event_reference(event, request):
    return {
        '@type': {'series': 'EventSeries', 'festival': 'Festival'}.get(event.event_kind, 'Event'),
        '@id': f'urn:uuid:{event.pk}',
        'name': event.title,
        'url': _absolute(request, 'public-event-page', slug=event.slug),
    }

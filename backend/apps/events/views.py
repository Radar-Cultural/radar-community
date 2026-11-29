import json
from datetime import UTC
from zoneinfo import ZoneInfo

from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe

from apps.events.frontend_assets import event_map_assets
from apps.events.models import Event
from apps.events.services.microdata import render_event_microdata
from apps.events.services.public_fields import public_admission_options, public_links
from apps.events.services.public_query import public_event_queryset, public_performers
from apps.events.services.semantic import build_event_schema, license_url


def public_event_page(request, slug):
    event = get_object_or_404(public_event_queryset(), slug=slug)
    canonical_url = request.build_absolute_uri(reverse('public-event-page', kwargs={'slug': slug}))
    schema = build_event_schema(event, request)
    # JSON inside an HTML script must not contain literal tag delimiters.
    schema_json = json.dumps(schema, ensure_ascii=False).translate(
        {ord('<'): r'\u003C', ord('>'): r'\u003E', ord('&'): r'\u0026'}
    )
    image = schema.get('image')
    event_zone = ZoneInfo(event.time_zone) if event.time_zone else UTC
    with timezone.override(event_zone):
        response = render(
            request,
            'events/detail.html',
            {
                'event': event,
                'detail_map_assets': event_map_assets(request),
                'detail_tools_assets': event_map_assets(request, entry_name='src/detailTools.ts'),
                'public_performers': public_performers(event),
                'public_children': Event.objects.public()
                .filter(parent=event)
                .order_by('starts_at', 'id')[:100],
                'canonical_url': canonical_url,
                'social_image_url': request.build_absolute_uri(
                    reverse('event-social-image', kwargs={'slug': event.slug})
                ),
                'schema_json': mark_safe(schema_json),
                'description_license_url': license_url(event.description_license),
                'microdata_html': render_event_microdata(schema),
                'image': image,
                'admission_options': public_admission_options(event.admission_options),
                'event_links': public_links(event.links),
                'organizer_name': (
                    event.organizer.official_name
                    if event.organizer_id
                    else event.external_organizer_name
                ),
            },
        )
    return response

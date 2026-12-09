"""Indexable public profiles. No membership or account information is read."""

import json
from urllib.parse import urlencode

from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _
from django.views.decorators.http import require_safe

from apps.accounts.public_organizations import (
    OrganizationQueryError,
    agenda_selection,
    organization_events,
    organization_schema,
    public_website,
    verified_organizations,
)
from apps.api.serializers import EventSerializer
from apps.events.frontend_assets import event_map_assets
from apps.events.services.social import social_png


@require_safe
def public_organization_page(request, slug):
    organization = get_object_or_404(verified_organizations(), slug=slug)
    defaults = agenda_selection({})
    errors = {}
    try:
        selection = agenda_selection(request.GET)
    except OrganizationQueryError as error:
        errors = error.args[0]
        selection = defaults
    page = None
    if not errors:
        paginator = Paginator(organization_events(organization, selection), 12)
        try:
            page = paginator.page(request.GET.get('page', '1'))
        except (EmptyPage, PageNotAnInteger) as error:
            raise Http404 from error
    schema = organization_schema(organization, request)
    encoded = json.dumps(schema, ensure_ascii=False).translate(
        {ord('<'): r'\u003C', ord('>'): r'\u003E', ord('&'): r'\u0026'}
    )
    serializer = EventSerializer(context={'request': request})
    rows = [
        {
            'event': event,
            'image': serializer.get_image(event),
            'organizes': event.organizer_id == organization.pk,
            'publishes': event.publisher_id == organization.pk,
        }
        for event in page or []
    ]

    def page_url(number):
        return '?' + urlencode({**selection, 'page': number}) + '#programacion'

    return render(
        request,
        'organizations/profile.html',
        {
            'organization': organization,
            'profile_description': organization.description.strip()
            or _('Consulta la programación pública de esta organización en Radar Cultural.'),
            'website': public_website(organization.website),
            'canonical_url': schema['url'],
            'schema_json': mark_safe(encoded),
            'social_image_url': request.build_absolute_uri(
                reverse('organization-social-image', kwargs={'slug': slug})
            ),
            'tools_assets': event_map_assets(request, entry_name='src/detailTools.ts'),
            'selection': selection,
            'errors': errors,
            'agenda_page': page,
            'rows': rows,
            'previous_url': page_url(page.previous_page_number())
            if page and page.has_previous()
            else None,
            'next_url': page_url(page.next_page_number()) if page and page.has_next() else None,
            'robots': 'noindex, follow'
            if errors or selection != defaults or (page and page.number > 1)
            else 'index, follow, max-image-preview:large',
        },
        status=400 if errors else 200,
    )


@require_safe
def organization_social_image(request, slug):
    organization = get_object_or_404(verified_organizations(), slug=slug)
    response = HttpResponse(
        social_png(
            'Organizaciones',
            organization.official_name,
            'Programación pública · Radar Cultural',
            dark=request.GET.get('theme') == 'dark',
        ),
        content_type='image/png',
    )
    response['Cache-Control'] = 'no-store'
    return response

from django.conf import settings
from django.contrib import admin
from django.contrib.sitemaps.views import index as sitemap_index
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from apps.accounts.public_views import organization_social_image, public_organization_page
from apps.api.portal import contract_file, portal_page, schema_page
from apps.api.widget_views import widget_studio
from apps.events.image_views import reviewed_event_image
from apps.events.services.social import event_image, section_image
from apps.events.views import public_event_page
from radar_api.discovery import llms, platform_schema, robots
from radar_api.sitemaps import sitemaps

core_patterns = [
    path('', portal_page, name='backend-home'),
    path('robots.txt', robots, name='robots'),
    path('llms.txt', llms, name='llms'),
    path('platform.jsonld', platform_schema, name='platform-schema'),
    path('media/events/<str:key>.webp', reviewed_event_image, name='reviewed-event-image'),
    path('og/events/<slug:slug>.png', event_image, name='event-social-image'),
    path(
        'og/organizations/<slug:slug>.png',
        organization_social_image,
        name='organization-social-image',
    ),
    path('og/<slug:section>.png', section_image, name='section-social-image'),
    path('widgets/', widget_studio, name='widget-studio'),
    path('esquema/', schema_page, name='event-data-schema'),
    path('openapi.yaml', contract_file, name='api-contract'),
    path('admin/', admin.site.urls),
    path('api/v1/', include('apps.api.urls')),
    path('eventos/<slug:slug>/', public_event_page, name='public-event-page'),
    path('organizaciones/<slug:slug>/', public_organization_page, name='public-organization-page'),
    path('sitemap.xml', sitemap_index, {'sitemaps': sitemaps}, name='sitemap-index'),
    path(
        'sitemap-<section>.xml',
        sitemap,
        {'sitemaps': sitemaps},
        name='django.contrib.sitemaps.views.sitemap',
    ),
]


if settings.RADAR_INSTITUTIONAL_ENABLED:
    core_patterns.append(path('institutional/', include('radar_institutional.urls')))

urlpatterns = (
    [path(settings.BACKEND_PATH_PREFIX.lstrip('/') + '/', include(core_patterns))]
    if settings.BACKEND_PATH_PREFIX
    else core_patterns
)

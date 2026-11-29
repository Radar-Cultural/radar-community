from django import template
from django.conf import settings
from django.urls import reverse

register = template.Library()


@register.simple_tag
def frontend_origin():
    return settings.FRONTEND_ORIGIN


@register.simple_tag(takes_context=True)
def social_url(context, section='datos'):
    return context['request'].build_absolute_uri(
        reverse('section-social-image', kwargs={'section': section})
    )


@register.simple_tag(takes_context=True)
def portal_meta(context):
    request = context['request']
    route = request.resolver_match.url_name if request.resolver_match else ''
    key, title = {
        'event-data-schema': ('esquema', 'Esquema de eventos'),
        'widget-studio': ('widgets', 'Crear un widget'),
    }.get(route, ('datos', 'Datos abiertos'))
    return {
        'image': request.build_absolute_uri(
            reverse('section-social-image', kwargs={'section': key})
        ),
        'title': f'{title} | Radar Cultural',
        'canonical': request.build_absolute_uri(request.path),
    }

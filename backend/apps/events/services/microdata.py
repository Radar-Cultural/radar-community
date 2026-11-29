"""Mirror the already filtered public Schema.org projection as HTML microdata."""

from django.utils.html import format_html, format_html_join

URL_PROPERTIES = {
    'url',
    'sameAs',
    'contentUrl',
    'license',
    'acquireLicensePage',
    'eventStatus',
    'eventAttendanceMode',
    'availability',
}


def _properties(data):
    return format_html_join(
        '', '{}', [(part,) for key, value in data.items() for part in _property(key, value)]
    )


def _property(key, value):
    if key.startswith('@'):
        return []
    if isinstance(value, list):
        return [part for item in value for part in _property(key, item)]
    if isinstance(value, dict):
        identity = format_html(' itemid="{}"', value['@id']) if '@id' in value else ''
        return [
            format_html(
                '<div itemprop="{}" itemscope itemtype="https://schema.org/{}"{}>{}</div>',
                key,
                value.get('@type', 'Thing'),
                identity,
                _properties(value),
            )
        ]
    if value is None:
        return []
    text = str(value).lower() if isinstance(value, bool) else str(value)
    if key in URL_PROPERTIES:
        return [format_html('<link itemprop="{}" href="{}">', key, text)]
    return [format_html('<meta itemprop="{}" content="{}">', key, text)]


def render_event_microdata(schema):
    # No database lookup, remote context, script execution or private model field.
    # hidden avoids repeating visible text; both forms use the same public schema.
    return format_html(
        '<div hidden data-event-microdata itemscope itemtype="https://schema.org/{}" '
        'itemid="{}">{}</div>',
        schema['@type'],
        schema['@id'],
        _properties(schema),
    )

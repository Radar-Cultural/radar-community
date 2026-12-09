"""Public documentation uses allowlisted metadata, never database rows or user fields."""

from django.conf import settings
from django.http import FileResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_safe

from apps.accounts.models import OrganizationProfile
from apps.catalog.models import Audience, Category, ExternalIdentity, Place
from apps.events.models import CreativeWork, Event, EventDateChange, EventScheduleItem, Performer


def event_graph():
    definitions = [
        (
            'performer',
            Performer,
            'Artista o agrupación',
            'Identidad artística pública y revisada; no es una cuenta.',
            ['id', 'name', 'schema_type', 'source_url', 'is_public'],
        ),
        (
            'identity',
            ExternalIdentity,
            'Correspondencia externa',
            'Un candidato no se exporta. Sólo una identidad verificada puede aparecer como sameAs.',
            [
                'id',
                'qid',
                'place',
                'organization',
                'work',
                'performer',
                'event',
                'audience',
                'state',
                'source_url',
                'checked_at',
            ],
        ),
        (
            'work',
            CreativeWork,
            'Obra',
            'La obra opcional que se interpreta en una función.',
            ['id', 'title', 'description', 'source_url', 'is_public'],
        ),
        (
            'place',
            Place,
            'Lugar',
            'Cada función tiene su sede y zona horaria; una gira puede cambiar de sede.',
            ['id', 'name', 'parent', 'address', 'country_code', 'latitude', 'longitude'],
        ),
        (
            'organization',
            OrganizationProfile,
            'Organización',
            (
                'Identidad pública: puede organizar el evento '
                'o publicar su ficha con atribución separada.'
            ),
            ['id', 'official_name', 'website', 'is_verified'],
        ),
        (
            'event',
            Event,
            'Evento',
            (
                'Una tabla para series, festivales y funciones. parent enlaza la agrupación; cada '
                'función conserva sus fechas, sede y entradas.'
            ),
            [
                'id',
                'slug',
                'event_kind',
                'parent',
                'work',
                'starts_at',
                'ends_at',
                'time_zone',
                'event_status',
                'place',
                'organizer',
                'publisher',
                'source_url',
                'description_license',
                'accessibility',
                'admission_options',
            ],
        ),
        (
            'schedule',
            EventScheduleItem,
            'Programa interno',
            (
                'Actividades dentro de una función. Una actividad con sede o entrada propia debe '
                'tener ficha Event.'
            ),
            ['event', 'title', 'starts_at', 'ends_at', 'position'],
        ),
        (
            'dates',
            EventDateChange,
            'Cambios de fecha',
            'Conserva fechas anteriores al reprogramar una función.',
            ['event', 'previous_start', 'new_start', 'changed_at'],
        ),
        (
            'category',
            Category,
            'Categoría',
            'Clasificación compartida para búsqueda y descubrimiento.',
            ['id', 'name', 'slug', 'schema_type'],
        ),
        (
            'audience',
            Audience,
            'Público objetivo',
            'A quién está dirigida la actividad; no son personas registradas.',
            ['id', 'name', 'slug'],
        ),
    ]
    nodes = []
    for key, model, title, description, fields in definitions:
        nodes.append(
            {
                'id': key,
                'title': title,
                'model': model.__name__,
                'description': description,
                'fields': [
                    {'name': field, 'type': model._meta.get_field(field).get_internal_type()}
                    for field in fields
                ],
                'kind': 'model',
            }
        )
    nodes += [
        {
            'id': 'schema',
            'title': 'Schema.org',
            'model': 'JSON-LD · RDF',
            'kind': 'external',
            'description': (
                'Representación pública de los eventos aprobados. '
                'Event, EventSeries y Festival son tipos del vocabulario; '
                'no son tablas ni copias de la base.'
            ),
            'fields': [
                {'name': field, 'type': 'Propiedad Schema.org'}
                for field in [
                    'subEvent / superEvent',
                    'workPerformed',
                    'offers',
                    'eventStatus',
                    'previousStartDate',
                ]
            ],
        },
        {
            'id': 'wikidata',
            'title': 'Wikidata',
            'model': 'Identidad externa · QID',
            'kind': 'external',
            'description': (
                'Un QID identifica una entidad externa. '
                'La conciliación requiere confirmar identidad y procedencia; '
                'no publica ni modifica eventos en Wikidata.'
            ),
            'fields': [
                {'name': 'UUID de Radar', 'type': 'Identidad canónica'},
                {'name': 'QID', 'type': 'Referencia externa'},
            ],
        },
    ]
    edges = [
        {'from': key, 'to': 'event', 'label': label, 'flow': 'catalog'}
        for key, label in [
            ('work', '1 → N'),
            ('performer', 'N ↔ N'),
            ('place', '1 → N'),
            ('organization', 'organiza / publica · 1 → N'),
            ('category', 'N ↔ N'),
            ('audience', 'N ↔ N'),
        ]
    ] + [
        {'from': 'event', 'to': 'schedule', 'label': '1 → N', 'flow': 'editorial'},
        {'from': 'event', 'to': 'dates', 'label': '1 → N', 'flow': 'editorial'},
        {'from': 'event', 'to': 'schema', 'label': 'lectura pública', 'flow': 'export'},
        {'from': 'wikidata', 'to': 'identity', 'label': 'candidatos', 'flow': 'identity'},
    ]
    edges.extend(
        {'from': 'identity', 'to': target, 'label': '0..1 verificada', 'flow': 'identity'}
        for target in ['place', 'organization', 'work', 'performer', 'event', 'audience']
    )
    return {'nodes': nodes, 'edges': edges}


@require_safe
def schema_page(request):
    return render(request, 'api/schema.html', {'graph': event_graph()})


@require_safe
def portal_page(request):
    institutional_url = (
        reverse('radar_institutional:home') if settings.RADAR_INSTITUTIONAL_ENABLED else None
    )
    endpoints = [
        ('Eventos', 'event-list', 'Catálogo paginado de eventos aprobados.'),
        ('Lugares', 'place-list', 'Sedes y ubicaciones públicas.'),
        ('Organizaciones', 'organization-list', 'Organizaciones verificadas.'),
        ('Categorías', 'category-list', 'Clasificación cultural.'),
        ('Públicos', 'audience-list', 'Audiencias de las actividades.'),
        ('Widgets', 'widget-config', 'Configuración validada y widget público incrustable.'),
        (
            'Archivo JSON-LD',
            'public-event-export',
            'Descarga paginada del catálogo público, con procedencia y derechos por componente.',
        ),
        ('Estado', 'status', 'Disponibilidad del servicio.'),
    ]
    return render(
        request,
        'api/portal.html',
        {
            'institutional_url': institutional_url,
            'endpoints': [
                {'title': title, 'url': reverse(route), 'description': description}
                for title, route, description in endpoints
            ],
        },
    )


@require_safe
def contract_file(request):
    return FileResponse(
        (settings.BASE_DIR / 'openapi.yaml').open('rb'),
        content_type='application/yaml',
        as_attachment=True,
        filename='radar-openapi.yaml',
    )

"""Bounded live catalogue files. Absence from a page never means withdrawal."""

from urllib.parse import urlencode
from uuid import UUID

from django.core import signing
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.events.services.public_query import public_event_queryset
from apps.events.services.semantic import build_event_schema

from .renderers import JsonLdRenderer

CURSOR_SALT = 'radar-public-export-v1'


class PublicEventExportView(APIView):
    permission_classes = (AllowAny,)
    renderer_classes = (JsonLdRenderer,)
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        if set(request.query_params) - {'page_size', 'cursor'} or any(
            len(request.query_params.getlist(key)) != 1 for key in request.query_params
        ):
            raise ValidationError('Usa únicamente un page_size y un cursor.')
        size_raw = request.query_params.get('page_size', '20')
        if not size_raw.isascii() or not size_raw.isdigit() or len(size_raw) > 2:
            raise ValidationError({'page_size': 'Usa un entero entre 1 y 50.'})
        size = int(size_raw)
        if not 1 <= size <= 50:
            raise ValidationError({'page_size': 'Usa un entero entre 1 y 50.'})
        origin = request.build_absolute_uri(reverse('public-event-export'))
        queryset = public_event_queryset().order_by('id')
        cursor = request.query_params.get('cursor', '')
        if cursor:
            if len(cursor) > 1024:
                raise ValidationError({'cursor': 'Cursor inválido o caducado.'})
            try:
                data = signing.loads(cursor, salt=CURSOR_SALT, max_age=3600)
                if data['origin'] != origin:
                    raise ValueError
                if 'page_size' in request.query_params and size != data['size']:
                    raise ValueError
                size = data['size']
                if type(size) is not int or not 1 <= size <= 50:
                    raise ValueError
                queryset = queryset.filter(id__gt=UUID(data['after']))
            except (signing.BadSignature, ValueError, KeyError, TypeError) as error:
                raise ValidationError({'cursor': 'Cursor inválido o caducado.'}) from error
        events = list(queryset[: size + 1])
        next_url = None
        if len(events) > size:
            events = events[:size]
            token = signing.dumps(
                {'origin': origin, 'after': str(events[-1].pk), 'size': size},
                salt=CURSOR_SALT,
                compress=True,
            )
            next_url = origin + '?' + urlencode({'cursor': token})
        response = Response(
            {
                '@context': ['https://schema.org', {'hydra': 'http://www.w3.org/ns/hydra/core#'}],
                '@type': 'DataFeed',
                '@id': origin,
                'identifier': 'radar-public-events-v1',
                'dateCreated': timezone.now().isoformat(),
                'description': (
                    'Página viva del catálogo público. No es una instantánea completa ni una '
                    'señal de retirada. Revisa la procedencia y los derechos de cada texto e '
                    'imagen; no se concede una licencia global sobre todos los componentes.'
                ),
                'dataFeedElement': [
                    {
                        '@type': 'DataFeedItem',
                        'dateModified': event.updated_at.isoformat(),
                        'item': build_event_schema(event, request),
                    }
                    for event in events
                ],
                'hydra:view': {
                    '@id': request.build_absolute_uri(),
                    '@type': 'hydra:PartialCollectionView',
                    'hydra:itemsPerPage': size,
                    'hydra:next': next_url,
                },
            }
        )
        response['Content-Disposition'] = 'attachment; filename="radar-events-page.jsonld"'
        response['X-Content-Type-Options'] = 'nosniff'
        response['Cache-Control'] = 'no-store'
        if next_url:
            response['Link'] = f'<{next_url}>; rel="next"'
        return response

from datetime import timedelta
from html import escape
from urllib.parse import urlencode
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db.models import Case, IntegerField, When
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.decorators import method_decorator
from django.utils.formats import date_format
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.decorators.http import require_safe
from rest_framework import permissions, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.renderers import TemplateHTMLRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category, Place
from apps.events.models import Event

from .serializers import EventSerializer
from .views import EventViewSet


class WidgetInput(serializers.Serializer):
    limit = serializers.IntegerField(min_value=1, max_value=12, default=6)
    days = serializers.IntegerField(min_value=1, max_value=90, default=30)
    q = serializers.CharField(max_length=120, required=False)
    category = serializers.RegexField(r'^[-a-zA-Z0-9_]+$', max_length=180, required=False)
    place = serializers.UUIDField(required=False)
    attendance_mode = serializers.ChoiceField(choices=Event.ATTENDANCE_CHOICES, required=False)
    layout = serializers.ChoiceField(choices=('list', 'grid'), default='list')
    theme = serializers.ChoiceField(choices=('auto', 'light', 'dark'), default='auto')
    images = serializers.BooleanField(default=False)
    event_ids = serializers.CharField(max_length=443, required=False, allow_blank=True)

    def validate_event_ids(self, value):
        try:
            ids = [str(UUID(item.strip())) for item in value.split(',')] if value else []
        except (ValueError, AttributeError) as error:
            raise serializers.ValidationError(
                'Selecciona identificadores de eventos válidos.'
            ) from error
        if len(ids) > 12 or len(ids) != len(set(ids)):
            raise serializers.ValidationError('Selecciona hasta 12 eventos diferentes.')
        return ids


def widget_configuration(request):
    allowed = set(WidgetInput().fields) | {'format'}
    if set(request.query_params) - allowed:
        raise ValidationError({'query': 'Usa únicamente los parámetros del widget documentados.'})
    serializer = WidgetInput(data=request.query_params)
    serializer.is_valid(raise_exception=True)
    config = serializer.validated_data
    if config.get('place'):
        config['place'] = str(config['place'])
    return config


def widget_embed(request, config):
    params = {
        key: ','.join(value)
        if isinstance(value, list)
        else (str(value).lower() if isinstance(value, bool) else value)
        for key, value in config.items()
    }
    url = request.build_absolute_uri(reverse('widget-preview') + '?' + urlencode(params))
    code = (
        f'<iframe src="{escape(url, quote=True)}" title="Agenda cultural de Radar" '
        'loading="lazy" sandbox="allow-popups allow-popups-to-escape-sandbox" '
        'referrerpolicy="no-referrer" width="100%" height="600"></iframe>'
    )
    return {'version': 1, 'config': config, 'embed_url': url, 'embed_code': code}


def widget_events(config):
    now = timezone.now()
    filters = {
        key: config[key] for key in ('q', 'category', 'place', 'attendance_mode') if key in config
    }
    filters.update(
        {
            'event_kind': Event.KIND_OCCURRENCE,
            'not_finished_at': now.isoformat(),
            'to': (now + timedelta(days=config['days'])).isoformat(),
        }
    )
    queryset = (
        EventViewSet()
        .get_queryset(params=filters)
        .exclude(event_status__in=(Event.STATUS_CANCELLED, Event.STATUS_POSTPONED))
    )
    if ids := config.get('event_ids'):
        queryset = queryset.filter(pk__in=ids).order_by(
            Case(
                *[When(pk=pk, then=index) for index, pk in enumerate(ids)],
                output_field=IntegerField(),
            ),
            'id',
        )
    return queryset


class WidgetConfigView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        return Response(widget_embed(request, widget_configuration(request)))


@require_safe
def widget_studio(request):
    data = request.GET.copy()
    if 'event_ids' in data:
        data['event_ids'] = ','.join(data.getlist('event_ids'))
    for key in ('q', 'category', 'place', 'attendance_mode'):
        if data.get(key) == '':
            data.pop(key)
    serializer = WidgetInput(data=data)
    valid = serializer.is_valid()
    config = serializer.validated_data if valid else WidgetInput(data={})
    if not valid:
        config.is_valid(raise_exception=True)
        config = config.validated_data
    if config.get('place'):
        config['place'] = str(config['place'])
    selected = config.get('event_ids', [])
    selection_filters = {key: value for key, value in config.items() if key != 'event_ids'}
    choices = list(
        widget_events(selection_filters)
        .select_related(None)
        .prefetch_related(None)
        .only('id', 'title', 'starts_at')[:50]
    )
    # Keep an already selected public event visible even beyond the initial 50 choices.
    known = {str(event.pk) for event in choices}
    if extra := [pk for pk in selected if pk not in known]:
        choices.extend(widget_events(config).filter(pk__in=extra))
    response = render(
        request,
        'api/widget_studio.html',
        {
            **widget_embed(request, config),
            'errors': serializer.errors if not valid else {},
            'event_choices': choices,
            'category_choices': Category.objects.filter(is_active=True).order_by('name')[:80],
            'place_choices': Place.objects.filter(is_active=True).order_by('name')[:100],
            'attendance_choices': Event.ATTENDANCE_CHOICES,
            'layouts': [('list', 'Lista'), ('grid', 'Cuadrícula')],
            'themes': [('auto', 'Del dispositivo'), ('light', 'Claro'), ('dark', 'Oscuro')],
        },
        status=200 if valid else 400,
    )
    response['Cache-Control'] = 'no-store'
    return response


class WidgetPreviewView(EventViewSet):
    authentication_classes = ()
    renderer_classes = (TemplateHTMLRenderer,)

    @method_decorator(xframe_options_exempt)
    def preview(self, request):
        config = widget_configuration(request)
        queryset = widget_events(config)[: config['limit']]
        events = EventSerializer(queryset, many=True, context={'request': request}).data
        for event in events:
            start = parse_datetime(event['starts_at'])
            zone = ZoneInfo(event['time_zone'] or 'UTC')
            event['display_start'] = date_format(start.astimezone(zone), 'j N Y, H:i')
        response = Response(
            {'events': events, 'config': config, 'portal_url': reverse('backend-home')},
            template_name='api/widget.html',
        )
        response['Cache-Control'] = 'no-store'
        response['Referrer-Policy'] = 'no-referrer'
        response['Permissions-Policy'] = 'geolocation=(), camera=(), microphone=()'
        response['Content-Security-Policy'] = (
            "default-src 'none'; style-src 'self'; font-src 'self'; "
            "img-src https: http:; base-uri 'none'; form-action 'none'; frame-ancestors *"
        )
        return response

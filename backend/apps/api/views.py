import re
from uuid import UUID

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.dateparse import parse_datetime
from rest_framework import permissions, viewsets
from rest_framework.decorators import action, api_view, permission_classes, renderer_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.public_organizations import (
    OrganizationQueryError,
    agenda_selection,
    organization_events,
    organization_schema,
    verified_organizations,
)
from apps.catalog.models import Audience, Category, Place
from apps.events.models import Event
from apps.events.services.calendar import render_event_calendar
from apps.events.services.public_query import public_event_queryset
from apps.events.services.rdf import render_event_rdf
from apps.events.services.semantic import build_event_schema

from .renderers import CalendarRenderer, JsonLdRenderer, RdfXmlRenderer
from .serializers import (
    AudienceSerializer,
    CategorySerializer,
    EventSerializer,
    OrganizationSerializer,
    PlaceSerializer,
)


class PublicReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (permissions.AllowAny,)
    http_method_names = ('get', 'head', 'options')


class CategoryViewSet(PublicReadOnlyViewSet):
    serializer_class = CategorySerializer
    queryset = Category.objects.filter(is_active=True).order_by('sort_order', 'name')


class AudienceViewSet(PublicReadOnlyViewSet):
    serializer_class = AudienceSerializer
    queryset = Audience.objects.filter(is_active=True).order_by('sort_order', 'name')


class PlaceViewSet(PublicReadOnlyViewSet):
    serializer_class = PlaceSerializer

    def get_queryset(self):
        queryset = Place.objects.filter(is_active=True).order_by('name')
        query = self.request.query_params.get('q', '').strip()
        if len(query) > 120:
            raise ValidationError({'q': 'La búsqueda no puede exceder 120 caracteres.'})
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(address__icontains=query)
                | Q(locality__icontains=query)
                | Q(region__icontains=query)
                | Q(aliases__name__icontains=query)
            ).distinct()
        return queryset


class OrganizationViewSet(PublicReadOnlyViewSet):
    serializer_class = OrganizationSerializer
    lookup_field = 'slug'

    def get_queryset(self):
        queryset = verified_organizations()
        if getattr(self, 'action', None) != 'list':
            return queryset
        query = self.request.query_params.get('q', '').strip()
        if len(query) > 120:
            raise ValidationError({'q': 'La búsqueda no puede exceder 120 caracteres.'})
        if query:
            queryset = queryset.filter(
                Q(official_name__icontains=query) | Q(description__icontains=query)
            )
        return queryset

    @action(detail=True, methods=['get'])
    def events(self, request, slug=None):
        organization = self.get_object()
        try:
            selection = agenda_selection(request.query_params)
        except OrganizationQueryError as error:
            raise ValidationError(error.args[0]) from error
        page = self.paginate_queryset(organization_events(organization, selection))
        return self.get_paginated_response(
            EventSerializer(page, many=True, context={'request': request}).data
        )

    @action(
        detail=True,
        methods=['get'],
        renderer_classes=[JsonLdRenderer],
        url_path='schema',
        url_name='schema',
    )
    def linked_data(self, request, slug=None):
        return Response(organization_schema(self.get_object(), request))


class EventViewSet(PublicReadOnlyViewSet):
    serializer_class = EventSerializer
    lookup_field = 'slug'

    def get_queryset(self, params=None):
        queryset = public_event_queryset().order_by('starts_at', 'title')
        params = self.request.query_params if params is None else params
        if kind := params.get(
            'event_kind', 'occurrence' if getattr(self, 'action', None) == 'list' else ''
        ).strip():
            if kind not in dict(Event.KIND_CHOICES):
                raise ValidationError({'event_kind': 'Usa occurrence, series o festival.'})
            queryset = queryset.filter(event_kind=kind)
        if parent := params.get('parent', '').strip():
            try:
                parent_id = UUID(parent)
            except ValueError as error:
                raise ValidationError({'parent': 'Usa un UUID válido.'}) from error
            queryset = queryset.filter(parent_id=parent_id)
        if selection := params.get('event_ids', '').strip():
            if len(selection) > 443:
                raise ValidationError({'event_ids': 'Selecciona hasta 12 UUID distintos.'})
            try:
                selected_ids = [UUID(value.strip()) for value in selection.split(',')]
            except ValueError as error:
                raise ValidationError(
                    {'event_ids': 'Usa UUID válidos separados por comas.'}
                ) from error
            if len(selected_ids) > 12 or len(selected_ids) != len(set(selected_ids)):
                raise ValidationError({'event_ids': 'Selecciona hasta 12 UUID distintos.'})
            queryset = queryset.filter(pk__in=selected_ids)
        query = params.get('q', '').strip()
        if len(query) > 120:
            raise ValidationError({'q': 'La búsqueda no puede exceder 120 caracteres.'})
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(summary__icontains=query)
                | Q(description__icontains=query)
            )
        if category := self._slug_filter(params, 'category', 180):
            queryset = queryset.filter(categories__slug=category)
        if audience := self._slug_filter(params, 'audience', 180):
            queryset = queryset.filter(audiences__slug=audience)
        if place := params.get('place', '').strip():
            if len(place) > 36:
                raise ValidationError({'place': 'Usa un UUID válido para el lugar.'})
            try:
                place_id = UUID(place)
            except ValueError as error:
                raise ValidationError({'place': 'Usa un UUID válido para el lugar.'}) from error
            queryset = queryset.filter(place_id=place_id)
        start = params.get('from', '').strip()
        end = params.get('to', '').strip()
        start_at = self._parse_datetime(start, 'from') if start else None
        end_at = self._parse_datetime(end, 'to') if end else None
        if start_at and end_at and end_at < start_at:
            raise ValidationError({'to': 'Debe ser igual o posterior a from.'})
        if start_at:
            queryset = queryset.filter(starts_at__gte=start_at)
        if not_finished_at := params.get('not_finished_at', '').strip():
            instant = self._parse_datetime(not_finished_at, 'not_finished_at')
            queryset = queryset.filter(
                Q(starts_at__gte=instant)
                | Q(ends_at__gte=instant)
                | Q(schedule_items__starts_at__gte=instant)
                | Q(schedule_items__ends_at__gte=instant)
            )
        if end_at:
            queryset = queryset.filter(starts_at__lte=end_at)
        if updated_since := params.get('updated_since', '').strip():
            queryset = queryset.filter(
                updated_at__gte=self._parse_datetime(updated_since, 'updated_since')
            )
        if organizer := self._slug_filter(params, 'organizer', 280):
            queryset = queryset.filter(organizer__slug=organizer, organizer__is_verified=True)
        if (has_image := params.get('has_image')) is not None:
            value = has_image.strip().lower()
            if value not in {'true', 'false'}:
                raise ValidationError({'has_image': 'Usa true o false.'})
            image_available = (
                Q(include_image_in_open_data=True)
                & ~Q(image_url='')
                & Q(image_license__in=(Event.IMAGE_CC0, Event.IMAGE_CC_BY, Event.IMAGE_CC_BY_SA))
            )
            queryset = (
                queryset.filter(image_available)
                if value == 'true'
                else queryset.exclude(image_available)
            )
        if status := params.get('status', '').strip():
            allowed_statuses = {value for value, _label in Event.STATUS_CHOICES}
            if status not in allowed_statuses:
                raise ValidationError({'status': 'Usa un estado Schema.org permitido.'})
            queryset = queryset.filter(event_status=status)
        if attendance_mode := params.get('attendance_mode', '').strip():
            allowed_modes = {value for value, _label in Event.ATTENDANCE_CHOICES}
            if attendance_mode not in allowed_modes:
                raise ValidationError({'attendance_mode': 'Usa una modalidad permitida.'})
            queryset = queryset.filter(attendance_mode=attendance_mode)
        ordering = params.get('ordering', 'starts_at').strip()
        allowed_ordering = {'starts_at', '-starts_at', 'updated_at', '-updated_at'}
        if ordering not in allowed_ordering:
            raise ValidationError({'ordering': 'Usa un orden permitido por el contrato.'})
        return queryset.distinct().order_by(ordering, 'id')

    @action(detail=False, methods=['get'])
    def discover(self, request):
        from .discovery import discovery_response

        return discovery_response(self)

    @action(detail=True, methods=['get'])
    def occurrences(self, request, slug=None):
        parent = get_object_or_404(Event.objects.public(), slug=slug)
        ids = [parent.pk]
        descendant_ids = []
        for _ in range(3):
            ids = list(
                Event.objects.public().filter(parent_id__in=ids).values_list('pk', flat=True)
            )
            descendant_ids.extend(ids)
        queryset = self.get_queryset().filter(
            pk__in=descendant_ids, event_kind=Event.KIND_OCCURRENCE
        )
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @staticmethod
    def _slug_filter(params, field, max_length):
        value = params.get(field, '').strip()
        if value and (len(value) > max_length or not re.fullmatch(r'[-a-zA-Z0-9_]+', value)):
            raise ValidationError({field: 'Usa un slug ASCII válido y dentro del límite.'})
        return value

    @staticmethod
    def _parse_datetime(value, field):
        if len(value) > 64:
            raise ValidationError({field: 'La fecha y hora supera 64 caracteres.'})
        try:
            parsed = parse_datetime(value)
        except (ValueError, OverflowError) as error:
            raise ValidationError({field: 'Usa una fecha y hora ISO 8601 existente.'}) from error
        if parsed is None:
            raise ValidationError({field: 'Usa una fecha y hora válida en formato ISO 8601.'})
        if parsed.utcoffset() is None:
            raise ValidationError({field: 'Incluye la zona horaria: Z o un offset ISO 8601.'})
        return parsed


@api_view(['GET', 'HEAD'])
@permission_classes([permissions.AllowAny])
def status_view(_request):
    return Response({'status': 'ok', 'service': 'radar-cultural-api', 'version': 'v1'})


def _public_event(slug):
    queryset = public_event_queryset()
    return get_object_or_404(queryset, slug=slug)


@api_view(['GET', 'HEAD'])
@permission_classes([permissions.AllowAny])
@renderer_classes([JsonLdRenderer])
def event_schema_view(request, slug):
    return Response(build_event_schema(_public_event(slug), request))


@api_view(['GET', 'HEAD'])
@permission_classes([permissions.AllowAny])
@renderer_classes([RdfXmlRenderer])
def event_rdf_view(request, slug):
    content = render_event_rdf(build_event_schema(_public_event(slug), request))
    return Response(content)


@api_view(['GET', 'HEAD'])
@permission_classes([permissions.AllowAny])
@renderer_classes([CalendarRenderer])
def event_calendar_view(request, slug):
    event = _public_event(slug)
    from apps.events.services.calendar import render_series_calendar

    if event.event_kind == Event.KIND_OCCURRENCE:
        event_url = request.build_absolute_uri(
            reverse('public-event-page', kwargs={'slug': event.slug})
        )
        content = render_event_calendar(event, event_url)
    else:
        content = render_series_calendar(event, request)
    response = Response(content)
    response['Content-Disposition'] = f'inline; filename="{event.slug}.ics"'
    return response

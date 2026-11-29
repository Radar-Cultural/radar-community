import math
from datetime import timedelta

from django.db.models import F, FloatField, Q, Value
from django.db.models.functions import ACos, Cast, Cos, Greatest, Least, Radians, Sin
from django.utils import timezone
from rest_framework import permissions
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from apps.events.models import Event

from .pagination import RadarPagination
from .serializers import EventSerializer
from .views import EventViewSet

EARTH_RADIUS_KM = 6371.0088


class NearbyEventsView(APIView):
    permission_classes = (permissions.AllowAny,)
    http_method_names = ('get', 'head', 'options')

    @staticmethod
    def number(request, key, *, minimum, maximum, default=None):
        raw = request.query_params.get(key)
        if raw is None and default is not None:
            return default
        try:
            value = float(raw)
        except (TypeError, ValueError) as error:
            raise ValidationError({key: 'Indica un número válido.'}) from error
        if not math.isfinite(value) or value < minimum or value > maximum:
            raise ValidationError({key: f'Usa un valor entre {minimum} y {maximum}.'})
        return value

    def get(self, request):
        lat = self.number(request, 'lat', minimum=-90, maximum=90)
        lon = self.number(request, 'lon', minimum=-180, maximum=180)
        radius = self.number(request, 'radius_km', minimum=1, maximum=500, default=50)
        now = timezone.now()
        start = (
            EventViewSet._parse_datetime(request.query_params['from'], 'from')
            if 'from' in request.query_params
            else now
        )
        try:
            end = (
                EventViewSet._parse_datetime(request.query_params['to'], 'to')
                if 'to' in request.query_params
                else start + timedelta(days=30)
            )
        except OverflowError as error:
            raise ValidationError(
                {'to': 'La ventana supera el rango de fechas admitido.'}
            ) from error
        if end < start or end - start > timedelta(days=90):
            raise ValidationError({'to': 'La ventana debe durar entre 0 y 90 días.'})
        proximity_order = request.query_params.get('proximity_order', 'starts_at')
        if proximity_order not in {'starts_at', 'distance'}:
            raise ValidationError({'proximity_order': 'Usa starts_at o distance.'})
        catalog = EventViewSet()
        catalog.request = request
        catalog.action = 'list'
        catalog_filters = {
            key: request.query_params[key]
            for key in ('q', 'category', 'attendance_mode')
            if key in request.query_params
        }

        angular_radius = radius / EARTH_RADIUS_KM
        lat_delta = math.degrees(angular_radius)
        lower_lat = max(-90, lat - lat_delta)
        upper_lat = min(90, lat + lat_delta)
        queryset = (
            catalog.get_queryset(params=catalog_filters)
            .filter(event_kind=Event.KIND_OCCURRENCE)
            .filter(
                starts_at__lte=end,
                place__is_active=True,
                place__latitude__isnull=False,
                place__longitude__isnull=False,
                place__latitude__gte=lower_lat,
                place__latitude__lte=upper_lat,
            )
        )
        queryset = queryset.filter(
            Q(starts_at__gte=start)
            | Q(ends_at__gte=start)
            | Q(schedule_items__starts_at__gte=start)
            | Q(schedule_items__ends_at__gte=start)
        ).distinct()
        if lower_lat > -90 and upper_lat < 90:
            # The equirectangular approximation underestimates this box at high
            # latitudes and can remove points inside the final great-circle radius.
            longitude_ratio = math.sin(angular_radius) / math.cos(math.radians(lat))
            lon_delta = math.degrees(math.asin(min(1.0, max(0.0, longitude_ratio))))
            if lon_delta < 180:
                lower_lon = lon - lon_delta
                upper_lon = lon + lon_delta
                if lower_lon < -180:
                    queryset = queryset.filter(
                        Q(place__longitude__gte=lower_lon + 360)
                        | Q(place__longitude__lte=upper_lon)
                    )
                elif upper_lon > 180:
                    queryset = queryset.filter(
                        Q(place__longitude__gte=lower_lon)
                        | Q(place__longitude__lte=upper_lon - 360)
                    )
                else:
                    queryset = queryset.filter(
                        place__longitude__gte=lower_lon, place__longitude__lte=upper_lon
                    )

        place_lat = Radians(Cast(F('place__latitude'), FloatField()))
        place_lon = Radians(Cast(F('place__longitude'), FloatField()))
        latitude = Radians(Value(lat))
        longitude = Radians(Value(lon))
        cosine = Cos(latitude) * Cos(place_lat) * Cos(place_lon - longitude) + Sin(latitude) * Sin(
            place_lat
        )
        distance = Value(EARTH_RADIUS_KM) * ACos(Least(Value(1.0), Greatest(Value(-1.0), cosine)))
        queryset = (
            queryset.annotate(distance_km=distance)
            .filter(distance_km__lte=radius)
            .order_by(
                *(
                    ('distance_km', 'starts_at', 'id')
                    if proximity_order == 'distance'
                    else ('starts_at', 'distance_km', 'id')
                )
            )
        )
        paginator = RadarPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        data = EventSerializer(page, many=True, context={'request': request}).data
        for item, event in zip(data, page, strict=True):
            item['distance_km'] = round(event.distance_km, 2)
        return paginator.get_paginated_response(data)

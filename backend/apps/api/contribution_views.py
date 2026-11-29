from datetime import datetime

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import permissions, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import OrganizationMembership, OrganizationProfile, User
from apps.catalog.models import Category, Place
from apps.events.models import (
    Event,
    EventPublicationDecision,
    PublicationAcceptance,
    lock_event_writes,
)
from apps.events.validators import MAX_ADMISSION_OPTIONS, validate_iana_time_zone

from .pagination import RadarPagination


class DraftPlaceInput(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    address = serializers.CharField(max_length=500, required=False, allow_blank=True)
    locality = serializers.CharField(max_length=160, required=False, allow_blank=True)
    region = serializers.CharField(max_length=160, required=False, allow_blank=True)
    country_code = serializers.RegexField(r'^[A-Za-z]{2}$')
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, min_value=-90, max_value=90)
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, min_value=-180, max_value=180
    )


def drafts_for_user(user):
    publishers = OrganizationMembership.objects.filter(
        user=user, is_active=True, organization__is_verified=True
    ).values_list('organization_id', flat=True)
    return Event.objects.filter(
        Q(created_by=user, publisher__isnull=True) | Q(publisher_id__in=publishers)
    ).exclude(publication_status=Event.PUBLICATION_ARCHIVED)


class OffsetDateTimeField(serializers.DateTimeField):
    """Require an actual instant instead of guessing the server timezone."""

    def to_internal_value(self, data):
        parsed = data if isinstance(data, datetime) else None
        if isinstance(data, str):
            if len(data) > 64:
                raise serializers.ValidationError('La fecha y hora supera 64 caracteres.')
            try:
                parsed = parse_datetime(data)
            except (ValueError, OverflowError) as error:
                raise serializers.ValidationError(
                    'Indica una fecha y hora ISO 8601 válida.'
                ) from error
        if parsed is not None and timezone.is_naive(parsed):
            raise serializers.ValidationError('Incluye Z o un desfase horario ISO 8601 explícito.')
        return super().to_internal_value(data)


class EventDraftInput(serializers.Serializer):
    publisher_id = serializers.UUIDField(required=False, allow_null=True)
    organizer_id = serializers.UUIDField(required=False, allow_null=True)
    event_kind = serializers.ChoiceField(choices=Event.KIND_CHOICES, required=False)
    parent_id = serializers.UUIDField(required=False, allow_null=True)
    contribution_role = serializers.ChoiceField(choices=Event.CONTRIBUTION_CHOICES, required=False)
    external_organizer_name = serializers.CharField(
        max_length=255, required=False, allow_blank=True
    )
    language_code = serializers.CharField(max_length=35, required=False, allow_blank=True)
    accessibility = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    title = serializers.CharField(max_length=255)
    summary = serializers.CharField(max_length=500)
    description = serializers.CharField(max_length=10_000)
    starts_at = OffsetDateTimeField()
    ends_at = OffsetDateTimeField(required=False, allow_null=True)
    time_zone = serializers.CharField(max_length=64)
    attendance_mode = serializers.ChoiceField(choices=Event.ATTENDANCE_CHOICES)
    place = DraftPlaceInput(required=False, allow_null=True)
    location_details = serializers.CharField(max_length=500, required=False, allow_blank=True)
    online_url = serializers.URLField(required=False, allow_blank=True)
    source_url = serializers.URLField()
    admission_type = serializers.ChoiceField(choices=Event.ADMISSION_CHOICES, required=False)
    admission_options = serializers.ListField(
        child=serializers.DictField(), required=False, max_length=MAX_ADMISSION_OPTIONS
    )
    category_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, max_length=8
    )

    def validate_time_zone(self, value):
        try:
            validate_iana_time_zone(value)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        return value

    def validate(self, attrs):
        mode = attrs['attendance_mode']
        if (
            attrs.get('event_kind', Event.KIND_OCCURRENCE) == Event.KIND_OCCURRENCE
            and mode in (Event.ATTENDANCE_OFFLINE, Event.ATTENDANCE_MIXED)
            and not attrs.get('place')
        ):
            raise serializers.ValidationError({'place': 'Indica el lugar del evento.'})
        if (
            attrs.get('event_kind', Event.KIND_OCCURRENCE) == Event.KIND_OCCURRENCE
            and mode in (Event.ATTENDANCE_ONLINE, Event.ATTENDANCE_MIXED)
            and not attrs.get('online_url')
        ):
            raise serializers.ValidationError(
                {'online_url': 'Indica el enlace del evento en línea.'}
            )
        if attrs.get('ends_at') and attrs['ends_at'] < attrs['starts_at']:
            raise serializers.ValidationError({'ends_at': 'Debe ser posterior al inicio.'})
        category_ids = attrs.get('category_ids', [])
        if category_ids and Category.objects.filter(
            id__in=category_ids, is_active=True
        ).count() != len(set(category_ids)):
            raise serializers.ValidationError({'category_ids': 'Selecciona categorías activas.'})
        if attrs.get('parent_id'):
            user = self.context['request'].user
            if (
                not drafts_for_user(user)
                .filter(pk=attrs['parent_id'])
                .exclude(event_kind=Event.KIND_OCCURRENCE)
                .exists()
            ):
                raise serializers.ValidationError({'parent_id': 'Selecciona una serie propia.'})
        if (
            attrs.get('contribution_role') == Event.CONTRIBUTION_PUBLIC_SOURCE
            and not attrs.get('organizer_id')
            and not attrs.get('external_organizer_name', '').strip()
        ):
            raise serializers.ValidationError(
                {'external_organizer_name': 'Identifica al organizador real citado en la fuente.'}
            )
        user = self.context['request'].user
        if (
            attrs.get('publisher_id')
            and not OrganizationMembership.objects.filter(
                organization_id=attrs['publisher_id'],
                organization__is_verified=True,
                user=user,
                is_active=True,
            ).exists()
        ):
            raise serializers.ValidationError(
                {'publisher_id': 'Selecciona una organización verificada de tu equipo.'}
            )
        if attrs.get('organizer_id'):
            if not OrganizationProfile.objects.filter(
                pk=attrs['organizer_id'], is_verified=True
            ).exists():
                raise serializers.ValidationError(
                    {'organizer_id': 'Selecciona un organizador público verificado.'}
                )
            if (
                attrs.get('contribution_role', Event.CONTRIBUTION_ORGANIZER)
                == Event.CONTRIBUTION_ORGANIZER
                and not OrganizationMembership.objects.filter(
                    organization_id=attrs['organizer_id'],
                    user=user,
                    is_active=True,
                    organization__is_verified=True,
                ).exists()
            ):
                raise serializers.ValidationError(
                    {
                        'contribution_role': (
                            'Puedes difundir una fuente pública '
                            'sin atribuirte la representación del organizador.'
                        )
                    }
                )
        return attrs


def _event_data(event):
    return {
        'id': str(event.pk),
        'publisher_id': str(event.publisher_id) if event.publisher_id else None,
        'organizer_id': str(event.organizer_id) if event.organizer_id else None,
        'event_kind': event.event_kind,
        'parent_id': str(event.parent_id) if event.parent_id else None,
        'contribution_role': event.contribution_role,
        'external_organizer_name': event.external_organizer_name,
        'language_code': event.language_code,
        'accessibility': event.accessibility,
        'slug': event.slug,
        'title': event.title,
        'summary': event.summary,
        'description': event.description,
        'starts_at': event.starts_at.isoformat(),
        'ends_at': event.ends_at.isoformat() if event.ends_at else None,
        'time_zone': event.time_zone,
        'attendance_mode': event.attendance_mode,
        'place': (
            {
                'name': event.place.name,
                'address': event.place.address,
                'locality': event.place.locality,
                'region': event.place.region,
                'country_code': event.place.country_code,
                'latitude': str(event.place.latitude) if event.place.latitude is not None else None,
                'longitude': str(event.place.longitude)
                if event.place.longitude is not None
                else None,
            }
            if event.place_id
            else None
        ),
        'location_details': event.location_details,
        'online_url': event.online_url,
        'source_url': event.source_url,
        'admission_type': event.admission_type,
        'admission_options': event.admission_options,
        'category_ids': [str(pk) for pk in event.categories.values_list('pk', flat=True)],
        'publication_status': event.publication_status,
    }


def _save_place(data):
    if data is None:
        return None
    place = Place(kind=Place.KIND_VENUE, is_active=False, **data)
    place.full_clean(exclude=('slug', 'identity_key', 'normalized_name'))
    try:
        with transaction.atomic():
            place.save()
        return place
    except IntegrityError:
        existing = Place.objects.filter(identity_key=place.identity_key).first()
        if existing is None:
            raise ValidationError({'place': 'No se pudo asociar el lugar.'}) from None
        return existing


def _save_draft(event, data):
    fields = (
        'event_kind',
        'parent_id',
        'publisher_id',
        'organizer_id',
        'contribution_role',
        'external_organizer_name',
        'language_code',
        'accessibility',
        'title',
        'summary',
        'description',
        'starts_at',
        'ends_at',
        'time_zone',
        'attendance_mode',
        'location_details',
        'online_url',
        'source_url',
        'admission_type',
        'admission_options',
    )
    for field in fields:
        if field in data:
            setattr(event, field, data[field])
    if 'place' in data:
        event.place = _save_place(data['place'])
    try:
        event.full_clean()
    except DjangoValidationError as error:
        raise ValidationError(error.message_dict) from error
    event.save()
    if 'category_ids' in data:
        event.categories.set(data['category_ids'])
    return event


class OrganizerRequired(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user.is_authenticated
            and settings.COMMUNITY_CONTRIBUTIONS_ENABLED
            and (
                request.user.is_organizer
                or OrganizationMembership.objects.filter(
                    user=request.user, is_active=True, organization__is_verified=True
                ).exists()
            )
        )


class OwnEventsView(APIView):
    permission_classes = (OrganizerRequired,)
    http_method_names = ('get', 'post', 'head', 'options')

    def get(self, request):
        queryset = (
            drafts_for_user(request.user)
            .select_related('place')
            .prefetch_related('categories')
            .order_by('-created_at', 'id')
        )
        paginator = RadarPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response([_event_data(event) for event in page])

    @transaction.atomic
    def post(self, request):
        lock_event_writes()
        serializer = EventDraftInput(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        organization = None
        if user.account_type == User.ACCOUNT_ORGANIZATION:
            organization = getattr(user, 'organization_profile', None)
            if organization is None:
                raise ValidationError({'organizer': 'Falta el perfil de organización.'})
        if organization is not None and 'publisher_id' not in serializer.validated_data:
            serializer.validated_data['publisher_id'] = organization.pk
        if publisher_id := serializer.validated_data.get('publisher_id'):
            publisher = get_object_or_404(
                OrganizationProfile.objects.select_for_update(), pk=publisher_id
            )
            if (
                not publisher.is_verified
                or not OrganizationMembership.objects.filter(
                    organization=publisher, user=user, is_active=True
                ).exists()
            ):
                raise PermissionDenied('La organización ya no autoriza nuevas aportaciones.')
        if not serializer.validated_data.get('publisher_id') and not user.is_organizer:
            raise PermissionDenied('Activa tu perfil difusor para crear aportaciones personales.')
        event = Event(
            created_by=user,
            organizer=organization,
            external_organizer_name='' if organization else user.display_name,
            description_license=Event.DESCRIPTION_PERMISSION,
        )
        _save_draft(event, serializer.validated_data)
        return Response(_event_data(event), status=status.HTTP_201_CREATED)


class OwnEventView(APIView):
    permission_classes = (OrganizerRequired,)
    http_method_names = ('get', 'patch', 'delete', 'head', 'options')

    @staticmethod
    def own_event(request, pk, lock=False):
        if lock:
            lock_event_writes()
        queryset = (
            drafts_for_user(request.user).select_related('place').prefetch_related('categories')
        )
        if lock:
            publisher_id = queryset.filter(pk=pk).values_list('publisher_id', flat=True).first()
            if publisher_id:
                # Organization edits also touch event cursors: keep organization -> event
                # lock order, then re-evaluate membership/verification in the locked query.
                OrganizationProfile.objects.select_for_update().get(pk=publisher_id)
            queryset = queryset.select_for_update(of=('self',))
        return get_object_or_404(queryset, pk=pk)

    def get(self, request, pk):
        return Response(_event_data(self.own_event(request, pk)))

    @transaction.atomic
    def patch(self, request, pk):
        event = self.own_event(request, pk, lock=True)
        if 'publisher_id' in request.data and str(request.data['publisher_id'] or '') != str(
            event.publisher_id or ''
        ):
            raise PermissionDenied(
                'La organización publicadora sólo se elige al crear el borrador.'
            )
        if event.publication_status != Event.PUBLICATION_DRAFT:
            raise PermissionDenied('Sólo puedes editar borradores devueltos o nuevos.')
        merged = _event_data(event)
        merged.update(request.data)
        serializer = EventDraftInput(data=merged, context={'request': request})
        serializer.is_valid(raise_exception=True)
        _save_draft(event, serializer.validated_data)
        return Response(_event_data(event))

    @transaction.atomic
    def delete(self, request, pk):
        event = self.own_event(request, pk, lock=True)
        if event.publication_status != Event.PUBLICATION_DRAFT:
            raise PermissionDenied('Sólo se pueden descartar borradores.')
        if event.children.exclude(publication_status=Event.PUBLICATION_ARCHIVED).exists():
            raise ValidationError({'detail': 'Descarta primero las funciones de esta agrupación.'})
        event.publication_status = Event.PUBLICATION_ARCHIVED
        event.save(update_fields=('publication_status', 'updated_at'))
        EventPublicationDecision.objects.create(
            event=event,
            actor=request.user,
            previous_status=Event.PUBLICATION_DRAFT,
            new_status=Event.PUBLICATION_ARCHIVED,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class SubmitOwnEventView(APIView):
    permission_classes = (OrganizerRequired,)
    http_method_names = ('post', 'options')

    @transaction.atomic
    def post(self, request, pk):
        event = OwnEventView.own_event(request, pk, lock=True)
        if event.publication_status != Event.PUBLICATION_DRAFT:
            raise PermissionDenied('Sólo se envían borradores.')
        if (
            request.data.get('confirms_accuracy') is not True
            or request.data.get('confirms_rights') is not True
        ):
            raise ValidationError(
                {'detail': 'Confirma exactitud de la información y derechos de publicación.'}
            )
        if not event.categories.filter(is_active=True).exists():
            raise ValidationError({'category_ids': 'Selecciona al menos una categoría activa.'})
        try:
            event.full_clean()
        except DjangoValidationError as error:
            raise ValidationError(error.message_dict) from error
        PublicationAcceptance.objects.create(
            event=event,
            accepted_by=request.user,
            terms_version=settings.PUBLICATION_TERMS_VERSION,
            conduct_version=settings.PUBLICATION_CONDUCT_VERSION,
            description_license=event.description_license,
            confirms_accuracy=True,
            confirms_rights=True,
        )
        event.publication_status = Event.PUBLICATION_REVIEW
        event.save(update_fields=('publication_status', 'updated_at'))
        EventPublicationDecision.objects.create(
            event=event,
            actor=request.user,
            previous_status=Event.PUBLICATION_DRAFT,
            new_status=Event.PUBLICATION_REVIEW,
        )
        return Response({'id': str(event.pk), 'publication_status': event.publication_status})

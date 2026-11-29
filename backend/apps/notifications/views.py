import hashlib
import uuid
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.api.pagination import RadarPagination
from apps.api.serializers import EventSerializer
from apps.events.models import Event
from apps.events.services.public_query import public_event_queryset

from .models import Bookmark, Notification, NotificationSettings, PushDelivery, PushSubscription
from .services import available, enqueue, payload, validate_endpoint, validate_keys


class StrictInput(serializers.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) - set(self.fields):
            raise serializers.ValidationError(
                {'non_field_errors': ['Sólo se aceptan los campos documentados.']}
            )
        return super().to_internal_value(data)


class BookmarkInput(StrictInput):
    event_id = serializers.UUIDField()
    reminder_minutes = serializers.ChoiceField(choices=[0, 15, 60, 1440], allow_null=True)


class SettingsInput(StrictInput):
    enabled = serializers.BooleanField(required=False)
    language = serializers.ChoiceField(choices=['es', 'en', 'fr', 'pt'], required=False)
    default_minutes = serializers.ChoiceField(choices=[0, 15, 60, 1440], required=False)


class KeysInput(StrictInput):
    p256dh = serializers.CharField(max_length=128)
    auth = serializers.CharField(max_length=64)


class SubscriptionInput(StrictInput):
    endpoint = serializers.CharField(max_length=2048)
    keys = KeysInput()
    consent = serializers.BooleanField()
    privacy_version = serializers.CharField(max_length=32)

    def validate(self, attrs):
        from django.conf import settings

        attrs = super().validate(attrs)
        if attrs['privacy_version'] != settings.PRIVACY_NOTICE_VERSION:
            raise serializers.ValidationError('El aviso cambió. Recarga y revísalo.')
        if attrs['consent'] is not True:
            raise serializers.ValidationError(
                'Es necesario permitir notificaciones en este dispositivo.'
            )
        try:
            validate_endpoint(attrs['endpoint'])
            validate_keys(attrs['keys'])
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        return attrs


class PrivateView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def paginated(self, request, objects, serialize):
        paginator = RadarPagination()
        rows = paginator.paginate_queryset(objects, request, view=self)
        return paginator.get_paginated_response([serialize(row) for row in rows])


class BookmarksView(PrivateView):
    http_method_names = ('get', 'post', 'head', 'options')

    def get(self, request):
        public_ids = Event.objects.public().values('pk')
        query = (
            Bookmark.objects.filter(user=request.user, event_id__in=public_ids)
            .prefetch_related(Prefetch('event', queryset=public_event_queryset()))
            .order_by('-created_at')
        )

        def serialize(row):
            event = row.event
            return {
                'event': EventSerializer(event, context={'request': request}).data,
                'reminder_minutes': row.reminder_minutes,
            }

        return self.paginated(request, query, serialize)

    @transaction.atomic
    def post(self, request):
        form = BookmarkInput(data=request.data)
        form.is_valid(raise_exception=True)
        # Serialize quotas and duplicate submissions for this user only.
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        event = get_object_or_404(Event.objects.public(), pk=form.validated_data['event_id'])
        bookmark = Bookmark.objects.filter(user=request.user, event=event).first()
        if not bookmark and Bookmark.objects.filter(user=request.user).count() >= 500:
            raise serializers.ValidationError('Puedes guardar hasta 500 eventos.')
        bookmark, created = Bookmark.objects.update_or_create(
            user=request.user,
            event=event,
            defaults={
                'reminder_minutes': form.validated_data['reminder_minutes'],
                'observed_start': event.starts_at,
                'observed_status': event.event_status,
            },
        )
        if bookmark.reminder_minutes is None:
            PushDelivery.objects.filter(
                notification__user=request.user,
                notification__event=event,
                delivered_at__isnull=True,
            ).update(failed=True)
        return Response(
            {'event_id': str(event.pk), 'reminder_minutes': bookmark.reminder_minutes},
            status=201 if created else 200,
        )


class BookmarkView(PrivateView):
    http_method_names = ('delete', 'options')

    @transaction.atomic
    def delete(self, request, event_id):
        Bookmark.objects.filter(user=request.user, event_id=event_id).delete()
        PushDelivery.objects.filter(
            notification__user=request.user,
            notification__event_id=event_id,
            delivered_at__isnull=True,
        ).update(failed=True)
        return Response(status=204)


class SettingsView(PrivateView):
    http_method_names = ('get', 'patch', 'head', 'options')

    def data(self, request):
        from django.conf import settings

        pref = NotificationSettings.objects.filter(user=request.user).first()
        return {
            'enabled': pref.enabled if pref else False,
            'language': pref.language if pref else 'es',
            'default_minutes': pref.default_minutes if pref else 60,
            'available': available(),
            'public_key': settings.WEB_PUSH_PUBLIC_KEY if available() else '',
            'privacy_version': settings.PRIVACY_NOTICE_VERSION,
        }

    def get(self, request):
        return Response(self.data(request))

    @transaction.atomic
    def patch(self, request):
        form = SettingsInput(data=request.data)
        form.is_valid(raise_exception=True)
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        pref, _ = NotificationSettings.objects.get_or_create(user=request.user)
        for key, value in form.validated_data.items():
            setattr(pref, key, value)
        pref.save()
        return Response(self.data(request))


class SubscriptionsView(PrivateView):
    http_method_names = ('get', 'post', 'head', 'options')

    def get(self, request):
        return self.paginated(
            request,
            PushSubscription.objects.filter(user=request.user).order_by('-created_at'),
            lambda row: {'id': str(row.pk), 'created_at': row.created_at},
        )

    @transaction.atomic
    def post(self, request):
        if not available():
            return Response({'detail': 'El canal push no está disponible.'}, status=503)
        form = SubscriptionInput(data=request.data)
        form.is_valid(raise_exception=True)
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        endpoint = form.validated_data['endpoint']
        digest = hashlib.sha256(endpoint.encode()).hexdigest()
        existing = PushSubscription.objects.filter(endpoint_hash=digest).first()
        if existing and existing.user_id != request.user.pk:
            raise serializers.ValidationError(
                'Elimina la suscripción del navegador y vuelve a activarla.'
            )
        if not existing and PushSubscription.objects.filter(user=request.user).count() >= 5:
            raise serializers.ValidationError('Puedes conectar hasta cinco dispositivos.')
        obj, created = PushSubscription.objects.update_or_create(
            endpoint_hash=digest,
            user=request.user,
            defaults={
                'endpoint': endpoint,
                'keys': form.validated_data['keys'],
                'consented_at': timezone.now(),
                'privacy_version': form.validated_data['privacy_version'],
            },
        )
        return Response(
            {'id': str(obj.pk), 'created_at': obj.created_at}, status=201 if created else 200
        )


class SubscriptionView(PrivateView):
    http_method_names = ('delete', 'options')

    def delete(self, request, subscription_id):
        obj = get_object_or_404(PushSubscription, pk=subscription_id, user=request.user)
        obj.delete()
        return Response(status=204)


class NotificationsView(PrivateView):
    http_method_names = ('get', 'delete', 'head', 'options')

    def get(self, request):
        public_ids = Event.objects.public().values('pk')
        from django.db.models import Q

        query = (
            Notification.objects.filter(user=request.user)
            .filter(Q(event_id__in=public_ids) | Q(event__isnull=True))
            .order_by('-created_at')
        )
        return self.paginated(
            request,
            query,
            lambda row: {
                'id': str(row.pk),
                'kind': row.kind,
                'created_at': row.created_at,
                **(
                    payload(row, delivery=False)
                    or {'title': 'Radar Cultural', 'body': '', 'url': '/cuenta/'}
                ),
            },
        )

    def delete(self, request):
        Notification.objects.filter(user=request.user).delete()
        return Response(status=204)


class TestInput(StrictInput):
    subscription_id = serializers.UUIDField()


class TestPushView(PrivateView):
    http_method_names = ('post', 'options')

    @transaction.atomic
    def post(self, request):
        form = TestInput(data=request.data)
        form.is_valid(raise_exception=True)
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        subscription = get_object_or_404(
            PushSubscription, pk=form.validated_data['subscription_id'], user=request.user
        )
        if (
            not available()
            or not NotificationSettings.objects.filter(user=request.user, enabled=True).exists()
        ):
            return Response({'detail': 'Activa las notificaciones antes de probar.'}, status=503)
        if (
            Notification.objects.filter(
                user=request.user, kind='test', created_at__gte=timezone.now() - timedelta(hours=1)
            ).count()
            >= 3
        ):
            raise serializers.ValidationError('Espera una hora para volver a probar.')
        enqueue(
            request.user,
            None,
            'test',
            hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
            subscription=subscription,
        )
        return Response({'queued': True}, status=201)

from django.db import transaction
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import DiscoveryPreferences, DiscoverySnapshot
from apps.catalog.models import Category, Place
from apps.events.models import Event


class PreferencesInput(serializers.Serializer):
    enabled = serializers.BooleanField(required=False)
    category_ids = serializers.ListField(
        child=serializers.UUIDField(), max_length=8, required=False
    )
    place_ids = serializers.ListField(child=serializers.UUIDField(), max_length=20, required=False)
    attendance_modes = serializers.ListField(
        child=serializers.ChoiceField(choices=Event.ATTENDANCE_CHOICES),
        max_length=3,
        required=False,
    )
    languages = serializers.ListField(
        child=serializers.RegexField(r'^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$', max_length=35),
        max_length=8,
        required=False,
    )

    def validate(self, attrs):
        if set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError(
                'Sólo se aceptan los campos documentados de preferencias propias.'
            )
        for field, model in [('category_ids', Category), ('place_ids', Place)]:
            values = attrs.get(field)
            if values is not None:
                if len(values) != len(set(values)):
                    raise serializers.ValidationError({field: 'No repitas identificadores.'})
                if model.objects.filter(pk__in=values, is_active=True).count() != len(values):
                    raise serializers.ValidationError(
                        {field: 'Selecciona valores públicos activos.'}
                    )
        for field in ('attendance_modes', 'languages'):
            if field in attrs:
                attrs[field] = list(dict.fromkeys(attrs[field]))
        return attrs


def preference_data(pref):
    if pref is None:
        return {
            'enabled': False,
            'category_ids': [],
            'place_ids': [],
            'attendance_modes': [],
            'languages': [],
        }
    return {
        'enabled': pref.enabled,
        'category_ids': [
            str(pk) for pk in pref.categories.filter(is_active=True).values_list('pk', flat=True)
        ],
        'place_ids': [
            str(pk) for pk in pref.places.filter(is_active=True).values_list('pk', flat=True)
        ],
        'attendance_modes': pref.attendance_modes,
        'languages': pref.languages,
    }


class OwnPreferencesView(APIView):
    permission_classes = (permissions.IsAuthenticated,)
    http_method_names = ('get', 'patch', 'delete', 'head', 'options')

    def get(self, request):
        return Response(
            preference_data(DiscoveryPreferences.objects.filter(user=request.user).first())
        )

    @transaction.atomic
    def patch(self, request):
        serializer = PreferencesInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        pref, _ = DiscoveryPreferences.objects.get_or_create(user=request.user)
        pref = DiscoveryPreferences.objects.select_for_update().get(pk=pref.pk)
        data = serializer.validated_data
        for field in ('enabled', 'attendance_modes', 'languages'):
            if field in data:
                setattr(pref, field, data[field])
        pref.save()
        if 'category_ids' in data:
            pref.categories.set(data['category_ids'])
        if 'place_ids' in data:
            pref.places.set(data['place_ids'])
        DiscoverySnapshot.objects.filter(owner=request.user).delete()
        return Response(preference_data(pref))

    @transaction.atomic
    def delete(self, request):
        DiscoveryPreferences.objects.filter(user=request.user).delete()
        DiscoverySnapshot.objects.filter(owner=request.user).delete()
        return Response(status=204)

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.catalog.services.wikidata import ProviderUnavailable, search


class CanReconcile(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.has_perm(
            'catalog.verify_externalidentity'
        )


class WikidataSearchView(APIView):
    permission_classes = (CanReconcile,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'reconciliation'
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        try:
            return Response({'candidates': search(request.query_params.get('q', ''))})
        except DjangoValidationError as error:
            raise ValidationError({'q': error.messages}) from error
        except ProviderUnavailable:
            return Response(
                {'detail': 'Wikidata no está disponible. Intenta más tarde.'}, status=503
            )

"""Session-only intake. Request content and editorial decisions stay out of public APIs."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers
from rest_framework.exceptions import APIException, Throttled, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import OrganizationRequest
from apps.accounts.public_organizations import verified_organizations
from apps.accounts.services import organization_requests as intake

from .pagination import RadarPagination
from .serializers import OrganizationSerializer


class StrictInput(serializers.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) - set(self.fields):
            raise ValidationError(
                {'non_field_errors': ['Incluye sólo los campos admitidos por esta operación.']}
            )
        return super().to_internal_value(data)


class ContentInput(StrictInput):
    name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    description = serializers.CharField(max_length=5000, required=False, allow_blank=True)
    website = serializers.CharField(max_length=200, required=False, allow_blank=True)
    affiliation = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    evidence_urls = serializers.ListField(
        child=serializers.CharField(max_length=500), max_length=5, required=False
    )


class CreationInput(ContentInput):
    kind = serializers.ChoiceField(choices=('create', 'claim'))
    organization_id = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, data):
        if data['kind'] == 'claim' and not data.get('organization_id'):
            raise ValidationError({'organization_id': 'Selecciona una organización pública.'})
        return data


class SubmissionInput(StrictInput):
    confirms_accuracy = serializers.JSONField()
    confirms_authority = serializers.JSONField()

    def validate(self, data):
        if any(value is not True for value in data.values()):
            raise ValidationError('Confirma ambas declaraciones con valores booleanos verdaderos.')
        return data


def own_data(item, request):
    # Explicit allowlist. Reviewer, requester, notes, sources and HMACs never cross this boundary.
    organization = item.organization
    return {
        'id': str(item.pk),
        'kind': item.kind,
        'state': item.state,
        'organization_id': str(item.organization_id) if item.organization_id else None,
        'name': item.name,
        'description': item.description,
        'website': item.website,
        'affiliation': item.affiliation,
        'evidence_urls': item.evidence_urls,
        'organization': OrganizationSerializer(organization, context={'request': request}).data
        if organization and organization.is_verified
        else None,
        'feedback': item.decision.feedback if hasattr(item, 'decision') else '',
        **{
            key: getattr(item, key).isoformat() if getattr(item, key) else None
            for key in ('created_at', 'updated_at', 'submitted_at', 'expires_at', 'closed_at')
        },
    }


class RequestView(APIView):
    permission_classes = (permissions.IsAuthenticated,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'organization_request'

    def own_query(self, request):
        return (
            OrganizationRequest.objects.filter(requester=request.user)
            .exclude(state='purged')
            .select_related('decision')
            .prefetch_related(Prefetch('organization', queryset=verified_organizations()))
        )

    def owned(self, request, pk):
        return get_object_or_404(self.own_query(request), pk=pk)

    def operation(self, callback, *args, **kwargs):
        try:
            return callback(*args, **kwargs)
        except DjangoValidationError as error:
            raise ValidationError(
                error.message_dict if hasattr(error, 'message_dict') else error.messages
            ) from error
        except intake.RequestQuota as error:
            raise Throttled(detail=str(error)) from error
        except intake.RequestConflict as error:
            conflict = APIException(str(error))
            conflict.status_code = 409
            raise conflict from error


class OwnOrganizationRequestsView(RequestView):
    http_method_names = ('get', 'head', 'post', 'options')

    def get(self, request):
        paginator = RadarPagination()
        page = paginator.paginate_queryset(
            self.own_query(request).order_by('-created_at', '-id'), request, view=self
        )
        return paginator.get_paginated_response([own_data(item, request) for item in page])

    def post(self, request):
        serializer = CreationInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = self.operation(intake.create, request.user, serializer.validated_data)
        return Response(own_data(item, request), status=201)


class OwnOrganizationRequestView(RequestView):
    http_method_names = ('get', 'head', 'patch', 'delete', 'options')

    def get(self, request, pk):
        return Response(own_data(self.owned(request, pk), request))

    def patch(self, request, pk):
        self.owned(request, pk)
        serializer = ContentInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = self.operation(intake.update, request.user, pk, serializer.validated_data)
        return Response(own_data(item, request))

    def delete(self, request, pk):
        self.owned(request, pk)
        self.operation(intake.withdraw, request.user, pk)
        return Response(status=204)


class SubmitOrganizationRequestView(RequestView):
    http_method_names = ('post', 'options')

    def post(self, request, pk):
        self.owned(request, pk)
        serializer = SubmissionInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = self.operation(intake.submit, request.user, pk, **serializer.validated_data)
        return Response(own_data(item, request))

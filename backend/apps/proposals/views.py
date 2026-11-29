from django.conf import settings
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import permissions
from rest_framework.exceptions import APIException, ParseError, PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.api.pagination import RadarPagination

from . import services
from .models import Proposal
from .serializers import (
    DecisionInput,
    ProposalInput,
    SubmitInput,
    editorial_data,
    own_data,
    public_data,
)


class ChannelUnavailable(APIException):
    status_code = 503
    default_detail = (
        'La recepción nativa de propuestas no está disponible; puedes continuar en GitHub.'
    )
    default_code = 'proposals_disabled'


class Conflict(APIException):
    status_code = 409
    default_code = 'proposal_conflict'


class QuotaExceeded(APIException):
    status_code = 429
    default_code = 'proposal_quota'


class ChannelEnabled(permissions.BasePermission):
    def has_permission(self, request, view):
        if not getattr(settings, 'COMMUNITY_PROPOSALS_ENABLED', False):
            raise ChannelUnavailable()
        return True


class ActiveAccount(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_active


class CanModerate(permissions.BasePermission):
    def has_permission(self, request, view):
        return services.can_moderate(request.user)


class ProposalThrottle(UserRateThrottle):
    scope = 'proposals'
    rate = '30/min'


class BoundedJSONParser(JSONParser):
    def parse(self, stream, media_type=None, parser_context=None):
        try:
            return super().parse(stream, media_type, parser_context)
        except RecursionError as error:
            raise ParseError('JSON demasiado anidado.') from error


def call_service(function, **kwargs):
    try:
        return function(**kwargs)
    except services.ProposalConflict as error:
        raise Conflict(str(error)) from error
    except services.ProposalQuota as error:
        raise QuotaExceeded(str(error)) from error
    except DjangoPermissionDenied as error:
        raise PermissionDenied(str(error)) from error
    except DjangoValidationError as error:
        raise ValidationError(getattr(error, 'message_dict', error.messages)) from error


def filtered(queryset, request, *, private=False):
    allowed = {'kind', 'page', 'page_size'} | ({'state'} if private else set())
    if set(request.query_params) - allowed:
        raise ValidationError({'query': 'Parámetro de consulta no admitido.'})
    for key, choices in (
        ('kind', dict(Proposal.KIND_CHOICES)),
        ('state', dict(Proposal.STATE_CHOICES) if private else {}),
    ):
        if key in request.query_params:
            value = request.query_params[key]
            if value not in choices:
                raise ValidationError({key: 'Valor no admitido.'})
            queryset = queryset.filter(**{key: value})
    return queryset


class ProposalAPIView(APIView):
    throttle_classes = (ProposalThrottle,)
    parser_classes = (BoundedJSONParser,)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response

    def page(self, queryset, request, serializer):
        paginator = RadarPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response([serializer(proposal) for proposal in page])


class PublicProposalsView(ProposalAPIView):
    permission_classes = (ChannelEnabled, permissions.AllowAny)
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        queryset = filtered(Proposal.objects.public(), request).order_by('-published_at', 'id')
        return self.page(queryset, request, public_data)


class PublicProposalView(ProposalAPIView):
    permission_classes = (ChannelEnabled, permissions.AllowAny)
    http_method_names = ('get', 'head', 'options')

    def get(self, request, pk):
        return Response(public_data(get_object_or_404(Proposal.objects.public(), pk=pk)))


class OwnProposalsView(ProposalAPIView):
    permission_classes = (ActiveAccount,)
    http_method_names = ('get', 'post', 'head', 'options')

    def get(self, request):
        queryset = filtered(Proposal.objects.filter(author=request.user), request, private=True)
        return self.page(queryset, request, own_data)

    def post(self, request):
        ChannelEnabled().has_permission(request, self)
        serializer = ProposalInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        proposal = call_service(
            services.create_proposal, actor=request.user, fields=serializer.validated_data
        )
        return Response(own_data(proposal), status=201)


class OwnProposalView(ProposalAPIView):
    permission_classes = (ActiveAccount,)
    http_method_names = ('get', 'patch', 'delete', 'head', 'options')

    def get(self, request, pk):
        return Response(
            own_data(get_object_or_404(Proposal.objects.filter(author=request.user), pk=pk))
        )

    def patch(self, request, pk):
        ChannelEnabled().has_permission(request, self)
        if not request.data:
            raise ValidationError({'detail': 'Indica al menos un campo para editar.'})
        serializer = ProposalInput(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        proposal = call_service(
            services.edit_proposal, actor=request.user, pk=pk, fields=serializer.validated_data
        )
        return Response(own_data(proposal))

    def delete(self, request, pk):
        call_service(services.withdraw_proposal, actor=request.user, pk=pk, discard=True)
        return Response(status=204)


class SubmitProposalView(ProposalAPIView):
    permission_classes = (ActiveAccount, ChannelEnabled)
    http_method_names = ('post', 'options')

    def post(self, request, pk):
        serializer = SubmitInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        proposal = call_service(
            services.submit_proposal, actor=request.user, pk=pk, **serializer.validated_data
        )
        return Response(own_data(proposal))


class WithdrawProposalView(ProposalAPIView):
    permission_classes = (ActiveAccount,)
    http_method_names = ('post', 'options')

    def post(self, request, pk):
        if request.data:
            raise ValidationError({'detail': 'La retirada no admite campos adicionales.'})
        return Response(
            own_data(call_service(services.withdraw_proposal, actor=request.user, pk=pk))
        )


class EditorialProposalsView(ProposalAPIView):
    permission_classes = (CanModerate, ChannelEnabled)
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        queryset = Proposal.objects.filter(purged_at__isnull=True)
        return self.page(filtered(queryset, request, private=True), request, own_data)


class EditorialProposalView(ProposalAPIView):
    permission_classes = (CanModerate, ChannelEnabled)
    http_method_names = ('get', 'head', 'options')

    def get(self, request, pk):
        queryset = Proposal.objects.filter(purged_at__isnull=True)
        return Response(editorial_data(get_object_or_404(queryset, pk=pk)))


class ModerateProposalView(ProposalAPIView):
    permission_classes = (CanModerate, ChannelEnabled)
    http_method_names = ('post', 'options')

    def post(self, request, pk):
        serializer = DecisionInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data.copy()
        if 'github_issue_url' in values:
            values['issue_url'] = values.pop('github_issue_url')
        proposal = call_service(services.moderate_proposal, actor=request.user, pk=pk, **values)
        return Response(own_data(proposal))

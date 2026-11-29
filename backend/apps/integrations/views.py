from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers
from rest_framework.exceptions import APIException, ParseError, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework.views import APIView

from apps.accounts.services.teams import locked_organization
from apps.api.pagination import RadarPagination
from apps.api.serializers import EventSerializer
from apps.events.services.public_query import public_event_queryset

from . import services
from .authentication import SiteTokenAuthentication
from .models import EventBinding, SiteIntegration


def credential_data(credential):
    return {
        'id': str(credential.pk),
        'prefix': 'rcs_' + credential.pk.hex[:8],
        'scopes': credential.scopes,
        'created_at': credential.created_at.isoformat(),
        'expires_at': credential.expires_at.isoformat(),
        'revoked_at': credential.revoked_at.isoformat() if credential.revoked_at else None,
    }


def integration_data(integration):
    integration.refresh_from_db()
    if integration.revoked_at:
        state = 'revoked'
    elif not services.enabled():
        state = 'disabled'
    elif not integration.organization.is_verified:
        state = 'organization_unverified'
    elif not services.domain_current(integration):
        state = 'domain_pending'
    else:
        state = 'active'
    return {
        'id': str(integration.pk),
        'name': integration.name,
        'domain': integration.domain,
        'status': state,
        'enabled': services.enabled(),
        'verified_at': integration.verified_at.isoformat() if integration.verified_at else None,
        'revoked_at': integration.revoked_at.isoformat() if integration.revoked_at else None,
        'last_exchange_at': integration.last_exchange_at.isoformat()
        if integration.last_exchange_at
        else None,
        'last_result': integration.last_result or None,
        'dns_record': {
            'type': 'TXT',
            'name': '_radar-verification.' + integration.domain,
            'value': 'radar-verification=' + integration.challenge,
        },
        'credentials': [
            credential_data(c) for c in integration.credentials.order_by('-created_at', 'pk')[:100]
        ],
    }


def event_state(binding, request, public_events=None):
    proposal = binding.proposals.order_by('-revision').first()
    if public_events is None:
        public = (
            public_event_queryset().filter(pk=binding.event_id).first()
            if binding.event_id
            else None
        )
    else:
        public = public_events.get(binding.event_id)
    return {
        'origin_id': binding.origin_id,
        'source_revision': binding.source_revision,
        'radar_revision': binding.radar_revision,
        'proposal_id': str(proposal.pk) if proposal else None,
        'proposal_status': proposal.state if proposal else None,
        'catalog_status': 'public'
        if public
        else 'withdrawn'
        if binding.canonical_id
        else 'not_published',
        'event_id': str(binding.canonical_id) if binding.canonical_id else None,
        'event': EventSerializer(public, context={'request': request}).data if public else None,
    }


class StrictInput(serializers.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) - set(self.fields):
            raise serializers.ValidationError(
                {'non_field_errors': ['El objeto contiene campos no admitidos.']}
            )
        return super().to_internal_value(data)


class IntegrationInput(StrictInput):
    name = serializers.CharField(max_length=120)
    domain = serializers.CharField(max_length=253)

    def validate_domain(self, value):
        try:
            return services.public_domain(value)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error


class CredentialInput(StrictInput):
    scopes = serializers.ListField(
        child=serializers.ChoiceField(choices=sorted(services.SCOPES)), min_length=1, max_length=2
    )
    expires_in_days = serializers.IntegerField(min_value=1, max_value=90, default=30)


class ProposalInput(StrictInput):
    origin_id = serializers.RegexField(r'^[A-Za-z0-9._:-]+$', max_length=200, trim_whitespace=False)
    revision = serializers.IntegerField(min_value=1, max_value=2_147_483_647)
    base_radar_revision = serializers.IntegerField(min_value=0, default=0)
    action = serializers.ChoiceField(choices=('upsert', 'withdraw'))
    confirms_accuracy = serializers.BooleanField()
    confirms_rights = serializers.BooleanField()
    event = serializers.DictField(required=False)

    def validate_origin_id(self, value):
        if value in {'.', '..'}:
            raise serializers.ValidationError('No se permiten segmentos de navegación como ID.')
        return value

    def validate(self, attrs):
        if (
            self.initial_data.get('confirms_accuracy') is not True
            or self.initial_data.get('confirms_rights') is not True
        ):
            raise serializers.ValidationError('Confirma exactitud y derechos de publicación.')
        if attrs['action'] == 'upsert' and not attrs.get('event'):
            raise serializers.ValidationError('La creación o actualización requiere event.')
        if attrs['action'] == 'withdraw' and 'event' in attrs:
            raise serializers.ValidationError('Una retirada no lleva contenido nuevo.')
        attrs.pop('confirms_accuracy')
        attrs.pop('confirms_rights')
        return attrs


class BoundedJSONParser(JSONParser):
    def parse(self, stream, media_type=None, parser_context=None):
        try:
            return super().parse(stream, media_type, parser_context)
        except RecursionError as error:
            raise ParseError('JSON demasiado anidado.') from error


class PayloadTooLarge(APIException):
    status_code = 413
    default_detail = 'La propuesta supera 40 KiB.'


class ManagementView(APIView):
    permission_classes = (permissions.IsAuthenticated,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'organization'

    @staticmethod
    def operation(callback, *args, **kwargs):
        try:
            return callback(*args, **kwargs)
        except DjangoValidationError as error:
            raise ValidationError(error.messages) from error


class IntegrationsView(ManagementView):
    http_method_names = ('get', 'post', 'head', 'options')

    @transaction.atomic
    def get(self, request, slug):
        organization = locked_organization(slug, request.user)
        query = SiteIntegration.objects.filter(organization=organization).select_related(
            'organization'
        )
        paginator = RadarPagination()
        page = paginator.paginate_queryset(query, request, view=self)
        return paginator.get_paginated_response([integration_data(item) for item in page])

    def post(self, request, slug):
        data = IntegrationInput(data=request.data)
        data.is_valid(raise_exception=True)
        integration = self.operation(services.create, slug, request.user, **data.validated_data)
        return Response(integration_data(integration), status=201)


class IntegrationView(ManagementView):
    http_method_names = ('get', 'delete', 'head', 'options')

    @transaction.atomic
    def get(self, request, slug, integration_id):
        integration = services.managed(slug, integration_id, request.user)
        return Response(integration_data(integration))

    def delete(self, request, slug, integration_id):
        self.operation(services.revoke, slug, integration_id, request.user)
        return Response(status=204)


class VerifyIntegrationView(ManagementView):
    http_method_names = ('post', 'options')

    def post(self, request, slug, integration_id):
        integration = self.operation(services.verify, slug, integration_id, request.user)
        return Response(integration_data(integration))


class CredentialsView(ManagementView):
    http_method_names = ('post', 'options')

    def post(self, request, slug, integration_id, credential_id=None):
        data = CredentialInput(data=request.data)
        data.is_valid(raise_exception=True)
        credential, token = self.operation(
            services.issue,
            slug,
            integration_id,
            request.user,
            rotate_id=credential_id,
            **data.validated_data,
        )
        return Response({'credential': credential_data(credential), 'token': token}, status=201)


class CredentialView(ManagementView):
    http_method_names = ('delete', 'options')

    def delete(self, request, slug, integration_id, credential_id):
        self.operation(
            services.revoke_credential, slug, integration_id, credential_id, request.user
        )
        return Response(status=204)


class ActivityView(ManagementView):
    http_method_names = ('get', 'head', 'options')

    @transaction.atomic
    def get(self, request, slug, integration_id):
        integration = services.managed(slug, integration_id, request.user)
        paginator = RadarPagination()
        page = paginator.paginate_queryset(integration.exchanges.all(), request, view=self)
        return paginator.get_paginated_response(
            [
                {
                    'id': str(log.pk),
                    'created_at': log.created_at.isoformat(),
                    'operation': log.operation,
                    'origin_id': log.origin_id,
                    'result': log.result,
                }
                for log in page
            ]
        )


class SiteThrottle(SimpleRateThrottle):
    rate = '60/min'
    scope = 'site_integrations'

    def get_cache_key(self, request, view):
        if request.auth is not None:
            return self.cache_format % {
                'scope': self.scope,
                'ident': str(request.auth.integration_id),
            }
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


class ClientView(APIView):
    authentication_classes = (SiteTokenAuthentication,)
    permission_classes = (permissions.IsAuthenticated,)
    throttle_classes = (SiteThrottle,)
    parser_classes = (BoundedJSONParser,)

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        required = 'events:propose' if request.method == 'POST' else 'events:sync'
        if required not in request.auth.scopes:
            self.permission_denied(request, message='La credencial no concede este ámbito.')


class SiteEventsView(ClientView):
    http_method_names = ('post', 'options')

    def post(self, request):
        if len(request.body) > 40 * 1024:
            raise PayloadTooLarge()
        data = ProposalInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            binding, created = services.propose(request.auth, **data.validated_data)
        except DjangoValidationError as error:
            raise ValidationError(error.messages) from error
        binding.refresh_from_db()
        return Response(event_state(binding, request), status=201 if created else 200)


class SiteEventView(ClientView):
    http_method_names = ('get', 'head', 'options')

    def get(self, request, origin_id):
        binding = get_object_or_404(
            EventBinding, integration=request.auth.integration, origin_id=origin_id
        )
        services.record(
            request.auth.integration, 'status', 'ok', origin_id, credential=request.auth
        )
        return Response(event_state(binding, request))


class SiteChangesView(ClientView):
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        try:
            page_size = int(request.query_params.get('page_size', 20))
            if not 1 <= page_size <= 50:
                raise ValueError()
        except (ValueError, TypeError) as error:
            raise ValidationError('page_size debe estar entre uno y 50.') from error
        try:
            page, cursor, more = services.changes(
                request.auth.integration,
                request.query_params.get('cursor', ''),
                page_size,
                credential=request.auth,
            )
        except DjangoValidationError as error:
            raise ValidationError(error.messages) from error
        ids = {item.binding.event_id for item in page}
        public = {event.pk: event for event in public_event_queryset().filter(pk__in=ids)}
        return Response(
            {
                'results': [event_state(item.binding, request, public) for item in page],
                'next_cursor': cursor,
                'has_more': more,
            }
        )

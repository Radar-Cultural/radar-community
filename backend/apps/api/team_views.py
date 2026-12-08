from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import permissions, serializers
from rest_framework.exceptions import APIException, Throttled, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import OrganizationInvitation, OrganizationMembership
from apps.accounts.services import mail, teams

from .pagination import RadarPagination


class TeamAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.method in permissions.SAFE_METHODS
            or settings.COMMUNITY_CONTRIBUTIONS_ENABLED
            or getattr(view, 'allows_cleanup', False)
            or (
                isinstance(view, OrganizationMemberView)
                and isinstance(request.data, dict)
                and request.data.get('action') == 'revoke'
            )
        )


def membership_data(member):
    return {
        'id': str(member.pk),
        'user_id': str(member.user_id),
        'public_name': member.user.display_name,
        'role': member.role,
        'active': member.is_active,
        'organization': {
            'id': str(member.organization_id),
            'slug': member.organization.slug,
            'name': member.organization.official_name,
            'verified': member.organization.is_verified,
        },
    }


class TeamView(APIView):
    permission_classes = (TeamAccess,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'organization'

    def operation(self, callback, *args, **kwargs):
        try:
            return callback(*args, **kwargs)
        except DjangoValidationError as error:
            raise ValidationError(error.messages) from error
        except mail.MailUnavailable as error:
            unavailable = APIException(
                'El correo automático no está disponible. Usa el enlace manual.'
            )
            unavailable.status_code = 503
            raise unavailable from error
        except teams.InvitationLimit as error:
            raise Throttled(
                detail='Hay demasiadas invitaciones pendientes en este equipo.'
            ) from error

    def paginated(self, request, queryset):
        paginator = RadarPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response([membership_data(member) for member in page])


class OwnOrganizationsView(TeamView):
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        return self.paginated(
            request,
            OrganizationMembership.objects.filter(user=request.user, is_active=True)
            .select_related('organization', 'user')
            .order_by('organization__official_name', 'id'),
        )


class OrganizationMembersView(TeamView):
    http_method_names = ('get', 'head', 'options')

    @transaction.atomic
    def get(self, request, slug):
        organization = teams.locked_organization(slug, request.user)
        return self.paginated(
            request,
            OrganizationMembership.objects.filter(organization=organization)
            .select_related('organization', 'user')
            .order_by('created_at', 'id'),
        )


class MemberActionInput(serializers.Serializer):
    action = serializers.ChoiceField(choices=('promote', 'demote', 'revoke'))


class OrganizationMemberView(TeamView):
    http_method_names = ('patch', 'options')

    def patch(self, request, slug, member_id):
        serializer = MemberActionInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = self.operation(
            teams.change_member,
            slug,
            actor=request.user,
            member_id=member_id,
            action=serializer.validated_data['action'],
        )
        return Response(membership_data(member))


class LeaveOrganizationView(TeamView):
    allows_cleanup = True
    http_method_names = ('post', 'options')

    def post(self, request, slug):
        self.operation(teams.change_member, slug, actor=request.user, leaving=True)
        return Response(status=204)


class InvitationInput(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=OrganizationMembership.ROLE_CHOICES)
    delivery = serializers.ChoiceField(choices=('manual', 'email'), default='manual')


def invitation_data(invitation):
    from django.utils import timezone

    state = (
        'revoked'
        if invitation.revoked_at
        else (
            'accepted'
            if invitation.accepted_at
            else ('expired' if invitation.expires_at <= timezone.now() else 'pending')
        )
    )
    delivery = getattr(invitation, 'delivery', None)
    return {
        'id': str(invitation.pk),
        'email': invitation.email,
        'role': invitation.role,
        'expires_at': invitation.expires_at.isoformat(),
        'state': state,
        'delivery_status': delivery.state if delivery else 'manual',
    }


class OrganizationInvitationsView(TeamView):
    http_method_names = ('get', 'head', 'post', 'options')

    @transaction.atomic
    def get(self, request, slug):
        organization = teams.locked_organization(slug, request.user)
        query = (
            OrganizationInvitation.objects.filter(organization=organization)
            .select_related('delivery')
            .order_by('-created_at', '-id')
        )
        paginator = RadarPagination()
        page = paginator.paginate_queryset(query, request, view=self)
        return paginator.get_paginated_response([invitation_data(item) for item in page])

    def post(self, request, slug):
        serializer = InvitationInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation, token = self.operation(
            teams.invite, slug, actor=request.user, **serializer.validated_data
        )
        return Response(
            {
                'id': str(invitation.pk),
                'token': token,
                'expires_at': invitation.expires_at.isoformat(),
                'delivery_status': 'queued'
                if serializer.validated_data['delivery'] == 'email'
                else 'manual',
            },
            status=201,
        )


class OrganizationInvitationView(TeamView):
    allows_cleanup = True
    http_method_names = ('delete', 'options')

    def delete(self, request, slug, invitation_id):
        self.operation(
            teams.revoke_invitation, slug, actor=request.user, invitation_id=invitation_id
        )
        return Response(status=204)


class AcceptanceInput(serializers.Serializer):
    token = serializers.CharField(max_length=128, min_length=32, trim_whitespace=False)


class AcceptInvitationView(TeamView):
    http_method_names = ('post', 'options')

    def post(self, request):
        serializer = AcceptanceInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = self.operation(
            teams.accept, serializer.validated_data['token'], actor=request.user
        )
        return Response(membership_data(member))

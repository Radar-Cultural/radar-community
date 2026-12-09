from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.services.mail import available as email_available
from apps.accounts.services.organization_requests import (
    available as organization_requests_available,
)

User = get_user_model()


def public_legal_profile():
    values = {
        'controller_name': settings.LEGAL_CONTROLLER_NAME,
        'controller_address': settings.LEGAL_CONTROLLER_ADDRESS,
        'contact_email': settings.LEGAL_CONTACT_EMAIL,
    }
    return values if all(values.values()) else None


def current_user_data(user):
    return {
        'id': str(user.pk),
        'username': user.username,
        'email': user.email,
        'public_name': user.public_name,
        'account_type': user.account_type,
        'is_organizer': user.is_organizer,
        'email_verified': user.email_verified,
    }


class RegistrationInput(serializers.Serializer):
    username = serializers.CharField(max_length=150, validators=[UnicodeUsernameValidator()])
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=4096)
    public_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    accept_terms = serializers.BooleanField()
    privacy_acknowledged = serializers.BooleanField()
    terms_version = serializers.CharField(max_length=32)
    privacy_version = serializers.CharField(max_length=32)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('Ese nombre de usuario ya está en uso.')
        return value

    def validate_email(self, value):
        value = value.strip().casefold()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError('Ese correo ya está en uso.')
        return value

    def validate(self, attrs):
        if not attrs['accept_terms'] or not attrs['privacy_acknowledged']:
            raise serializers.ValidationError('Lee y acepta los términos y el aviso de privacidad.')
        if (
            attrs['terms_version'] != settings.PUBLICATION_TERMS_VERSION
            or attrs['privacy_version'] != settings.PRIVACY_NOTICE_VERSION
        ):
            raise serializers.ValidationError('Los documentos cambiaron. Recarga y revísalos.')
        candidate = User(username=attrs['username'], email=attrs['email'])
        try:
            validate_password(attrs['password'], user=candidate)
        except DjangoValidationError as error:
            raise serializers.ValidationError({'password': error.messages}) from error
        return attrs


class LoginInput(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=4096)


@method_decorator(ensure_csrf_cookie, name='dispatch')
class CsrfView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        return Response({'csrfToken': get_token(request)})


class CapabilitiesView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        legal = public_legal_profile()
        ready = settings.DEBUG or bool(legal)
        return Response(
            {
                'registration_enabled': settings.PUBLIC_ACCOUNTS_ENABLED and ready,
                'contributions_enabled': settings.COMMUNITY_CONTRIBUTIONS_ENABLED and ready,
                'site_integrations_enabled': settings.SITE_INTEGRATIONS_ENABLED,
                'proposals_enabled': settings.COMMUNITY_PROPOSALS_ENABLED,
                'email_delivery_enabled': email_available(),
                'account_security_enabled': settings.ACCOUNT_SECURITY_ENABLED,
                'organization_requests_enabled': organization_requests_available(),
                'institutional_enabled': settings.RADAR_INSTITUTIONAL_ENABLED,
                'terms_version': settings.PUBLICATION_TERMS_VERSION,
                'privacy_version': settings.PRIVACY_NOTICE_VERSION,
                'legal': legal,
            }
        )


@method_decorator(csrf_protect, name='dispatch')
class RegisterView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'register'
    http_method_names = ('post', 'options')

    def post(self, request):
        if not settings.PUBLIC_ACCOUNTS_ENABLED or (
            not settings.DEBUG and not public_legal_profile()
        ):
            return Response(
                {'detail': 'El registro de cuentas aún no está disponible.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = RegistrationInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=serializer.validated_data['username'],
                    email=serializer.validated_data['email'],
                    password=serializer.validated_data['password'],
                    public_name=serializer.validated_data.get('public_name', ''),
                    terms_version=serializer.validated_data['terms_version'],
                    terms_accepted_at=timezone.now(),
                    privacy_version=serializer.validated_data['privacy_version'],
                    privacy_acknowledged_at=timezone.now(),
                )
        except IntegrityError as error:
            raise serializers.ValidationError(
                {'account': 'El usuario o correo ya está en uso.'}
            ) from error
        login(request, user)
        return Response(current_user_data(user), status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name='dispatch')
class LoginView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'auth'
    http_method_names = ('post', 'options')

    def post(self, request):
        serializer = LoginInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email'].strip().casefold()
        user = User.objects.filter(email=email).first()
        authenticated = authenticate(
            request,
            username=user.username if user else '',
            password=serializer.validated_data['password'],
        )
        if authenticated is None:
            return Response(
                {'detail': 'Correo o contraseña incorrectos.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        login(request, authenticated)
        return Response(current_user_data(authenticated))


class MeView(APIView):
    permission_classes = (permissions.IsAuthenticated,)
    http_method_names = ('get', 'head', 'options')

    def get(self, request):
        return Response(current_user_data(request.user))


class LogoutView(APIView):
    permission_classes = (permissions.IsAuthenticated,)
    http_method_names = ('post', 'options')

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EnableOrganizerView(APIView):
    permission_classes = (permissions.IsAuthenticated,)
    http_method_names = ('post', 'options')

    def post(self, request):
        if not settings.COMMUNITY_CONTRIBUTIONS_ENABLED or (
            not settings.DEBUG and not public_legal_profile()
        ):
            return Response(
                {'detail': 'Las contribuciones aún no están disponibles.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        user = request.user
        if user.account_type != User.ACCOUNT_PERSON:
            return Response(
                {'detail': 'La cuenta de organización se gestiona desde administración.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not user.is_organizer:
            user.is_organizer = True
            user.save(update_fields=('is_organizer', 'organizer_enabled_at'))
        return Response(current_user_data(user))

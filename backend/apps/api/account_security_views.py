from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework import permissions, serializers
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.services import account_security, mail


class LanguageInput(serializers.Serializer):
    language = serializers.ChoiceField(choices=('es', 'en', 'fr', 'pt'), default='es')


class RecoveryRequestInput(LanguageInput):
    email = serializers.EmailField(max_length=254)


class ProofInput(serializers.Serializer):
    token = serializers.RegexField(
        r'^[A-Za-z0-9_-]{43}$', min_length=43, max_length=43, trim_whitespace=False, write_only=True
    )


class PasswordResetInput(ProofInput):
    new_password = serializers.CharField(
        min_length=8, max_length=4096, trim_whitespace=False, write_only=True
    )
    password_confirmation = serializers.CharField(
        min_length=8, max_length=4096, trim_whitespace=False, write_only=True
    )


@method_decorator(csrf_protect, name='dispatch')
@method_decorator(sensitive_post_parameters(), name='dispatch')
class AccountSecurityView(APIView):
    permission_classes = (permissions.IsAuthenticated,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'account_recovery'
    http_method_names = ('post', 'options')

    def operation(self, callback, *args, **kwargs):
        try:
            return callback(*args, **kwargs)
        except DjangoValidationError as error:
            raise ValidationError({'account': error.messages}) from error
        except mail.MailUnavailable as error:
            unavailable = APIException(
                'La verificación o recuperación no está disponible en esta instancia.'
            )
            unavailable.status_code = 503
            raise unavailable from error


class EmailVerificationRequestView(AccountSecurityView):
    def post(self, request):
        serializer = LanguageInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.operation(
            account_security.request_challenge,
            email=request.user.email,
            actor=request.user,
            purpose='verify',
            **serializer.validated_data,
        )
        return Response({'detail': account_security.ACCEPTED}, status=202)


class EmailVerificationConfirmView(AccountSecurityView):
    throttle_scope = 'account_confirmation'

    def post(self, request):
        serializer = ProofInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.operation(
            account_security.verify_email, serializer.validated_data['token'], actor=request.user
        )
        return Response(status=204)


class PasswordResetRequestView(AccountSecurityView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()

    def post(self, request):
        serializer = RecoveryRequestInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.operation(
            account_security.request_challenge, purpose='reset', **serializer.validated_data
        )
        return Response({'detail': account_security.ACCEPTED}, status=202)


class PasswordResetConfirmView(AccountSecurityView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    throttle_scope = 'account_confirmation'

    def post(self, request):
        serializer = PasswordResetInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        self.operation(
            account_security.reset_password,
            data['token'],
            password=data['new_password'],
            confirmation=data['password_confirmation'],
        )
        return Response(status=204)

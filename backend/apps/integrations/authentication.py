import hashlib
import re

from django.utils.crypto import constant_time_compare
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .models import SiteCredential
from .services import credential_allowed


class SiteTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        header = get_authorization_header(request)
        if not header:
            return None
        match = re.fullmatch(rb'Bearer (rcs_([a-f0-9]{32})_[A-Za-z0-9_-]{43})', header)
        if not match:
            raise AuthenticationFailed('Credencial de sitio no disponible.')
        credential = (
            SiteCredential.objects.select_related('integration__organization', 'issued_by')
            .filter(pk=match[2].decode())
            .first()
        )
        if (
            credential is None
            or not constant_time_compare(
                credential.token_hash, hashlib.sha256(match[1]).hexdigest()
            )
            or not credential_allowed(credential)
        ):
            raise AuthenticationFailed('Credencial de sitio no disponible.')
        return credential.issued_by, credential

    def authenticate_header(self, request):
        return 'Bearer'

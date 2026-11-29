import hashlib
import ipaddress
import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

ACTIVE_SCHEMES = re.compile(r'(?:javascript\s*:|vbscript\s*:|data\s*:\s*text/html)', re.I)
HTML_TAG = re.compile(r'<\s*/?\s*[a-z!][^>]*>', re.I)
SECRETS = re.compile(r'(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{20,})')


def plain_text(value, *, maximum, field):
    if not isinstance(value, str):
        raise ValidationError({field: 'Usa texto plano.'})
    value = unicodedata.normalize('NFC', value).strip()
    if not value or len(value) > maximum:
        raise ValidationError({field: f'Usa entre 1 y {maximum} caracteres.'})
    if any(unicodedata.category(char) in ('Cc', 'Cf') and char not in '\n\t' for char in value):
        raise ValidationError({field: 'El texto contiene caracteres de control no admitidos.'})
    if HTML_TAG.search(value) or ACTIVE_SCHEMES.search(value):
        raise ValidationError({field: 'Usa texto plano, sin HTML ni enlaces ejecutables.'})
    if SECRETS.search(value):
        raise ValidationError(
            {
                field: (
                    'No incluyas secretos. Las vulnerabilidades usan el canal privado '
                    'de SECURITY.md.'
                )
            }
        )
    return value


def public_url(value):
    if not isinstance(value, str) or len(value) > 500 or any(char.isspace() for char in value):
        raise ValidationError('Usa una URL pública de hasta 500 caracteres.')
    try:
        URLValidator(schemes=('http', 'https'))(value)
        parsed = urlsplit(value)
        hostname = (parsed.hostname or '').encode('idna').decode('ascii').lower().rstrip('.')
        port = parsed.port
    except (ValueError, UnicodeError, ValidationError) as error:
        raise ValidationError('Usa una URL HTTP(S) pública válida.') from error
    if parsed.username or parsed.password or port not in (None, 80, 443):
        raise ValidationError('No incluyas credenciales ni puertos no públicos.')
    if hostname == 'localhost' or hostname.endswith(('.localhost', '.local', '.internal', '.test')):
        raise ValidationError('No se admiten direcciones locales o privadas.')
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        if '.' not in hostname or hostname.endswith('.invalid'):
            raise ValidationError('Usa un dominio público.') from None
        # Refuse historical numeric host spellings accepted by some HTTP clients.
        if re.fullmatch(
            r'(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+)){0,3}', hostname, flags=re.I
        ):
            raise ValidationError('Usa un nombre DNS público o una IP global explícita.') from None
    else:
        if not address.is_global:
            raise ValidationError('No se admiten direcciones locales o privadas.')
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValidationError('La URL contiene caracteres no admitidos.')
    # No DNS resolution or outbound request: a stored link cannot perform SSRF.
    netloc = f'[{hostname}]' if ':' in hostname else hostname
    if port is not None:
        netloc += f':{port}'
    return urlunsplit((parsed.scheme.lower(), netloc, parsed.path, parsed.query, parsed.fragment))


def proposal_links(values):
    if not isinstance(values, list) or len(values) > 5:
        raise ValidationError({'links': 'Incluye como máximo cinco enlaces públicos.'})
    try:
        normalized = [public_url(value) for value in values]
    except ValidationError as error:
        raise ValidationError({'links': error.messages}) from error
    if len(set(normalized)) != len(normalized):
        raise ValidationError({'links': 'No repitas enlaces.'})
    return normalized


def fingerprint(title, body):
    text = '\n'.join(
        ' '.join(unicodedata.normalize('NFKC', value).casefold().split()) for value in (title, body)
    )
    return hashlib.sha256(text.encode()).hexdigest()


def github_issue_url(value):
    if value is None or value == '':
        return ''
    normalized = public_url(value)
    parsed = urlsplit(normalized)
    if (
        parsed.scheme != 'https'
        or parsed.netloc != 'github.com'
        or not re.fullmatch(r'/Radar-Cultural/radar-community/issues/[1-9][0-9]*', parsed.path)
        or parsed.query
        or parsed.fragment
    ):
        raise ValidationError(
            {'github_issue_url': 'Enlaza una issue de Radar Community en GitHub.'}
        )
    return normalized

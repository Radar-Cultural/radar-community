from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError

MAX_ADMISSION_OPTIONS = 20
MAX_ADMISSION_NAME_LENGTH = 160
MAX_ADMISSION_PRICE_LENGTH = 64
MAX_ADMISSION_PRICE_DIGITS = 18
MAX_ADMISSION_DECIMAL_PLACES = 6
MAX_ADMISSION_PRICE = Decimal('1000000000000')


def validate_admission_price(value):
    """Validate bounded decimal metadata before any fixed-point expansion."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValidationError('Usa un precio numérico válido.')
    try:
        raw = str(value)
        if len(raw) > MAX_ADMISSION_PRICE_LENGTH:
            raise ValidationError('El precio no puede superar 64 caracteres.')
        amount = Decimal(raw)
    except (InvalidOperation, ValueError, TypeError, OverflowError) as error:
        raise ValidationError('Usa un precio numérico válido.') from error
    if not amount.is_finite():
        raise ValidationError('El precio debe ser finito.')
    _sign, digits, exponent = amount.as_tuple()
    # Even a zero with a huge exponent must be bounded before format(..., 'f').
    decimal_places = max(-exponent, 0)
    total_digits = max(len(digits) + max(exponent, 0), decimal_places)
    if total_digits > MAX_ADMISSION_PRICE_DIGITS or decimal_places > MAX_ADMISSION_DECIMAL_PLACES:
        raise ValidationError('El precio admite hasta 18 dígitos y seis decimales.')
    if amount < 0 or amount > MAX_ADMISSION_PRICE:
        raise ValidationError('El precio debe estar entre cero y 1000000000000.')
    return amount


def validate_iana_time_zone(value):
    try:
        ZoneInfo(value)
    except (ValueError, ZoneInfoNotFoundError) as error:
        raise ValidationError(
            'Usa una zona horaria IANA válida, como America/Mexico_City o Europe/Paris.',
            code='invalid_time_zone',
        ) from error

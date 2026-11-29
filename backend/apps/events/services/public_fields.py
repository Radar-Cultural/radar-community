"""Project structured editorial fields onto the documented public shape."""

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

from apps.events.validators import (
    MAX_ADMISSION_NAME_LENGTH,
    MAX_ADMISSION_OPTIONS,
    validate_admission_price,
)

_validate_url = URLValidator()


def _valid_url(value):
    if not isinstance(value, str) or not value:
        return False
    try:
        _validate_url(value)
    except ValidationError:
        return False
    return True


def public_admission_options(values):
    if not isinstance(values, list) or len(values) > MAX_ADMISSION_OPTIONS:
        return []
    options = []
    for option in values:
        if not isinstance(option, dict):
            continue
        name, price, currency = (
            option.get('name'),
            option.get('price'),
            option.get('price_currency'),
        )
        if (
            not isinstance(name, str)
            or not name.strip()
            or len(name) > MAX_ADMISSION_NAME_LENGTH
            or not isinstance(price, (str, int, float))
            or isinstance(price, bool)
            or not isinstance(currency, str)
            or len(currency) != 3
            or not currency.isascii()
            or not currency.isalpha()
        ):
            continue
        try:
            validate_admission_price(price)
        except ValidationError:
            continue
        public_option = {'name': name.strip(), 'price': price, 'price_currency': currency.upper()}
        if _valid_url(option.get('url')):
            public_option['url'] = option['url']
        if option.get('availability') in {
            'InStock',
            'SoldOut',
            'PreOrder',
            'LimitedAvailability',
            'OnlineOnly',
            'OfflineOnly',
        }:
            public_option['availability'] = option['availability']
        options.append(public_option)
    return options


def public_links(values):
    if not isinstance(values, list):
        return []
    return [
        {'label': link['label'], 'url': link['url']}
        for link in values
        if isinstance(link, dict)
        and isinstance(link.get('label'), str)
        and link['label'].strip()
        and _valid_url(link.get('url'))
    ]

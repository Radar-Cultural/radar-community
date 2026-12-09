"""Fixed, opt-in extensions; no request can choose a package or import path."""

from importlib.util import find_spec

from django.core.exceptions import ImproperlyConfigured


def institutional_apps(enabled):
    if not enabled:
        return []
    if find_spec('radar_institutional') is None:
        raise ImproperlyConfigured(
            'RADAR_INSTITUTIONAL_ENABLED requiere instalar el paquete institucional autorizado.'
        )
    return ['radar_institutional.apps.InstitutionalConfig']

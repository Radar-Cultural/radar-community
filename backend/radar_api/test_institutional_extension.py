"""Opt-in boundary tests that work with or without a private package installed."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from radar_api.optional_apps import institutional_apps


class InstitutionalExtensionTests(SimpleTestCase):
    def test_disabled_hook_does_not_probe_for_a_package(self):
        with patch(
            'radar_api.optional_apps.find_spec', side_effect=AssertionError('package probed')
        ):
            self.assertEqual(institutional_apps(False), [])

    def test_enabled_hook_requires_fixed_package_and_never_uses_a_request_name(self):
        with patch('radar_api.optional_apps.find_spec', return_value=None) as find_spec:
            with self.assertRaisesMessage(ImproperlyConfigured, 'RADAR_INSTITUTIONAL_ENABLED'):
                institutional_apps(True)
        find_spec.assert_called_once_with('radar_institutional')
        with patch('radar_api.optional_apps.find_spec', return_value=object()) as find_spec:
            self.assertEqual(
                institutional_apps(True), ['radar_institutional.apps.InstitutionalConfig']
            )
        find_spec.assert_called_once_with('radar_institutional')

    def probe(self, code, *, enabled, stub=False, prefix='/backend'):
        with TemporaryDirectory(prefix='radar-institutional-hook-') as directory:
            root = Path(directory)
            environment_file = root / 'instance.env'
            environment_file.write_text('DEBUG=True\nDJANGO_SECRET_KEY=fictitious-test-key\n')
            if stub:
                package = root / 'radar_institutional'
                package.mkdir()
                (package / '__init__.py').write_text('')
                (package / 'apps.py').write_text(
                    'from django.apps import AppConfig\n'
                    'class InstitutionalConfig(AppConfig):\n'
                    "    name = 'radar_institutional'\n"
                )
                (package / 'urls.py').write_text(
                    'from django.http import HttpResponse, JsonResponse\n'
                    'from django.urls import path\n'
                    "app_name = 'radar_institutional'\n"
                    "urlpatterns = [path('', "
                    "lambda request: HttpResponse('FICTITIOUS PRIVATE HOME'), name='home'), "
                    "path('ping/', "
                    "lambda request: JsonResponse({'stub': True}), name='ping')]\n"
                )
                (package / 'middleware.py').write_text(
                    'class InstitutionalHeaders:\n'
                    '    def __init__(self, get_response):\n'
                    '        self.get_response = get_response\n'
                    '    def __call__(self, request):\n'
                    '        response = self.get_response(request)\n'
                    "        response['X-Fictitious-Hook'] = 'active'\n"
                    '        return response\n'
                )
            environment = dict(os.environ)
            environment.update(
                DJANGO_SETTINGS_MODULE='radar_api.settings',
                DJANGO_ENV_FILE=str(environment_file),
                DATABASE_URL=f'sqlite:///{root / "isolated.sqlite3"}',
                RADAR_INSTITUTIONAL_ENABLED='true' if enabled else 'false',
                BACKEND_PATH_PREFIX=prefix,
                DJANGO_ALLOWED_HOSTS='testserver,localhost,127.0.0.1',
                PYTHONPATH=os.pathsep.join((str(root), str(settings.BASE_DIR))),
            )
            result = subprocess.run(
                [sys.executable, '-c', code],
                cwd=settings.BASE_DIR,
                env=environment,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            return result

    def test_flag_off_settings_never_import_private_package_or_mount_urls(self):
        code = """
import importlib.util, json, sys
original = importlib.util.find_spec
def forbidden(name, *args, **kwargs):
    if name == 'radar_institutional':
        raise AssertionError('disabled hook probed private package')
    return original(name, *args, **kwargs)
importlib.util.find_spec = forbidden
import django
django.setup()
from django.conf import settings
from django.urls import Resolver404, resolve, reverse
try:
    resolve('/backend/institutional/ping/')
except Resolver404:
    institutional_route = False
else:
    institutional_route = True
print(json.dumps({
    'installed': any('radar_institutional' in app for app in settings.INSTALLED_APPS),
    'middleware': any('radar_institutional' in item for item in settings.MIDDLEWARE),
    'imported': any(name.startswith('radar_institutional') for name in sys.modules),
    'route': institutional_route,
    'original': reverse('backend-home'),
}))
"""
        result = self.probe(code, enabled=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {
                'installed': False,
                'middleware': False,
                'imported': False,
                'route': False,
                'original': '/backend/',
            },
        )

    def test_flag_on_without_package_fails_explicitly_even_if_package_exists_elsewhere(self):
        code = """
from radar_api import optional_apps
optional_apps.find_spec = lambda name: None if name == 'radar_institutional' else object()
import django
django.setup()
"""
        result = self.probe(code, enabled=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('RADAR_INSTITUTIONAL_ENABLED requiere instalar', result.stderr)

    def test_flag_on_mounts_only_fixed_stub_under_prefix_and_keeps_original_urls(self):
        code = """
import json
import django
django.setup()
from django.conf import settings
from django.test import Client
from django.urls import resolve, reverse
path = reverse('radar_institutional:ping')
response = Client().get(path)
print(json.dumps({
    'installed': 'radar_institutional.apps.InstitutionalConfig' in settings.INSTALLED_APPS,
    'middleware': 'radar_institutional.middleware.InstitutionalHeaders' in settings.MIDDLEWARE,
    'route': path,
    'namespace': resolve(path).namespace,
    'status': response.status_code,
    'body': response.json(),
    'header': response.get('X-Fictitious-Hook'),
    'original': reverse('backend-home'),
    'api': resolve(settings.BACKEND_PATH_PREFIX + '/api/v1/events/').url_name,
}))
"""
        for prefix in ('', '/backend'):
            with self.subTest(prefix=prefix):
                result = self.probe(code, enabled=True, stub=True, prefix=prefix)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    json.loads(result.stdout),
                    {
                        'installed': True,
                        'middleware': True,
                        'route': prefix + '/institutional/ping/',
                        'namespace': 'radar_institutional',
                        'status': 200,
                        'body': {'stub': True},
                        'header': 'active',
                        'original': prefix + '/',
                        'api': 'event-list',
                    },
                )

    def test_public_navigation_exposes_only_global_availability_and_fixed_home_link(self):
        code = """
import importlib.util, json, sys
from django.conf import settings
if not settings.RADAR_INSTITUTIONAL_ENABLED:
    original = importlib.util.find_spec
    def forbidden(name, *args, **kwargs):
        if name == 'radar_institutional':
            raise AssertionError('disabled navigation probed private package')
        return original(name, *args, **kwargs)
    importlib.util.find_spec = forbidden
import django
django.setup()
from django.test import Client
from django.urls import reverse
home = reverse('backend-home')
portal = Client().get(home)
capabilities = Client().get(reverse('auth-capabilities'))
private_home = reverse('radar_institutional:home') if settings.RADAR_INSTITUTIONAL_ENABLED else None
print(json.dumps({
    'portal_status': portal.status_code,
    'capabilities_status': capabilities.status_code,
    'institutional_enabled': capabilities.json()['institutional_enabled'],
    'private_fields': sorted(set(capabilities.json()) & {
        'user', 'user_id', 'email', 'organization', 'organization_id',
        'installation', 'installations', 'membership', 'role',
    }),
    'link': private_home is not None and f'href="{private_home}"' in portal.content.decode(),
    'portal_explains_authorization': (
        'Su disponibilidad no concede acceso' in portal.content.decode()
    ),
    'portal_mentions_module': 'Portal institucional' in portal.content.decode(),
    'localized_explanations': [
        phrase in Client().get(home, HTTP_ACCEPT_LANGUAGE=language).content.decode()
        for language, phrase in (
            ('en', 'Availability does not grant access'),
            ('fr', 'Sa disponibilité ne donne pas accès'),
            ('pt', 'A sua disponibilidade não concede acesso'),
        )
    ],
    'private_imported': any(name.startswith('radar_institutional') for name in sys.modules),
}))
"""
        for enabled in (False, True):
            for prefix in ('', '/backend'):
                with self.subTest(enabled=enabled, prefix=prefix):
                    result = self.probe(code, enabled=enabled, stub=True, prefix=prefix)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(
                        json.loads(result.stdout),
                        {
                            'portal_status': 200,
                            'capabilities_status': 200,
                            'institutional_enabled': enabled,
                            'private_fields': [],
                            'link': enabled,
                            'portal_explains_authorization': enabled,
                            'portal_mentions_module': enabled,
                            'localized_explanations': [enabled, enabled, enabled],
                            'private_imported': enabled,
                        },
                    )

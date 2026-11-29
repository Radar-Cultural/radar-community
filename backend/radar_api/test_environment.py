import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.test import SimpleTestCase


class InstanceEnvironmentTests(SimpleTestCase):
    def probe(self, env_file, overrides=None):
        env = dict(os.environ)
        for name in ('DEBUG', 'BACKEND_PATH_PREFIX', 'SESSION_COOKIE_NAME', 'DJANGO_STATIC_ROOT'):
            env.pop(name, None)
        env['DJANGO_ENV_FILE'] = str(env_file)
        env.update(overrides or {})
        code = (
            'import json; from radar_api import settings as s; '
            'print(json.dumps([s.DEBUG,s.BACKEND_PATH_PREFIX,s.SESSION_COOKIE_NAME,str(s.STATIC_ROOT)]))'
        )
        return subprocess.run(
            [sys.executable, '-c', code],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )

    def test_two_instances_load_different_private_files_and_static_roots(self):
        with TemporaryDirectory() as directory:
            for instance in ('production', 'test'):
                env_file = Path(directory) / f'.env.{instance}'
                static_root = Path(directory) / f'static-{instance}'
                env_file.write_text(
                    'DEBUG=True\nBACKEND_PATH_PREFIX=/backend\n'
                    f'SESSION_COOKIE_NAME=radar_{instance}\nDJANGO_STATIC_ROOT={static_root}\n'
                )
                result = self.probe(env_file)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    json.loads(result.stdout),
                    [True, '/backend', f'radar_{instance}', str(static_root)],
                )

    def test_explicit_process_environment_has_precedence(self):
        with TemporaryDirectory() as directory:
            env_file = Path(directory) / '.env.test'
            env_file.write_text('DEBUG=True\nBACKEND_PATH_PREFIX=/backend\n')
            result = self.probe(env_file, {'BACKEND_PATH_PREFIX': '/preview'})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)[1], '/preview')

    def test_missing_explicit_file_fails_instead_of_loading_local_configuration(self):
        with TemporaryDirectory() as directory:
            result = self.probe(Path(directory) / 'missing.env')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('DJANGO_ENV_FILE', result.stderr)

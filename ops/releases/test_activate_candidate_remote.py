import argparse
import contextlib
import io
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import activate_candidate_remote as module


class ActivationPreparationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='radar-activation-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_release_identifier_rejects_paths_and_other_projects(self):
        self.assertEqual(module.release_id('20261129-reviewed-abc'), '20261129-reviewed-abc')
        for value in ('../20261129-a', '20261129-a/other', 'luna', '20261129-a;bad'):
            with self.subTest(value=value), self.assertRaises(module.ActivationError):
                module.release_id(value)

    def test_only_static_root_changes_in_environment_content(self):
        raw = (
            b"# operator comment\nDJANGO_SECRET_KEY='PRIVATE_FIXTURE'\n"
            b"DATABASE_URL='PRIVATE_DSN_FIXTURE'\nDJANGO_STATIC_ROOT=/old\n"
            b'PUBLIC_ACCOUNTS_ENABLED=False\n'
        )
        changed = module.replace_static_root(raw, Path('/new'))
        self.assertEqual(
            changed, raw.replace(b'DJANGO_STATIC_ROOT=/old', b'DJANGO_STATIC_ROOT=/new')
        )

    def test_atomic_environment_preserves_owner_mode_and_other_content(self):
        path = self.root / 'private.env'
        path.write_bytes(b'fixture')
        path.chmod(0o640)
        before = path.stat()
        try:
            os.setxattr(path, 'user.radar-fixture', b'preserved')
            has_xattr = True
        except OSError:
            has_xattr = False
        module.atomic_environment(path, b'new fixture', before)
        self.assertEqual(path.read_bytes(), b'new fixture')
        self.assertEqual(
            (path.stat().st_uid, path.stat().st_gid, stat.S_IMODE(path.stat().st_mode)),
            (before.st_uid, before.st_gid, 0o640),
        )
        if has_xattr:
            self.assertEqual(os.getxattr(path, 'user.radar-fixture'), b'preserved')

    def test_cached_asset_collision_never_overwrites_either_file(self):
        old = self.root / 'old'
        new = self.root / 'new'
        old.mkdir()
        new.mkdir()
        (old / 'same.js').write_bytes(b'old cached file')
        (new / 'same.js').write_bytes(b'new file with colliding name')
        with self.assertRaises(module.ActivationError):
            module.merge_tree(old, new)
        self.assertEqual((old / 'same.js').read_bytes(), b'old cached file')
        self.assertEqual((new / 'same.js').read_bytes(), b'new file with colliding name')

    def test_asset_symlink_and_path_traversal_are_rejected(self):
        old = self.root / 'old'
        new = self.root / 'new'
        old.mkdir()
        new.mkdir()
        (self.root / 'private').write_text('fixture')
        (old / 'link.js').symlink_to(self.root / 'private')
        with self.assertRaises(module.ActivationError):
            module.merge_tree(old, new)
        with self.assertRaises(module.ActivationError):
            module.safe_relative('../private')

    def test_public_directories_remain_traversable_under_private_umask(self):
        previous = os.umask(0o077)
        try:
            module.public_directory(self.root / 'public' / 'release', self.root)
        finally:
            os.umask(previous)
        self.assertEqual(stat.S_IMODE((self.root / 'public').stat().st_mode), 0o755)
        self.assertEqual(stat.S_IMODE((self.root / 'public' / 'release').stat().st_mode), 0o755)
        (self.root / 'symlink').symlink_to(self.root / 'public', target_is_directory=True)
        with self.assertRaises(module.ActivationError):
            module.public_directory(self.root / 'symlink' / 'unsafe', self.root)

    def test_hashed_static_retains_all_manifest_assets_and_compression(self):
        old = self.root / 'old'
        new = self.root / 'new'
        old.mkdir()
        new.mkdir()
        name = 'admin.012345abcdef.css'
        (old / name).write_bytes(b'old css')
        (old / (name + '.gz')).write_bytes(b'compressed fixture')
        (old / 'staticfiles.json').write_text(json.dumps({'paths': {'admin.css': name}}))
        retained = module.retain_hashed_static(old, new)
        self.assertEqual(set(retained), {name, name + '.gz'})
        for key, value in retained.items():
            self.assertEqual(module.file_hash(new / key), value)
        (old / 'staticfiles.json').write_text(json.dumps({'paths': {'admin.css': '../private'}}))
        with self.assertRaises(module.ActivationError):
            module.retain_hashed_static(old, new)

    def test_unrelated_service_cannot_be_mutated(self):
        activator = module.Activator(argparse.Namespace())
        activator.run = Mock()
        with self.assertRaises(module.ActivationError):
            activator.systemd('restart', 'luna.service')
        activator.run.assert_not_called()

    def test_production_scope_refuses_test_service_and_database(self):
        activator = module.Activator(argparse.Namespace(only_production=True))
        activator.run = Mock()
        activator.instances = [{'name': 'production', 'database': 'radar_community_prod'}]
        activator.assert_scope()
        for unit in (
            'radar-community-test.service',
            'radar-community-clean-test.timer',
            'radar-community-luna-sync-test.timer',
            'luna.service',
        ):
            with self.subTest(unit=unit), self.assertRaises(module.ActivationError):
                activator.systemd('stop', unit)
        activator.run.assert_not_called()
        with self.assertRaises(module.ActivationError):
            activator.assert_scope({'name': 'test', 'database': 'radar_community_test'})
        activator.systemd('restart', 'radar-community-production.service')
        activator.run.assert_called_once()

    def test_production_guard_detects_changes_to_protected_test_links(self):
        activator = module.Activator(argparse.Namespace(only_production=True))
        link = self.root / 'test-current'
        link.symlink_to('/fixture/test-old')
        activator.protected_test_links = {link: '/fixture/test-old'}
        activator.assert_global_unchanged()
        link.unlink()
        link.symlink_to('/fixture/test-other')
        with self.assertRaises(module.ActivationError):
            activator.assert_global_unchanged()

    def test_mutually_exclusive_instance_scopes_are_refused(self):
        with self.assertRaises(module.ActivationError):
            module.Activator(argparse.Namespace(only_test=True, only_production=True))

    def test_backward_or_destructive_migration_is_not_approved(self):
        activator = module.Activator(argparse.Namespace())
        activator.python = Path('/unused/python')
        activator.environment = Mock(return_value={})
        item = {'user': 'fixture', 'name': 'test', 'database': 'radar_community_test'}
        payload = {
            'database': item['database'],
            'port': 55433,
            'debug': False,
            'prefix': '/backend',
            'flags': {key: False for key in module.FLAGS},
            'plan': [{'app': 'events', 'name': '9999_delete', 'operations': ['DeleteModel']}],
        }
        activator.run = Mock(return_value=json.dumps(payload).encode())
        with self.assertRaises(module.ActivationError):
            activator.inspect_database(item)

    def test_rollback_does_not_restart_apis_after_failed_integrity_gate(self):
        activator = module.Activator(argparse.Namespace())
        activator.stopped = True
        activator.integrity_failed = True
        activator.instances = [{'unit': 'radar-community-production.service'}]
        activator.systemd = Mock()
        activator.save_state = Mock()
        activator.rollback()
        activator.systemd.assert_not_called()
        self.assertEqual(activator.state['phase'], 'failed_integrity_requires_inspection')

    def test_default_entrypoint_is_plan_only_and_never_creates_lock(self):
        arguments = [
            'activate_candidate_remote.py',
            '--archive',
            '/unused/a',
            '--manifest',
            '/unused/m',
            '--sha256',
            '0' * 64,
            '--release-id',
            '20261129-fixture',
            '--expected-current',
            '20261129-old',
            '--only-test',
        ]
        with (
            patch('sys.argv', arguments),
            patch.object(
                module.Activator, 'plan', return_value={'ok': True, 'mode': 'plan'}
            ) as plan,
            patch.object(module.Activator, 'apply') as apply,
            patch.object(module.os, 'open') as opened,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(module.main(), 0)
        plan.assert_called_once()
        apply.assert_not_called()
        opened.assert_not_called()

    def test_inspection_program_compiles_without_running_or_connecting(self):
        compile(module.inspection_program(), '<inspection-fixture>', 'exec')


if __name__ == '__main__':
    unittest.main()


class ActivationSequenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='radar-sequence-test-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / 'radar'
        self.root.mkdir()
        self.state = self.base / 'state'
        self.state.mkdir()
        self.web = self.base / 'web'
        self.web.mkdir()
        for name, value in [('ROOT', self.root), ('STATE', self.state), ('WEB_ROOT', self.web)]:
            manager = patch.object(module, name, value)
            manager.start()
            self.addCleanup(manager.stop)
        self.args = argparse.Namespace(
            release_id='20261129-fixture',
            approved_plan_production='0' * 64,
            approved_plan_test='0' * 64,
        )
        self.activation = module.Activator(self.args)
        a = self.activation
        a.candidate = self.root / 'releases' / 'new'
        a.candidate.mkdir(parents=True)
        self.old = self.root / 'releases' / 'old'
        self.old.mkdir()
        a.deployment = self.root / 'deployments' / 'new'
        a.verified = {'archive_sha256': 'a' * 64}
        a.links = {self.root / 'current': str(self.old)}
        (self.root / 'current').symlink_to(self.old)
        self.events = []
        for name in ('production', 'test'):
            env = self.base / (name + '.env')
            raw = b'DEBUG=False\nDJANGO_STATIC_ROOT=/old\n'
            env.write_bytes(raw)
            env.chmod(0o640)
            oldfront = self.old / name
            oldfront.mkdir()
            host = 'radarcultural.mx' if name == 'production' else 'test.radarcultural.mx'
            link = self.web / host / 'current'
            link.parent.mkdir()
            link.symlink_to(oldfront)
            a.links[link] = str(oldfront)
            a.instances.append(
                {
                    'name': name,
                    'host': host,
                    'unit': 'radar-community-' + name + '.service',
                    'env_path': env,
                    'raw': raw,
                    'metadata': env.stat(),
                    'old_static': self.base / 'oldstatic',
                    'new_static': self.state / name / 'static-releases' / 'new',
                    'inspection': {'plan_sha256': '0' * 64, 'database_bytes': 0},
                    'database': 'radar_community_' + name,
                }
            )

        def run(command, **kw):
            if kw.get('output') is not None:
                kw['output'].write(b'PGDMP fixture')
            self.events.append(('command', command[0]))
            return b''

        a.run = Mock(side_effect=run)
        a.prepare_files = Mock()

        def pause():
            a.paused = ['radar-community-backup.timer']

        a.pause_timers = Mock(side_effect=pause)
        a.systemd = Mock(side_effect=lambda action, unit: self.events.append((action, unit)))
        a.inspect_database = Mock(return_value={'plan_sha256': '0' * 64})
        a.verify_candidate = Mock()
        a.django = Mock(
            side_effect=lambda item, *args, **kw: self.events.append(
                ('django', item['name'], args[0])
            )
        )

        def rows(item, comparison=False):
            self.events.append(('gate', item['name'], comparison))
            self.assertEqual((self.root / 'current').resolve(), self.old)
            for i in a.instances:
                self.assertEqual(i['env_path'].read_bytes(), i['raw'])
            return {'ok': True}

        a.capture_rows = Mock(side_effect=rows)

        def health(item):
            self.events.append(('health', item['name']))
            self.assertEqual((self.root / 'current').resolve(), a.candidate)
            for i in a.instances:
                self.assertEqual(
                    i['env_path'].read_bytes(),
                    module.replace_static_root(i['raw'], i['new_static']),
                )

        a.health = Mock(side_effect=health)

    def test_activation_changes_links_only_after_both_full_row_gates(self):
        result = self.activation.apply()
        self.assertTrue(result['database_rows_preserved'])
        self.assertFalse(result['public_domain_verified'])
        self.assertEqual(self.activation.state['phase'], 'activated_loopback_verified')
        gates = [i for i, event in enumerate(self.events) if event[0] == 'gate']
        health = [i for i, event in enumerate(self.events) if event[0] == 'health']
        self.assertEqual(len(gates), 4)
        self.assertLess(max(gates), min(health))
        self.activation.systemd.assert_any_call('start', 'radar-community-backup.timer')
        self.assertEqual((self.root / 'current').resolve(), self.activation.candidate)

    def test_health_failure_rolls_back_only_code_env_links_and_restores_timer(self):
        self.activation.health = Mock(side_effect=module.ActivationError('fixture health failure'))
        with (
            patch.object(module.time, 'monotonic', side_effect=[0, 100]),
            self.assertRaises(module.ActivationError),
        ):
            self.activation.apply()
        self.assertEqual((self.root / 'current').resolve(), self.old)
        for item in self.activation.instances:
            self.assertEqual(item['env_path'].read_bytes(), item['raw'])
        self.activation.systemd.assert_any_call('start', 'radar-community-backup.timer')
        self.activation.systemd.assert_any_call('start', 'radar-community-production.service')
        self.assertEqual(self.activation.state['recovery_errors'], [])
        self.assertFalse(self.activation.state['database_rollback'])

    def test_failed_post_migration_gate_leaves_api_stopped_without_activation(self):
        original = self.activation.capture_rows.side_effect

        def failed(item, comparison=False):
            if comparison:
                raise module.ActivationError('fixture indeterminate preservation')
            return original(item, comparison=comparison)

        self.activation.capture_rows.side_effect = failed
        with self.assertRaises(module.ActivationError):
            self.activation.apply()
        self.assertEqual((self.root / 'current').resolve(), self.old)
        calls = self.activation.systemd.call_args_list
        self.assertFalse(
            any(c.args[0] == 'start' and c.args[1].endswith('.service') for c in calls)
        )
        self.activation.systemd.assert_any_call('start', 'radar-community-backup.timer')
        self.assertEqual(self.activation.state['phase'], 'failed_integrity_requires_inspection')


class StaticManifestEdgeTests(unittest.TestCase):
    def test_actual_django_manifest_hash_without_extension_and_font_compression(self):
        with tempfile.TemporaryDirectory(prefix='radar-static-manifest-') as temporary:
            root = Path(temporary)
            old = root / 'old'
            new = root / 'new'
            old.mkdir()
            new.mkdir()
            license_name = 'events/fonts/LICENSE-syne.012345abcdef'
            font_name = 'events/fonts/poppins.abcdef012345.woff2'
            paths = {
                'events/fonts/LICENSE-syne': license_name,
                'events/fonts/poppins.woff2': font_name,
            }
            for name in (license_name, font_name):
                for suffix in ('', '.gz', '.br'):
                    file = old / (name + suffix)
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_bytes((name + suffix).encode())
            (old / 'staticfiles.json').write_text(
                json.dumps({'paths': paths, 'version': '1.1', 'hash': 'fixture'})
            )
            retained = module.retain_hashed_static(old, new)
            self.assertEqual(len(retained), 6)
            for relative, expected in retained.items():
                self.assertEqual(module.file_hash(new / relative), expected)

    def test_parent_symlink_in_old_static_manifest_never_copies_outside_root(self):
        with tempfile.TemporaryDirectory(prefix='radar-static-no-leak-') as temporary:
            root = Path(temporary)
            old = root / 'old'
            new = root / 'new'
            outside = root / 'outside'
            old.mkdir()
            new.mkdir()
            outside.mkdir()
            (outside / 'private.012345abcdef.txt').write_bytes(b'PRIVATE TEST FIXTURE')
            (old / 'nested').symlink_to(outside, target_is_directory=True)
            (old / 'staticfiles.json').write_text(
                json.dumps({'paths': {'original.txt': 'nested/private.012345abcdef.txt'}})
            )
            with self.assertRaises(module.ActivationError):
                module.retain_hashed_static(old, new)
            self.assertEqual(list(new.rglob('*')), [])


class OnlyTestScopeTests(unittest.TestCase):
    def setUp(self):
        ActivationSequenceTests.setUp(self)
        self.sys = self.base / 'systemd'
        self.sys.mkdir()
        manager = patch.object(module, 'SYSTEMD_ROOT', self.sys)
        manager.start()
        self.addCleanup(manager.stop)
        a = self.activation
        a.only_test = True
        a.args.only_test = True
        a.backend_link = self.root / 'instances/test/current'
        a.global_target = os.readlink(self.root / 'current')
        a.instances = [item for item in a.instances if item['name'] == 'test']
        test_front = self.web / 'test.radarcultural.mx/current'
        a.links = {a.backend_link: None, test_front: os.readlink(test_front)}
        a.unit_dropin = self.sys / 'radar-community-test.service.d/90-radar-test-release.conf'
        a.unit_original = None
        a.unit_metadata = None
        a.unit_new = (
            '[Service]\nWorkingDirectory='
            + str(a.backend_link / 'backend')
            + '\nExecStart=\nExecStart='
            + str(a.backend_link / 'venv/bin/gunicorn')
            + ' radar_api.wsgi:application --bind 127.0.0.1:8211 --workers 1 --threads 2\n'
        ).encode()
        a.property = Mock(
            side_effect=lambda unit, name: (
                str(a.backend_link / 'backend')
                if name == 'WorkingDirectory'
                else str(a.backend_link / 'venv/bin/gunicorn')
            )
        )
        a.backup_guard = Mock()
        a.private_path = self.state / 'activations/20261129-fixture-test'
        a.deployment = self.root / 'deployments/20261129-fixture-test'
        a.pause_timers = Mock(
            side_effect=lambda: setattr(a, 'paused', ['radar-community-clean-test.timer'])
        )
        self.production_environment = self.base / 'production.env'
        self.production_environment.write_bytes(b'PRODUCTION DO NOT READ OR CHANGE')
        self.production_front = self.web / 'radarcultural.mx/current'
        self.production_target = os.readlink(self.production_front)
        original_rows = a.capture_rows.side_effect

        def rows(item, comparison=False):
            self.assertEqual(item['name'], 'test')
            self.assertEqual(item['database'], 'radar_community_test')
            return original_rows(item, comparison=comparison)

        a.capture_rows.side_effect = rows

        def health(item):
            self.assertEqual(item['name'], 'test')
            self.assertEqual((self.root / 'current').resolve(), self.old)
            self.assertEqual(a.backend_link.resolve(), a.candidate)

        a.health = Mock(side_effect=health)

    def assert_production_unchanged(self):
        self.assertEqual((self.root / 'current').resolve(), self.old)
        self.assertEqual(os.readlink(self.production_front), self.production_target)
        self.assertEqual(
            self.production_environment.read_bytes(), b'PRODUCTION DO NOT READ OR CHANGE'
        )
        self.assertFalse((self.sys / 'radar-community-production.service.d').exists())
        self.assertFalse((self.activation.private_path / 'production.env.backup').exists())
        self.assertFalse((self.activation.private_path / 'production.dump').exists())
        for call in self.activation.systemd.call_args_list:
            self.assertIn(
                call.args[1], {'radar-community-test.service', 'radar-community-clean-test.timer'}
            )

    def test_success_is_persistent_test_isolation_without_any_production_write(self):
        result = self.activation.apply()
        self.assertEqual(result['scope'], 'test_only')
        self.assert_production_unchanged()
        self.assertEqual(self.activation.backend_link.resolve(), self.activation.candidate)
        self.assertEqual(self.activation.unit_dropin.read_bytes(), self.activation.unit_new)
        self.activation.run.assert_any_call(
            ['systemctl', 'daemon-reload'], label='reload test drop-in'
        )
        self.assertEqual(len(self.activation.capture_rows.call_args_list), 2)

    def test_failed_test_health_removes_first_dropin_link_and_restores_only_test(self):
        self.activation.health = Mock(side_effect=module.ActivationError('test health fixture'))
        with (
            patch.object(module.time, 'monotonic', side_effect=[0, 100]),
            self.assertRaises(module.ActivationError),
        ):
            self.activation.apply()
        self.assert_production_unchanged()
        self.assertFalse(self.activation.backend_link.is_symlink())
        self.assertFalse(self.activation.unit_dropin.exists())
        self.assertEqual(
            self.activation.instances[0]['env_path'].read_bytes(),
            self.activation.instances[0]['raw'],
        )
        self.assertEqual(self.activation.state['recovery_errors'], [])

    def test_only_test_mutator_rejects_production_and_shared_timers(self):
        a = self.activation
        for target in (
            'radar-community-production.service',
            'radar-community-backup.timer',
            'radar-community-health.timer',
        ):
            with self.subTest(target=target), self.assertRaises(module.ActivationError):
                module.Activator.systemd(a, 'stop', target)
        for item in (
            {'name': 'production', 'database': 'radar_community_prod'},
            {'name': 'test', 'database': 'radar_community_prod'},
        ):
            with self.subTest(item=item), self.assertRaises(module.ActivationError):
                a.environment(item)

    def test_shared_backup_running_or_due_nearby_aborts_without_stopping_it(self):
        a = self.activation
        a.args.maintenance_window_seconds = 900
        a.property = Mock(return_value='active')
        with self.assertRaises(module.ActivationError):
            module.Activator.backup_guard(a)
        a.property = Mock(
            side_effect=lambda unit, name: (
                'inactive'
                if unit.endswith('.service')
                else ('active' if name == 'ActiveState' else 'date fixture')
            )
        )
        a.run = Mock(return_value=b'1')
        with self.assertRaises(module.ActivationError):
            module.Activator.backup_guard(a)
        self.assertFalse(a.systemd.called)

    def test_test_unit_rewrites_only_executable_and_keeps_existing_runtime_arguments(self):
        old = self.root / 'current'
        new = self.root / 'instances/test/current'
        arguments = (
            str(old / 'venv/bin/gunicorn')
            + ' radar_api.wsgi:application --bind 127.0.0.1:8211 --workers 1 --threads 2'
            + ' --timeout 60 --max-requests 500 --max-requests-jitter 50'
        )
        value = (
            '{ path='
            + str(old / 'venv/bin/gunicorn')
            + ' ; argv[]='
            + arguments
            + ' ; ignore_errors=no ; start_time=[] ; }'
        )
        actual = module.test_unit_command(value, old, new)
        self.assertEqual(
            actual,
            arguments.replace(str(old / 'venv/bin/gunicorn'), str(new / 'venv/bin/gunicorn'), 1),
        )
        with self.assertRaises(module.ActivationError):
            module.test_unit_command(value.replace('--workers 1', '--workers 2'), old, new)


class OnlyTestReadOnlyPlanTests(unittest.TestCase):
    def test_plan_never_reads_production_environment_database_or_unit(self):
        with tempfile.TemporaryDirectory(prefix='radar-only-test-plan-') as temporary:
            base = Path(temporary)
            root = base / 'radar'
            state = base / 'state'
            web = base / 'web'
            envroot = base / 'env'
            sysroot = base / 'systemd'
            for path in (root, state, web, envroot, sysroot):
                path.mkdir()
            identifier = '20261129-fixture'
            old = root / 'releases/20261129-old'
            old.mkdir(parents=True)
            candidate = root / 'releases' / identifier
            (candidate / 'backend').mkdir(parents=True)
            requirements = candidate / 'backend/requirements.txt'
            requirements.write_bytes(b'fixture dependencies')
            dependency = module.file_hash(requirements)
            runtime = root / 'venvs' / (dependency[:20] + '-runtime')
            runtime.mkdir(parents=True)
            (runtime / 'radar-requirements.sha256').write_text(dependency + '\n')
            (candidate / 'venv').symlink_to(runtime)
            (root / 'current').symlink_to(old)
            oldfront = old / 'frontend'
            oldfront.mkdir()
            testweb = web / 'test.radarcultural.mx'
            testweb.mkdir()
            (testweb / 'current').symlink_to(oldfront)
            oldstatic = state / 'test/static'
            oldstatic.mkdir(parents=True)
            testenv = envroot / 'test.env'
            testenv.write_bytes(b'fixture environment')
            (envroot / 'production.env').write_bytes(b'MUST NEVER BE READ')
            manifest = base / 'manifest.json'
            manifest.write_text(json.dumps({'files': {'backend/requirements.txt': {}}}))
            args = argparse.Namespace(
                release_id=identifier,
                expected_current='20261129-old',
                expected_test_current=None,
                only_test=True,
                maintenance_window_seconds=900,
                archive=base / 'unused.tar.gz',
                manifest=manifest,
                sha256='a' * 64,
            )

            def environment(path):
                self.assertEqual(path, testenv)
                return (
                    testenv.read_bytes(),
                    {'DJANGO_STATIC_ROOT': str(oldstatic)},
                    'radar_community_test',
                )

            global_link = root / 'current'
            test_link = root / 'instances/test/current'
            executable = str(global_link / 'venv/bin/gunicorn')
            command = (
                '{ path='
                + executable
                + ' ; argv[]='
                + executable
                + ' radar_api.wsgi:application --bind 127.0.0.1:8211 --workers 1 --threads 2'
                + ' ; ignore_errors=no ; }'
            )

            def property_(unit, name):
                self.assertNotIn('production', unit)
                if unit == 'radar-community-test.service':
                    return {
                        'User': 'radar-test',
                        'WorkingDirectory': str(global_link / 'backend'),
                        'ExecStart': command,
                        'EnvironmentFiles': str(testenv),
                        'ActiveState': 'active',
                    }[name]
                if unit == 'radar-community-clean-test.timer':
                    return (
                        'active' if name == 'ActiveState' else 'radar-community-clean-test.service'
                    )
                if unit in ('radar-community-backup.service', 'radar-community-backup.timer'):
                    return 'inactive'
                self.fail('Unexpected unit read ' + unit)

            def inspect(item):
                self.assertEqual(item['name'], 'test')
                self.assertEqual(item['database'], 'radar_community_test')
                return {'plan_sha256': '0' * 64, 'database_bytes': 0}

            with (
                patch.object(module, 'ROOT', root),
                patch.object(module, 'STATE', state),
                patch.object(module, 'ENV_ROOT', envroot),
                patch.object(module, 'WEB_ROOT', web),
                patch.object(module, 'SYSTEMD_ROOT', sysroot),
                patch.object(module.os, 'geteuid', return_value=0),
                patch.object(
                    module,
                    'verify_snapshot',
                    return_value={'release_id': identifier, 'archive_sha256': 'a' * 64},
                ),
                patch.object(module, 'read_environment', side_effect=environment) as read_env,
            ):
                activation = module.Activator(args)
                activation.verify_candidate = Mock()
                activation.inspect_database = Mock(side_effect=inspect)
                activation.property = Mock(side_effect=property_)
                activation.run = Mock(
                    return_value=(
                        b'radar-community-clean-test.timer loaded active waiting\n'
                        b'radar-community-backup.timer loaded active waiting\n'
                        b'radar-community-clean-production.timer loaded active waiting\n'
                    )
                )
                result = activation.plan()
            self.assertEqual(set(result['instances']), {'test'})
            self.assertEqual(
                result['pause_active_radar_timers'], ['radar-community-clean-test.timer']
            )
            self.assertNotIn(global_link, activation.links)
            self.assertIn(test_link, activation.links)
            self.assertFalse(test_link.exists())
            self.assertEqual(global_link.resolve(), old)
            self.assertEqual(read_env.call_count, 1)
            self.assertEqual(activation.inspect_database.call_count, 1)
            self.assertFalse((state / 'activations').exists())


class ExistingTestIsolationRollbackTests(unittest.TestCase):
    setUp = OnlyTestScopeTests.setUp
    assert_production_unchanged = OnlyTestScopeTests.assert_production_unchanged

    def test_existing_isolated_dropin_and_backend_link_restore_after_failed_health(self):
        a = self.activation
        a.backend_link.parent.mkdir(parents=True)
        a.backend_link.symlink_to(self.old)
        a.links[a.backend_link] = str(self.old)
        a.unit_dropin.parent.mkdir(parents=True)
        old = b'[Service]\n# previous test-only revision\n'
        a.unit_dropin.write_bytes(old)
        a.unit_dropin.chmod(0o644)
        a.unit_original = old
        a.unit_metadata = a.unit_dropin.stat()
        a.health = Mock(side_effect=module.ActivationError('fixture failed isolated test'))
        with (
            patch.object(module.time, 'monotonic', side_effect=[0, 100]),
            self.assertRaises(module.ActivationError),
        ):
            a.apply()
        self.assertEqual(a.backend_link.resolve(), self.old)
        self.assertEqual(a.unit_dropin.read_bytes(), old)
        self.assertEqual(stat.S_IMODE(a.unit_dropin.stat().st_mode), 0o644)
        self.assert_production_unchanged()

import argparse
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import activate_candidate_remote as module


class ExistingTestConfigurationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='radar-existing-test-config-')
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'test.env'
        self.path.write_text(
            'DEBUG=False\n'
            'DATABASE_URL=postgresql://fixture@127.0.0.1:55433/radar_community_test\n'
            'PUBLIC_ACCOUNTS_ENABLED="True"\n'
            'COMMUNITY_CONTRIBUTIONS_ENABLED=True\n'
            'WEB_PUSH_ENABLED=yes\n'
            'ORGANIZATION_REQUESTS_ENABLED=1\n'
            'DJANGO_STATIC_ROOT=/fixture/static\n'
        )
        self.digest = hashlib.sha256(self.path.read_bytes()).hexdigest()

    def read(self, **kwargs):
        # Only simulate root ownership; parse the real temporary file and its bytes.
        with patch.object(module, 'regular') as regular:
            result = module.read_environment(self.path, **kwargs)
        regular.assert_called_once_with(self.path, private=True)
        return result

    def args(self, **overrides):
        values = {
            'only_test': True,
            'only_production': False,
            'preserve_existing_feature_flags': True,
            'expected_test_environment_sha256': self.digest,
        }
        return argparse.Namespace(**(values | overrides))

    def test_existing_enabled_flags_are_preserved_only_with_matching_hash(self):
        original = self.path.read_bytes()
        raw, values, database = self.read(preserve_flags=True, expected_sha256=self.digest)
        self.assertEqual(raw, original)
        self.assertEqual(database, 'radar_community_test')
        flags = module.environment_flags(values)
        self.assertTrue(flags['PUBLIC_ACCOUNTS_ENABLED'])
        self.assertTrue(flags['WEB_PUSH_ENABLED'])
        self.assertFalse(flags['TRANSACTIONAL_EMAIL_ENABLED'])
        self.assertFalse(flags['RADAR_INSTITUTIONAL_ENABLED'])
        updated = module.replace_static_root(raw, Path('/fixture/new-static'))
        self.assertEqual(updated, original.replace(b'/fixture/static', b'/fixture/new-static'))
        self.assertEqual(self.path.read_bytes(), original)

    def test_closed_default_still_refuses_enabled_flags(self):
        with self.assertRaises(module.ActivationError):
            self.read()

    def test_missing_hash_changed_environment_debug_and_private_module_fail(self):
        original = self.path.read_bytes()
        for suffix, digest in (
            (b'', None),
            (b'# concurrent change\n', self.digest),
            (b'DEBUG=True\n', None),
            (b'RADAR_INSTITUTIONAL_ENABLED=True\n', None),
            (b'HARVESTING_ENABLED=perhaps\n', None),
        ):
            raw = (
                original.replace(b'DEBUG=False', b'DEBUG=True')
                if suffix == b'DEBUG=True\n'
                else original + suffix
            )
            self.path.write_bytes(raw)
            expected = digest or hashlib.sha256(raw).hexdigest()
            if not suffix:
                expected = None
            with self.subTest(suffix=suffix), self.assertRaises(module.ActivationError):
                self.read(preserve_flags=True, expected_sha256=expected)

    def test_preservation_cannot_be_used_for_production_or_without_explicit_scope(self):
        for args in (
            self.args(only_test=False, only_production=True),
            self.args(only_test=False),
            self.args(expected_test_environment_sha256=None),
            self.args(preserve_existing_feature_flags=False),
        ):
            with self.subTest(args=args), self.assertRaises(module.ActivationError):
                module.Activator(args)

    def test_effective_flags_must_match_the_preserved_environment(self):
        _, values, _ = self.read(preserve_flags=True, expected_sha256=self.digest)
        activation = module.Activator(self.args())
        activation.python = Path('/fixture/python')
        activation.environment = Mock(return_value={})
        item = {
            'user': 'fixture',
            'name': 'test',
            'database': 'radar_community_test',
            'environment': values,
        }
        payload = {
            'database': item['database'],
            'port': 55433,
            'debug': False,
            'prefix': '/backend',
            'flags': module.environment_flags(values),
            'plan': [],
        }
        activation.run = Mock(return_value=json.dumps(payload).encode())
        self.assertEqual(activation.inspect_database(item), payload)
        payload['flags']['PUBLIC_ACCOUNTS_ENABLED'] = False
        activation.run.return_value = json.dumps(payload).encode()
        with self.assertRaises(module.ActivationError):
            activation.inspect_database(item)

    def test_public_capabilities_cannot_silently_close_or_open(self):
        _, values, _ = self.read(preserve_flags=True, expected_sha256=self.digest)
        activation = module.Activator(self.args())
        item = {'environment': values}
        capabilities = {
            'registration_enabled': True,
            'contributions_enabled': True,
            'site_integrations_enabled': False,
            'proposals_enabled': False,
        }
        activation.verify_capabilities(item, capabilities)
        for key in capabilities:
            with self.subTest(key=key), self.assertRaises(module.ActivationError):
                activation.verify_capabilities(item, capabilities | {key: not capabilities[key]})


class TestTimerIsolationTests(unittest.TestCase):
    def activation(self):
        activation = module.Activator(argparse.Namespace(only_test=True))
        activation.property = Mock(
            side_effect=lambda unit, prop: (
                'active' if prop == 'ActiveState' else unit.replace('.timer', '.service')
            )
        )
        activation.run = Mock()
        return activation

    def test_all_known_test_writers_are_selected_without_reading_production(self):
        activation = self.activation()
        known = {
            'radar-community-clean-test.timer',
            'radar-community-luna-sync-test.timer',
            'radar-community-reminders-test.timer',
            'radar-community-organization-requests-test.timer',
        }
        other = {
            'radar-community-backup.timer',
            'radar-community-reminders-production.timer',
            'other-application.timer',
        }
        selected = activation.select_timers('\n'.join(sorted(known | other)))
        self.assertEqual(set(selected), known)
        self.assertEqual({call.args[0] for call in activation.property.call_args_list}, known)
        for unit in selected:
            activation.systemd('stop', unit)
        self.assertEqual(activation.run.call_count, len(known))
        for unit in other:
            with self.subTest(unit=unit), self.assertRaises(module.ActivationError):
                activation.systemd('stop', unit)

    def test_unknown_or_changing_test_timer_aborts(self):
        activation = self.activation()
        with self.assertRaises(module.ActivationError):
            activation.select_timers('radar-community-new-writer-test.timer')
        activation.property.return_value = 'activating'
        activation.property.side_effect = None
        with self.assertRaises(module.ActivationError):
            activation.select_timers('radar-community-clean-test.timer')

    def test_in_flight_writer_is_awaited_even_when_its_timer_is_inactive(self):
        activation = self.activation()
        activation.active_timers = ['radar-community-clean-test.timer']
        activation.backup_guard = Mock()
        activation.save_state = Mock()
        activation.systemd = Mock()
        active = True

        def state(unit, prop):
            self.assertTrue(unit.endswith('-test.service'))
            self.assertEqual(prop, 'ActiveState')
            return (
                'active'
                if active and unit == 'radar-community-luna-sync-test.service'
                else 'inactive'
            )

        def finish(_seconds):
            nonlocal active
            active = False

        activation.property.side_effect = state
        with patch.object(module.time, 'sleep', side_effect=finish) as sleep:
            activation.pause_timers()
        sleep.assert_called_once_with(1)
        activation.systemd.assert_called_once_with('stop', 'radar-community-clean-test.timer')
        self.assertEqual(activation.paused, ['radar-community-clean-test.timer'])


if __name__ == '__main__':
    unittest.main()

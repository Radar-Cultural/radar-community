import hashlib
import io
import json
import sqlite3
import tarfile
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from build_snapshot import SnapshotError, build_snapshot, read_record
from verify_existing_rows import (
    VerificationError,
    allow_database,
    capture,
    compare,
    new_ledger,
    record_hash,
)
from verify_snapshot import ArtifactError, verify_snapshot


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='radar-snapshot-test-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.repository = self.base / 'repository'
        for name, content in {
            'backend/manage.py': 'print("fixture")',
            'backend/radar_api/settings.py': 'DEBUG = False',
            'backend/app.py': 'VERSION = 1',
            'backend/.env': 'PRIVATE_FIXTURE_DO_NOT_EXPORT',
            'backend/db.sqlite3': 'PRIVATE_DATABASE_FIXTURE',
            'backend/.venv/module.py': 'PRIVATE_ENV_FIXTURE',
            'backend/.git/config': 'PRIVATE_GIT_FIXTURE',
            'frontend/package.json': '{}',
            'frontend/dist/index.html': '<h1>Fixture</h1>',
            'frontend/dist/assets/main.js': 'console.log("fixture")',
        }.items():
            destination = self.repository / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(content)
        self.output = self.base / 'output'

    def test_snapshot_contains_only_selected_content_and_verifiable_manifest(self):
        report = build_snapshot(self.repository, self.output, 'fixture-release')
        archive = Path(report['archive'])
        self.assertEqual(report['archive_sha256'], read_record(archive)['sha256'])
        manifest = json.loads(Path(report['manifest']).read_text())
        with tarfile.open(archive) as package:
            names = package.getnames()
            self.assertIn('backend/app.py', names)
            self.assertIn('frontend/dist/assets/main.js', names)
            self.assertFalse(
                any(
                    '.env' in name or '.sqlite' in name or '.venv' in name or '.git' in name
                    for name in names
                )
            )
            for name, record in manifest['files'].items():
                content = package.extractfile(name).read()
                self.assertEqual(hashlib.sha256(content).hexdigest(), record['sha256'])
                self.assertEqual(len(content), record['size'])
        result = verify_snapshot(archive, Path(report['manifest']), report['archive_sha256'])
        self.assertTrue(result['ok'])
        with self.assertRaises(SnapshotError):
            build_snapshot(self.repository, self.output, 'fixture-release')

    def test_concurrent_edit_fails_without_publishing_package(self):
        target = self.repository / 'backend/app.py'
        original = read_record

        def modified(path, destination=None):
            record = original(path, destination)
            if path == target and destination is not None:
                target.write_text('VERSION = 2')
            return record

        with (
            patch('build_snapshot.read_record', side_effect=modified),
            self.assertRaises(SnapshotError),
        ):
            build_snapshot(self.repository, self.output, 'changed-release')
        self.assertFalse((self.output / 'changed-release.tar.gz').exists())

    def test_symlinks_and_private_key_material_are_rejected(self):
        target = self.repository / 'backend/app.py'
        target.unlink()
        outside = self.base / 'outside.txt'
        outside.write_text('private fixture')
        target.symlink_to(outside)
        with self.assertRaises(SnapshotError):
            build_snapshot(self.repository, self.output, 'symlink-release')
        target.unlink()
        target.write_text('-----BEGIN ' + 'PRIVATE KEY-----\nnot-a-real-key')
        with self.assertRaises(SnapshotError):
            build_snapshot(self.repository, self.output, 'private-key-release')

    def test_artifact_verifier_rejects_changed_content_and_path_traversal(self):
        report = build_snapshot(self.repository, self.output, 'fixture-release')
        archive_path = Path(report['archive'])
        with self.assertRaises(ArtifactError):
            verify_snapshot(archive_path, Path(report['manifest']), '0' * 64)
        for traversal in (False, True):
            target = self.output / f'tampered-{traversal}.tar.gz'
            with tarfile.open(archive_path) as original, tarfile.open(target, 'w:gz') as modified:
                for member in original:
                    if member.isdir():
                        modified.addfile(member)
                    else:
                        content = original.extractfile(member).read()
                        if not traversal and member.name == 'backend/app.py':
                            content = content.replace(b'1', b'2')
                        modified.addfile(member, io.BytesIO(content))
                if traversal:
                    escaped = tarfile.TarInfo('../escape.txt')
                    escaped.size = 3
                    modified.addfile(escaped, io.BytesIO(b'bad'))
            with self.subTest(traversal=traversal), self.assertRaises(ArtifactError):
                verify_snapshot(target, Path(report['manifest']), read_record(target)['sha256'])


class RowVerificationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='radar-ledger-test-')
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / 'baseline.sqlite3'
        self.database = 'radar_fixture_clone'
        self.columns = [['id', 'integer'], ['label', 'text']]

    def baseline(self, values, primary_key=None):
        ledger = new_ledger(self.path)
        for key, value in {'format': 1, 'database': self.database, 'complete': True}.items():
            ledger.execute('INSERT INTO metadata VALUES (?,?)', (key, json.dumps(value)))
        ledger.execute(
            'INSERT INTO tables VALUES (?,?,?,?,?)',
            (
                1,
                'public',
                'fixture',
                json.dumps(self.columns),
                json.dumps(primary_key or []),
            ),
        )
        for key_hash, row_hash in values:
            record_hash(ledger, 1, key_hash, row_hash)
        ledger.commit()
        ledger.close()

    def comparison(self, current_rows, columns=None, primary_key=None):
        descriptor = {
            ('public', 'fixture'): {'columns': columns or self.columns, 'pk': primary_key or []}
        }
        with (
            patch('verify_existing_rows.start_readonly', return_value=self.database),
            patch('verify_existing_rows.catalogue', return_value=descriptor),
            patch('verify_existing_rows.hashed_rows', return_value=iter(current_rows)) as reader,
        ):
            result = compare(object(), self.path, [self.database])
            if not result['details'][0]['schema_error']:
                self.assertEqual(reader.call_args.args[3], ['id', 'label'])
            return result

    def test_primary_keys_allow_additions_and_new_columns_but_reject_updates(self):
        original = (digest('original-key'), digest('original-value'))
        self.baseline([original], primary_key=['id'])
        added = (digest('new-key'), digest('new-value'))
        result = self.comparison(
            [original, added], columns=self.columns + [['extra', 'text']], primary_key=['id']
        )
        self.assertTrue(result['ok'])
        self.assertEqual(result['added'], 1)
        changed = self.comparison([(original[0], digest('edited-value'))], primary_key=['id'])
        self.assertFalse(changed['ok'])
        self.assertEqual(changed['changed'], 1)
        self.assertEqual(changed['deleted'], 0)
        deleted = self.comparison([], primary_key=['id'])
        self.assertFalse(deleted['ok'])
        self.assertEqual(deleted['deleted'], 1)

    def test_keyless_tables_preserve_original_multiset_counts(self):
        a, b, c = digest('a'), digest('b'), digest('c')
        self.baseline([(a, a), (a, a), (b, b)])
        intact = self.comparison([(a, a), (a, a), (b, b), (c, c)])
        self.assertTrue(intact['ok'])
        self.assertEqual(intact['added'], 1)
        replaced = self.comparison([(a, a), (b, b), (b, b)])
        self.assertFalse(replaced['ok'])
        self.assertEqual(replaced['deleted'], 1)
        self.assertEqual(replaced['added'], 1)

    def test_original_column_type_and_primary_key_are_immutable(self):
        self.baseline([(digest('key'), digest('row'))], primary_key=['id'])
        result = self.comparison(
            [], columns=[['id', 'integer'], ['label', 'varchar(50)']], primary_key=['id']
        )
        self.assertFalse(result['ok'])
        self.assertEqual(
            result['details'][0]['schema_error'], 'original_column_removed_or_type_changed'
        )
        result = self.comparison([], primary_key=['label'])
        self.assertFalse(result['ok'])
        self.assertEqual(result['details'][0]['schema_error'], 'original_primary_key_changed')

    def test_allowlist_never_accepts_another_application_or_implicit_target(self):
        allow_database('radar_community_test', ['radar_community_test'])
        for database, allowed in [
            ('radar_community_prod', ['radar_community_test']),
            ('luna', ['luna']),
        ]:
            with self.subTest(database=database), self.assertRaises(VerificationError):
                allow_database(database, allowed)

    def test_capture_includes_every_table_and_is_reusable_without_modifying_baseline(self):
        tables = {
            ('public', name): {'columns': self.columns, 'pk': ['id']}
            for name in (
                'django_migrations',
                'django_content_type',
                'auth_permission',
                'django_session',
            )
        }
        row = (digest('key'), digest('row'))
        with (
            patch('verify_existing_rows.start_readonly', return_value=self.database),
            patch('verify_existing_rows.catalogue', return_value=tables),
            patch('verify_existing_rows.hashed_rows', side_effect=lambda *args: iter([row])),
        ):
            result = capture(object(), self.path, [self.database])
            before = self.path.read_bytes()
            self.assertTrue(result['ok'])
            self.assertEqual(result['rows'], 4)
            self.assertEqual(len(result['details']), 4)
            self.assertTrue(compare(object(), self.path, [self.database])['ok'])
            self.assertEqual(before, self.path.read_bytes())
        with closing(sqlite3.connect(self.path)) as ledger:
            self.assertEqual(ledger.execute('SELECT COUNT(*) FROM rows').fetchone()[0], 4)

    def test_missing_table_and_original_column_fail_even_if_new_rows_exist_elsewhere(self):
        self.baseline([(digest('key'), digest('row'))], primary_key=['id'])
        with (
            patch('verify_existing_rows.start_readonly', return_value=self.database),
            patch('verify_existing_rows.catalogue', return_value={}),
        ):
            result = compare(object(), self.path, [self.database])
        self.assertFalse(result['ok'])
        self.assertEqual(result['details'][0]['schema_error'], 'table_removed')
        missing = self.comparison([], columns=[['id', 'integer']], primary_key=['id'])
        self.assertFalse(missing['ok'])
        self.assertEqual(missing['deleted'], 1)


if __name__ == '__main__':
    unittest.main()

import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path

from cryptography.exceptions import InvalidTag

spec = importlib.util.spec_from_file_location(
    'radar_backup', Path(__file__).with_name('backup_client.py')
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CipherTests(unittest.TestCase):
    def test_roundtrip_and_tamper_never_publish_unauthenticated_plaintext(self):
        key = os.urandom(32)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / 'backup.rcb'
            with archive.open('wb') as file:
                module.encrypt_stream(
                    io.BytesIO(b'private database archive' * 5000), file, key, {'version': 1}
                )
            output = root / 'restored.tar.gz'
            self.assertEqual(module.decrypt_file(archive, output, key), {'version': 1})
            self.assertEqual(output.read_bytes(), b'private database archive' * 5000)
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            data = bytearray(archive.read_bytes())
            data[-20] ^= 1
            archive.write_bytes(data)
            destination = root / 'tampered.tar.gz'
            with self.assertRaises(InvalidTag):
                module.decrypt_file(archive, destination, key)
            self.assertFalse(destination.exists())
            self.assertFalse(destination.with_name(destination.name + '.partial').exists())

    def test_wrong_key_and_overwrite_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, destination = root / 'backup.rcb', root / 'out'
            with archive.open('wb') as output:
                module.encrypt_stream(io.BytesIO(b'archive'), output, os.urandom(32), {})
            with self.assertRaises(InvalidTag):
                module.decrypt_file(archive, destination, os.urandom(32))
            self.assertFalse(destination.exists())
            destination.write_text('existing file')
            with self.assertRaises(ValueError):
                module.decrypt_file(archive, destination, os.urandom(32))
            self.assertEqual(destination.read_text(), 'existing file')

    def test_existing_partial_restore_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, destination = root / 'backup.rcb', root / 'out'
            key = os.urandom(32)
            with archive.open('wb') as output:
                module.encrypt_stream(io.BytesIO(b'archive'), output, key, {})
            partial = root / 'out.partial'
            partial.write_text('unrelated existing work')
            with self.assertRaises(FileExistsError):
                module.decrypt_file(archive, destination, key)
            self.assertEqual(partial.read_text(), 'unrelated existing work')


if __name__ == '__main__':
    unittest.main()

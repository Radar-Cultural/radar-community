"""Operator boundaries; no live database or network access."""

import copy
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent
spec = importlib.util.spec_from_file_location(
    "reviewed_import", ROOT / "import_reviewed.py"
)
operator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(operator)


class ReviewedImportTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "2026-11-29.reviewed.json").read_text())

    def read(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.json"
            path.write_text(json.dumps(data))
            return operator.read_batch(
                path, hashlib.sha256(path.read_bytes()).hexdigest()
            )

    def test_reviewed_batch_has_fifty_distinct_original_images(self):
        data = self.read(self.data)
        self.assertEqual(len(data["events"]), 50)
        self.assertEqual(
            {row["country"] for row in data["events"]}, {"FI", "TW", "FR", "MX"}
        )

    def test_tampering_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            operator.read_batch(ROOT / "2026-11-29.reviewed.json", "0" * 64)

    def test_duplicate_external_identity_is_rejected(self):
        self.data["events"][1]["node"]["@id"] = self.data["events"][0]["node"]["@id"]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.read(self.data)

    def test_unlicensed_image_is_rejected(self):
        for license_id in ("", "Copyright", "CC-BY-NC-4.0"):
            data = copy.deepcopy(self.data)
            data["events"][0]["image_license"] = license_id
            with self.assertRaisesRegex(ValueError, "rights"):
                self.read(data)

    def test_missing_attribution_is_rejected(self):
        self.data["events"][0]["image_credit"] = ""
        with self.assertRaisesRegex(ValueError, "attribution"):
            self.read(self.data)

    def test_wrong_database_host_engine_or_port_is_rejected(self):
        target = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": "radar_community_prod",
            "HOST": "127.0.0.1",
            "PORT": "55433",
        }
        operator.guard_target(target)
        for key, value in (
            ("NAME", "radar_community_test"),
            ("HOST", "remote.invalid"),
            ("PORT", "5432"),
            ("ENGINE", "django.db.backends.sqlite3"),
        ):
            with self.assertRaises(ValueError):
                operator.guard_target({**target, key: value})


if __name__ == "__main__":
    unittest.main()


class ExplicitTestTargetTests(unittest.TestCase):
    def test_test_requires_explicit_selection_and_exact_database(self):
        database = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": "radar_community_test",
            "HOST": "127.0.0.1",
            "PORT": "55433",
        }
        with self.assertRaises(ValueError):
            operator.guard_target(database)
        operator.guard_target(database, "test")
        with self.assertRaises(ValueError):
            operator.guard_target({**database, "NAME": "radar_community_prod"}, "test")
        with self.assertRaises(ValueError):
            operator.guard_target(database, "unknown")

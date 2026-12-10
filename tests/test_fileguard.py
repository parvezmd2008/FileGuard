import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from fileguard import create_manifest, sha256_file, verify_manifest, verify_sha256, watch_manifest


class FileGuardTests(unittest.TestCase):
    def test_hash_matches_known_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.bin"
            path.write_bytes(b"FileGuard test data\n")
            expected = hashlib.sha256(b"FileGuard test data\n").hexdigest()
            self.assertEqual(sha256_file(path, chunk_size=3), expected)

    def test_verify_accepts_matching_digest_case_insensitively(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.txt"
            path.write_text("integrity", encoding="utf-8")
            digest = sha256_file(path)
            self.assertTrue(verify_sha256(path, digest.upper()))

    def test_verify_rejects_changed_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.txt"
            path.write_text("before", encoding="utf-8")
            digest = sha256_file(path)
            path.write_text("after", encoding="utf-8")
            self.assertFalse(verify_sha256(path, digest))

    def test_invalid_digest_is_rejected(self):
        with self.assertRaises(ValueError):
            verify_sha256("missing-file", "not-a-digest")

    def test_create_manifest_records_files_recursively(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            (root / "nested").mkdir(parents=True)
            (root / "one.txt").write_text("one", encoding="utf-8")
            (root / "nested" / "two.txt").write_text("two", encoding="utf-8")
            manifest_path = Path(directory) / "manifest.json"

            create_manifest(root, manifest_path)

            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(sorted(data["files"]), ["nested/two.txt", "one.txt"])
            self.assertEqual(data["files"]["one.txt"], sha256_file(root / "one.txt"))

    def test_verify_manifest_reports_changed_missing_and_new_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            tracked = root / "tracked.txt"
            missing = root / "missing.txt"
            tracked.write_text("original", encoding="utf-8")
            missing.write_text("remove me", encoding="utf-8")
            manifest_path = Path(directory) / "manifest.json"
            create_manifest(root, manifest_path)

            tracked.write_text("modified", encoding="utf-8")
            missing.unlink()
            (root / "new.txt").write_text("new", encoding="utf-8")

            result = verify_manifest(manifest_path)

            self.assertEqual(result["changed"], ["tracked.txt"])
            self.assertEqual(result["missing"], ["missing.txt"])
            self.assertEqual(result["new"], ["new.txt"])

    def test_watch_manifest_checks_repeatedly_and_reports_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            tracked = root / "tracked.txt"
            tracked.write_text("original", encoding="utf-8")
            manifest_path = Path(directory) / "manifest.json"
            create_manifest(root, manifest_path)
            output = []
            sleeps = []

            def fake_sleep(seconds):
                sleeps.append(seconds)
                if len(sleeps) == 1:
                    tracked.write_text("changed", encoding="utf-8")

            watch_manifest(manifest_path, interval=2, max_checks=2, sleep=fake_sleep, report=output.append)

            self.assertEqual(sleeps, [2])
            self.assertIn("No changes detected.", output)
            self.assertIn("CHANGED: 1", output)


if __name__ == "__main__":
    unittest.main()

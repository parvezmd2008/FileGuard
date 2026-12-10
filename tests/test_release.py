import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fileguard import create_manifest, verify_manifest, watch_manifest

SCRIPT = Path(__file__).resolve().parents[1] / 'fileguard.py'


class ReleaseTests(unittest.TestCase):
    def test_baseline_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / 'baseline.json'
            create_manifest(root, target)
            before = target.read_bytes()
            with self.assertRaises(FileExistsError):
                create_manifest(root, target)
            self.assertEqual(target.read_bytes(), before)
            self.assertFalse(any(verify_manifest(target).values()))

    def test_invalid_manifests_have_controlled_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'bad.json'
            cases = [[], {}, {'version': 1}, {'version': 1, 'root': tmp, 'files': []},
                     {'version': 1, 'root': tmp, 'files': {'../escape': '0' * 64}},
                     {'version': 1, 'root': tmp, 'files': {'a': 'bad'}}]
            for case in cases:
                with self.subTest(case=case):
                    target.write_text(json.dumps(case), encoding='utf-8')
                    with self.assertRaises(ValueError):
                        verify_manifest(target)

    def test_missing_root_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'folder'
            root.mkdir()
            target = Path(tmp) / 'baseline.json'
            create_manifest(root, target)
            root.rmdir()
            with self.assertRaises(NotADirectoryError):
                verify_manifest(target)

    def test_invalid_monitor_intervals(self):
        for interval in (0, -1, float('nan'), float('inf')):
            with self.subTest(interval=interval), self.assertRaises(ValueError):
                watch_manifest('unused', interval=interval)

    def test_cli_workflow_and_exit_codes(self):
        def run(*args):
            return subprocess.run([sys.executable, '-B', str(SCRIPT), *map(str, args)], capture_output=True, text=True)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'files'
            root.mkdir()
            sample = root / 'sample.txt'
            sample.write_text('original')
            baseline = Path(tmp) / 'baseline.json'
            self.assertEqual(run('manifest', root, baseline).returncode, 0)
            self.assertEqual(run('check-manifest', baseline).returncode, 0)
            sample.write_text('changed')
            result = run('check-manifest', baseline, '--json')
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout)['changed'], ['sample.txt'])
            result = run('watch', baseline, '--checks', '2', '--interval', '0.01')
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.count('CHANGED: 1'), 2)
            result = run('hash', root / 'missing')
            self.assertEqual(result.returncode, 2)
            self.assertIn('error:', result.stderr)


if __name__ == '__main__':
    unittest.main()

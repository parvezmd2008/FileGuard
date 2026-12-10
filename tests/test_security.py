import re
import tempfile
import unittest
import types
from pathlib import Path
from unittest.mock import patch
from desktop_app import Api, page_html
from desktop_store import Store


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.folder = self.base / 'Documents'
        self.folder.mkdir()
        (self.folder / 'sample.txt').write_text('hello')
        self.store = Store(self.base / 'settings')
        self.key = self.store.add(self.folder)
        self.api = Api(self.store)

    def test_bridge_rejects_invalid_and_unknown_ids(self):
        for key in (None, [], {}, "' OR 1=1 --", '../folder', '0' * 32):
            for method in (self.api.details, self.api.check, self.api.accept, self.api.forget, self.api.open_folder, self.api.export):
                with self.subTest(key=key, method=method.__name__):
                    self.assertFalse(method(key)['ok'])
        self.assertEqual(len(self.store.folders()), 1)

    def test_bridge_rate_limit_expires(self):
        with patch('desktop_app.time.monotonic', return_value=100):
            for _ in range(60):
                self.assertTrue(self.api.snapshot()['ok'])
            self.assertFalse(self.api.snapshot()['ok'])
        with patch('desktop_app.time.monotonic', return_value=111):
            self.assertTrue(self.api.snapshot()['ok'])

    def test_nonce_changes_and_matches_script(self):
        first, second = page_html(), page_html()
        one = re.search(r'<script nonce="([^"]+)"', first).group(1)
        two = re.search(r'<script nonce="([^"]+)"', second).group(1)
        self.assertNotEqual(one, two)
        self.assertIn("script-src 'nonce-" + one + "'", first)
        self.assertNotIn("script-src 'unsafe-inline'", first)
        for directive in ("connect-src 'none'", "form-action 'none'", "base-uri 'none'", "object-src 'none'"):
            self.assertIn(directive, first)

    def test_settings_subfolder_cannot_be_monitored(self):
        child = self.store.directory / 'nested'
        child.mkdir()
        with self.assertRaises(ValueError):
            self.store.add(child)

    def test_sql_metacharacters_do_not_change_other_folders(self):
        self.store.forget("' OR 1=1 --")
        self.assertEqual(len(self.store.folders()), 1)

    def test_ui_history_is_bounded(self):
        with self.store.connect() as db:
            for _ in range(205):
                self.store.record(db, self.key, 'Unchanged', {})
        self.assertEqual(len(self.api.details(self.key)['data']), 200)
        self.assertEqual(len(self.store.history(self.key)), 206)

    def test_report_cannot_overwrite_non_text_file(self):
        target = self.base / 'example.sqlite3'
        target.write_bytes(b'preserve me')
        window = types.SimpleNamespace(create_file_dialog=lambda *a, **k: [str(target)])
        self.api._window = window
        fake_webview = types.SimpleNamespace(FileDialog=types.SimpleNamespace(SAVE=1))
        with patch.dict('sys.modules', {'webview': fake_webview}):
            self.assertFalse(self.api.export(self.key)['ok'])
        self.assertEqual(target.read_bytes(), b'preserve me')

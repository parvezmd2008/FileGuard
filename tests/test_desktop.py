import tempfile
import unittest
from pathlib import Path
from desktop_store import Store


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.folder = self.root / 'Documents'
        self.folder.mkdir()
        self.file = self.folder / 'invoice.txt'
        self.file.write_text('original')
        self.store = Store(self.root / 'settings')
        self.key = self.store.add(self.folder)

    def test_persistence_and_clean_check(self):
        reopened = Store(self.root / 'settings')
        self.assertEqual(reopened.folders(), [(self.key, str(self.folder.resolve()))])
        self.assertFalse(any(reopened.check(self.key)[1].values()))

    def test_review_accept_and_history_export(self):
        self.file.write_text('updated')
        actual, result = self.store.check(self.key)
        self.assertEqual(result['Changed'], ['invoice.txt'])
        self.assertIn('Needs review', self.store.report(self.key))
        self.store.accept(self.key, actual)
        self.assertFalse(any(self.store.check(self.key)[1].values()))
        self.assertIn('Changes accepted', self.store.report(self.key))

    def test_stale_review_is_rejected(self):
        actual, _ = self.store.check(self.key)
        self.file.write_text('new change')
        with self.assertRaisesRegex(ValueError, 'changed again'):
            self.store.accept(self.key, actual)
        self.assertEqual(self.store.check(self.key)[1]['Changed'], ['invoice.txt'])

    def test_added_missing_and_forget_preserves_files(self):
        self.file.unlink()
        (self.folder / 'added.txt').write_text('hello')
        result = self.store.check(self.key)[1]
        self.assertEqual(result['Missing'], ['invoice.txt'])
        self.assertEqual(result['Added'], ['added.txt'])
        self.store.forget(self.key)
        self.assertEqual(self.store.folders(), [])
        self.assertTrue((self.folder / 'added.txt').exists())

    def test_unavailable_folder_records_error(self):
        self.file.unlink()
        self.folder.rmdir()
        with self.assertRaises(OSError):
            self.store.check(self.key)
        self.assertEqual(self.store.history(self.key)[0][1], 'Couldn’t check')

    def test_settings_cannot_be_monitored(self):
        with self.assertRaises(ValueError):
            self.store.add(self.root)

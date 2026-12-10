import tempfile
import unittest
from pathlib import Path
from desktop_app import Api
from desktop_store import Store


class Window:
    confirm = True
    def create_confirmation_dialog(self, *args):
        return self.confirm


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.folder = self.root / 'invoices'
        self.folder.mkdir()
        self.file = self.folder / 'invoice.txt'
        self.file.write_text('original')
        self.store = Store(self.root / 'settings')
        self.key = self.store.add(self.folder)
        self.api = Api(self.store)
        self.api._window = Window()

    def test_snapshot_and_history(self):
        self.assertEqual(self.api.snapshot()['data'][0]['name'], 'invoices')
        self.assertEqual(self.api.details(self.key)['data'][0]['status'], 'Starting point saved')

    def test_review_and_accept(self):
        self.assertFalse(self.api.accept(self.key)['ok'])
        self.file.write_text('modified')
        self.assertEqual(self.api.check(self.key)['data']['result']['Changed'], ['invoice.txt'])
        self.api._window.confirm = False
        self.assertFalse(self.api.accept(self.key)['data'])
        self.api._window.confirm = True
        self.assertTrue(self.api.accept(self.key)['data'])
        self.assertFalse(any(self.api.check(self.key)['data']['result'].values()))

    def test_stale_accept_and_error(self):
        self.api.check(self.key)
        self.file.write_text('modified')
        self.assertFalse(self.api.accept(self.key)['ok'])
        self.assertFalse(self.api.check('unknown')['ok'])
        self.assertFalse(self.api.details('unknown')['ok'])

    def test_busy_guard(self):
        self.api._lock.acquire()
        try:
            self.assertFalse(self.api.check(self.key)['ok'])
        finally:
            self.api._lock.release()

    def test_forget_requires_confirmation(self):
        self.api._window.confirm = False
        self.assertFalse(self.api.forget(self.key)['data'])
        self.api._window.confirm = True
        self.assertTrue(self.api.forget(self.key)['data'])
        self.assertTrue(self.file.exists())

"""Offline HTML/CSS desktop shell with a restricted Python bridge."""
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import secrets
import re
from collections import deque
from importlib.resources import files
from pathlib import Path
from desktop_store import Store


class Api:
    def __init__(self, store=None):
        self._store = store or Store()
        self._window = None
        self._reviewed = {}
        self._lock = threading.Lock()
        self._calls = deque()
        self._rate_lock = threading.Lock()

    def _validate_key(self, key):
        if not isinstance(key, str) or re.fullmatch(r'[0-9a-f]{32}', key) is None:
            raise ValueError('Choose a valid saved folder.')
        if key not in dict(self._store.folders()):
            raise ValueError('Folder is no longer saved.')

    def _run(self, action):
        with self._rate_lock:
            now = time.monotonic()
            while self._calls and self._calls[0] <= now - 10:
                self._calls.popleft()
            if len(self._calls) >= 60:
                return {'ok': False, 'error': 'Too many requests. Wait a few seconds and try again.'}
            self._calls.append(now)
        if not self._lock.acquire(blocking=False):
            return {'ok': False, 'error': 'Another action is running. Please wait.'}
        try:
            return {'ok': True, 'data': action()}
        except sqlite3.IntegrityError:
            return {'ok': False, 'error': 'This folder is already saved. Select it in your workspace.'}
        except Exception as error:
            return {'ok': False, 'error': str(error)}
        finally:
            self._lock.release()

    def snapshot(self):
        def action():
            result = []
            for key, path in self._store.folders():
                history = self._store.history(key)
                result.append({'id': key, 'path': path, 'name': Path(path).name or path,
                    'status': history[0][1] if history else 'Starting point saved',
                    'last': history[0][0] if history else None})
            return result
        return self._run(action)

    def details(self, key):
        def action():
            self._validate_key(key)
            if key not in dict(self._store.folders()):
                raise ValueError('Choose a saved folder.')
            return [{'time': t, 'status': s, 'details': json.loads(d)} for t,s,d in self._store.history(key, limit=200)]
        return self._run(action)

    def add_folder(self):
        def action():
            import webview
            paths = self._window.create_file_dialog(webview.FileDialog.FOLDER)
            if not paths:
                return None
            if not self._window.create_confirmation_dialog('Save a starting point?',
                'Remember the current contents of this folder? Choose files you currently trust. Your files will not be changed.'):
                return None
            return self._store.add(paths[0])
        return self._run(action)

    def check(self, key):
        def action():
            self._validate_key(key)
            self._reviewed.pop(key, None)
            actual, result = self._store.check(key)
            self._reviewed[key] = actual
            return {'result': result, 'files': len(actual)}
        return self._run(action)

    def accept(self, key):
        def action():
            self._validate_key(key)
            if key not in self._reviewed:
                raise ValueError('Run a check and review its results first.')
            if not self._window.create_confirmation_dialog('Accept reviewed changes?',
                'Continue only if you recognize these changes. They become your new starting point and will no longer be flagged.'):
                return False
            self._store.accept(key, self._reviewed[key])
            self._reviewed.pop(key, None)
            return True
        return self._run(action)

    def forget(self, key):
        def action():
            self._validate_key(key)
            if key not in dict(self._store.folders()):
                raise ValueError('Folder is no longer saved.')
            if not self._window.create_confirmation_dialog('Remove saved folder?',
                'Remove its starting point and history from FileGuard? Your actual files stay untouched.'):
                return False
            self._store.forget(key)
            self._reviewed.pop(key, None)
            return True
        return self._run(action)

    def open_folder(self, key):
        def action():
            self._validate_key(key)
            path = dict(self._store.folders()).get(key)
            if not path or not Path(path).is_dir():
                raise ValueError('Folder unavailable. Reconnect its drive or check its location.')
            if sys.platform == 'win32':
                os.startfile(path)
            else:
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', path])
            return True
        return self._run(action)

    def export(self, key):
        def action():
            self._validate_key(key)
            import webview
            report = self._store.report(key)
            paths = self._window.create_file_dialog(webview.FileDialog.SAVE,
                save_filename='FileGuard-report.txt', file_types=('Text report (*.txt)',))
            if not paths:
                return None
            path = Path(paths if isinstance(paths, str) else paths[0]).resolve()
            if path.suffix.lower() != '.txt':
                raise ValueError('Reports must be saved as a .txt file.')
            if path == self._store.directory or self._store.directory in path.parents:
                raise ValueError('Save reports outside FileGuard settings.')
            if path.exists() and not self._window.create_confirmation_dialog('Replace report?', f'Replace {path.name}?'):
                return None
            path.write_text(report, encoding='utf-8')
            return str(path)
        return self._run(action)


def page_html():
    assets = files('fileguard_ui')
    nonce = secrets.token_urlsafe(24)
    return (assets.joinpath('index.html').read_text(encoding='utf-8')
        .replace('FILEGUARD_NONCE', nonce)
        .replace('/* FILEGUARD_CSS */', assets.joinpath('style.css').read_text(encoding='utf-8') + '\n' + assets.joinpath('identity.css').read_text(encoding='utf-8'))
        .replace('/* FILEGUARD_JS */', assets.joinpath('app.js').read_text(encoding='utf-8')))


def main():
    import webview
    webview.settings['ALLOW_DOWNLOADS'] = False
    webview.settings['ALLOW_FILE_URLS'] = False
    webview.settings['OPEN_DEVTOOLS_IN_DEBUG'] = False
    webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER'] = False
    api = Api()
    window = webview.create_window('FileGuard', html=page_html(), js_api=api,
        width=1220, height=850, min_size=(850,620), background_color='#100e13', text_select=True)
    api._window = window
    def closing():
        if api._lock.locked():
            window.create_confirmation_dialog('Please wait', 'An action is still running. Try closing again when it finishes.')
            return False
    window.events.closing += closing
    webview.start(gui='edgechromium' if sys.platform == 'win32' else None, debug=False, http_server=False)


if __name__ == '__main__':
    main()

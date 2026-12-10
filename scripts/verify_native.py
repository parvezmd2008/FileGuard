"""Smoke-test the real WebView2 bridge with disposable data."""
import sys
import tempfile
import time
import threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop_app import Api, page_html
from desktop_store import Store
import webview


def main():
    with tempfile.TemporaryDirectory(prefix='fileguard-native-') as tmp:
        base = Path(tmp)
        folder = base / 'Documents'
        folder.mkdir()
        sample = folder / 'invoice.txt'
        sample.write_text('1500')
        store = Store(base / 'settings')
        store.add(folder)
        api = Api(store)
        # Exercise the same visible-window startup path as the shipped app.
        window = webview.create_window('FileGuard verification', html=page_html(), js_api=api,
            width=1000, height=760, background_color='#100e13')
        api._window = window
        failure = []
        loaded = threading.Event()
        print('Starting native WebView2 window...', flush=True)
        def page_loaded():
            print('Native page loaded.', flush=True)
            loaded.set()
        window.events.loaded += page_loaded
        def wait(expression):
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                if window.evaluate_js(expression):
                    return
                time.sleep(.1)
            raise AssertionError(expression)
        def verify():
            try:
                print('Waiting for desktop bridge...', flush=True)
                if not loaded.wait(120):
                    raise AssertionError('Native page did not load within 120 seconds')
                wait("document.querySelectorAll('.folder-row').length === 1 && document.getElementById('busy').hidden")
                window.evaluate_js("document.querySelector('.folder-row').click()")
                wait("!document.getElementById('detail').hidden && document.getElementById('busy').hidden")
                window.evaluate_js("document.getElementById('check').click()")
                wait("document.getElementById('result-title').textContent.includes('Everything matches')")
                wait("document.getElementById('busy').hidden")
                sample.write_text('1800')
                window.evaluate_js("document.getElementById('check').click()")
                wait("document.getElementById('result-title').textContent === '1 file to review.'")
                wait("document.getElementById('busy').hidden")
                print('PASS: native WebView2 rendering, JS/Python bridge, folder selection and clean/changed scans', flush=True)
            except Exception as error:
                failure.append(error)
            finally:
                window.destroy()
        webview.start(verify, gui='edgechromium' if sys.platform == 'win32' else None)
        print('Native event loop stopped.', flush=True)
        if failure:
            raise failure[0]


if __name__ == '__main__':
    main()

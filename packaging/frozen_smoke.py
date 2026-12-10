"""Exercise a bundled executable without using the source checkout or Python."""
import json
import tempfile
import threading
import time
from pathlib import Path


def run(report):
    import webview
    from desktop_app import Api, page_html
    from desktop_store import Store
    outcome = {'ok': False, 'checks': []}
    try:
        with tempfile.TemporaryDirectory(prefix='fileguard-exe-check-') as temp:
            base = Path(temp)
            folder = base / 'Invoices'
            folder.mkdir()
            invoice = folder / 'invoice.txt'
            invoice.write_text('1500', encoding='utf-8')
            store = Store(base / 'settings')
            key = store.add(folder)
            api = Api(store)
            window = webview.create_window('FileGuard executable verification', html=page_html(),
                js_api=api, width=1050, height=800, background_color='#100e13')
            api._window = window
            loaded = threading.Event()
            window.events.loaded += loaded.set
            failure = []
            def wait(expression):
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if window.evaluate_js(expression):
                        return
                    time.sleep(.1)
                raise AssertionError(expression)
            def checks():
                try:
                    if not loaded.wait(120):
                        raise AssertionError('Desktop page failed to load')
                    wait("document.querySelectorAll('.folder-row').length===1 && document.getElementById('busy').hidden")
                    outcome['checks'].append('bundled UI and native bridge')
                    window.evaluate_js("document.querySelector('.folder-row').click()")
                    wait("!document.getElementById('detail').hidden && document.getElementById('busy').hidden")
                    window.evaluate_js("document.getElementById('check').click()")
                    wait("document.getElementById('result-title').textContent.includes('Everything matches') && document.getElementById('busy').hidden")
                    outcome['checks'].append('unchanged scan')
                    invoice.write_text('1800', encoding='utf-8')
                    window.evaluate_js("document.getElementById('check').click()")
                    wait("document.getElementById('result-title').textContent==='1 file to review.' && document.getElementById('busy').hidden")
                    outcome['checks'].append('modified scan')
                    reviewed = store.check(key)[0]
                    store.accept(key, reviewed)
                    assert not any(store.check(key)[1].values())
                    assert 'Changes accepted' in store.report(key)
                    outcome['checks'].append('acceptance and history report')
                    assert window.evaluate_js("getComputedStyle(document.querySelector('h1')).fontFamily.includes('Georgia')")
                    assert window.evaluate_js("getComputedStyle(document.querySelector('.seal')).animationName==='seal-roll' || document.body.classList.contains('motion-paused')")
                    outcome['checks'].append('bundled typography and motion')
                    store.forget(key)
                    assert invoice.exists()
                    outcome['checks'].append('remove preserves documents')
                except Exception as error:
                    failure.append(str(error))
                finally:
                    window.destroy()
            webview.start(checks, gui='edgechromium')
            if failure:
                raise AssertionError(failure)
            outcome['ok'] = True
    except Exception as error:
        outcome['error'] = str(error)
    report.write_text(json.dumps(outcome, indent=2), encoding='utf-8')
    if not outcome['ok']:
        raise SystemExit(1)

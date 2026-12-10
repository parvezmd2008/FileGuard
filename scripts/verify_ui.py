"""End-to-end browser rendering against the real Python bridge and temporary files.
Native picker/confirmation answers are supplied by the test. No user data is touched.
"""
import argparse
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop_app import Api, page_html
from desktop_store import Store
from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--screenshots', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='fileguard-ui-') as tmp:
        base = Path(tmp)
        folder = base / 'Invoices'
        folder.mkdir()
        invoice = folder / 'Invoice-001.txt'
        invoice.write_text('Amount: 1500')
        api = Api(Store(base / 'settings'))
        class Dialogs:
            path = folder
            confirm = True
            def create_file_dialog(self, *args, **kwargs):
                return [str(self.path)]
            def create_confirmation_dialog(self, *args):
                return self.confirm
        dialogs = Dialogs()
        api._window = dialogs
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page(viewport={'width':1220,'height':850}, device_scale_factor=1)
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.expose_function('bridge', lambda method, args: getattr(api, method)(*args))
            page.add_init_script("""
                window.pywebview={api:new Proxy({}, {get:(_,method)=>(...args)=>window.bridge(method,args)})};
            """)
            page.goto('about:blank')
            page.set_content(page_html())
            expect(page.locator('#empty')).to_be_visible()
            expect(page.locator('#busy')).to_be_hidden()
            page.evaluate("""() => {
                window.__injectedScriptRan = false;
                const script = document.createElement('script');
                script.textContent = 'window.__injectedScriptRan = true';
                document.body.append(script);
            }""")
            assert page.evaluate('window.__injectedScriptRan') is False, 'Nonce CSP failed to block injected inline code'
            if args.screenshots:
                args.screenshots.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(args.screenshots / 'fileguard-home.png'), full_page=True)
            page.locator('#add').click()
            expect(page.locator('.folder-row')).to_have_count(1)
            page.locator('.folder-row').click()
            page.locator('#check').click()
            expect(page.locator('#result-title')).to_contain_text('Everything matches')
            expect(page.locator('#accept')).to_be_disabled()
            invoice.write_text('Amount: 1800')
            (folder / 'Receipt.txt').write_text('New receipt')
            page.locator('#check').click()
            expect(page.locator('#result-title')).to_have_text('2 files to review.')
            expect(page.locator('.change-row')).to_have_count(2)
            page.locator('[data-filter="Changed"]').click()
            expect(page.locator('.change-row')).to_have_count(1)
            if args.screenshots:
                page.screenshot(path=str(args.screenshots / 'fileguard-review.png'), full_page=True)
            dialogs.confirm = False
            page.locator('#accept').click()
            expect(page.locator('#busy')).to_be_hidden()
            expect(page.locator('#result-title')).to_have_text('2 files to review.')
            dialogs.confirm = True
            page.locator('#accept').click()
            expect(page.locator('#result-title')).to_contain_text('new starting point')
            page.locator('#history-tab').click()
            expect(page.locator('#history-panel')).to_contain_text('Changes accepted')
            key = api._store.folders()[0][0]
            payload = '<img src=x onerror="window.__filenameXss=true">'
            with api._store.connect() as db:
                api._store.record(db, key, 'Security test', {'Changed': [payload]})
            page.locator('#check').click()
            expect(page.locator('#busy')).to_be_hidden()
            page.locator('#history-tab').click()
            expect(page.locator('#history-panel')).to_contain_text(payload)
            assert page.locator('#history-panel img').count() == 0
            assert page.evaluate('window.__filenameXss === undefined')
            dialogs.path = base / 'report.txt'
            page.locator('#export').click()
            expect(page.locator('#notice')).to_contain_text('Report saved')
            assert 'Changes accepted' in dialogs.path.read_text(encoding='utf-8')
            page.locator('#guide-nav').click()
            expect(page.locator('#guide')).to_be_visible()
            page.keyboard.press('Escape')
            expect(page.locator('#guide')).to_be_hidden()
            page.locator('#search').fill('not-found')
            expect(page.locator('#folder-list')).to_contain_text('No folders match')
            page.locator('#search').fill('')
            invoice.unlink()
            (folder / 'Receipt.txt').unlink()
            folder.rmdir()
            page.locator('#check').click()
            expect(page.locator('#notice')).to_contain_text('root directory does not exist')
            expect(page.locator('#result-title')).to_have_text('Couldn’t check this folder.')
            expect(page.locator('.badge.error')).to_be_visible()
            expect(page.locator('#accept')).to_be_disabled()
            page.locator('#forget').click()
            expect(page.locator('#empty')).to_be_visible()
            page.set_viewport_size({'width':850,'height':620})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.emulate_media(reduced_motion='reduce')
            expect(page.locator('body')).to_have_class('motion-paused')
            assert not errors, errors
            browser.close()
        print('PASS: real-store UI add/check/filter/accept/cancel/history/export/help/search/error/remove; 850px layout; reduced motion; no JS errors')


if __name__ == '__main__':
    main()

"""Verify visible motion, hover response and reduced-motion behavior; record a preview."""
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
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--record', action='store_true', help='Also record a WebM; requires Playwright ffmpeg')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fileguard-identity-') as tmp, sync_playwright() as p:
        api = Api(Store(Path(tmp) / 'settings'))
        browser = p.chromium.launch(channel='msedge', headless=True)
        options = {'viewport': {'width':1220,'height':900}, 'reduced_motion': 'no-preference'}
        if args.record:
            options.update(record_video_dir=str(args.output), record_video_size={'width':1220,'height':900})
        context = browser.new_context(**options)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.expose_function('bridge', lambda method, values: getattr(api, method)(*values))
        page.add_init_script("window.pywebview={api:new Proxy({}, {get:(_,method)=>(...args)=>window.bridge(method,args)})};")
        page.goto('about:blank')
        page.set_content(page_html())
        expect(page.locator('#busy')).to_be_hidden()
        expect(page.locator('.seal')).to_be_visible()
        page.wait_for_timeout(1200)
        before = page.locator('.seal').evaluate('(e)=>getComputedStyle(e).transform')
        page.wait_for_timeout(750)
        after = page.locator('.seal').evaluate('(e)=>getComputedStyle(e).transform')
        page.screenshot(path=str(args.output / 'fileguard-editorial-diagnostic.png'),full_page=True)
        print('Motion sample:', before, after, page.locator('.seal').evaluate('(e)=>JSON.stringify({duration:getComputedStyle(e).animationDuration,play:getComputedStyle(e).animationPlayState,frames:e.getAnimations().map(a=>({time:a.currentTime,state:a.playState})),visible:document.visibilityState})'), flush=True)
        assert before != after, 'Seal is not moving: ' + page.locator('.seal').evaluate('(e)=>JSON.stringify({animation:getComputedStyle(e).animationName,body:document.body.className,reduce:matchMedia("(prefers-reduced-motion: reduce)").matches})')
        assert 'Georgia' in page.locator('h1').evaluate('(e)=>getComputedStyle(e).fontFamily')
        assert 'Segoe Script' in page.locator('.handwritten').evaluate('(e)=>getComputedStyle(e).fontFamily')
        normal = page.locator('#add').evaluate('(e)=>getComputedStyle(e).boxShadow')
        page.locator('#add').hover()
        page.wait_for_timeout(400)
        hover = page.locator('#add').evaluate('(e)=>getComputedStyle(e).boxShadow')
        assert normal != hover, 'Button hover is not visibly highlighted'
        assert page.locator('#add').evaluate("(e)=>e.style.getPropertyValue('--mx')"), 'Pointer glow missing'
        page.screenshot(path=str(args.output / 'fileguard-editorial-hover.png'), full_page=True)
        page.mouse.move(1100,250)
        page.wait_for_timeout(2200)
        page.screenshot(path=str(args.output / 'fileguard-editorial-home.png'), full_page=True)
        page.locator('#motion-toggle').click()
        expect(page.locator('body')).to_have_class('motion-paused')
        assert page.locator('.seal').evaluate('(e)=>getComputedStyle(e).animationName') == 'none'
        page.locator('#motion-toggle').click()
        expect(page.locator('body')).not_to_have_class('motion-paused')
        for width in (850, 1000, 1440):
            page.set_viewport_size({'width':width,'height':850})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
            headline=page.locator('h1').bounding_box()
            button=page.locator('#add').bounding_box()
            assert headline['y']+headline['height'] < button['y'], width
            if width == 850:
                page.screenshot(path=str(args.output / 'fileguard-editorial-850.png'),full_page=True)
        page.emulate_media(reduced_motion='reduce')
        expect(page.locator('body')).to_have_class('motion-paused')
        assert page.locator('.sticker-outline').evaluate('(e)=>getComputedStyle(e).animationName') == 'none'
        page.locator('#motion-toggle').click()
        expect(page.locator('body')).to_have_class('motion-enabled')
        assert page.locator('.seal').evaluate('(e)=>getComputedStyle(e).animationName') == 'seal-roll'
        assert not errors, errors
        video = page.video
        context.close()
        if video:
            video.save_as(str(args.output / 'fileguard-motion-preview.webm'))
            video.delete()
        browser.close()
    print('PASS: animated seal, pointer glow, hover highlight, editorial fonts, pause/resume, responsive widths and reduced motion')


if __name__ == '__main__':
    main()

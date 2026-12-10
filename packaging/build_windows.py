"""Create reproducible Windows application payload with required runtime assets."""
import importlib.metadata as metadata
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'packaging' / 'assets'


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    image = Image.new('RGBA', (256,256), (0,0,0,0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8,8,248,248), radius=58, fill='#6d2037')
    draw.rounded_rectangle((16,16,240,240), radius=52, outline='#f7bdcb', width=4)
    draw.polygon([(128,43),(62,69),(66,141),(90,176),(128,204),(166,176),(190,141),(194,69)], fill='#f3b7c9')
    draw.line([(96,153),(96,92),(153,92)], fill='#6d2037', width=12)
    draw.line([(96,121),(135,121)], fill='#6d2037', width=10)
    draw.line([(130,153),(146,168),(177,129)], fill='#6d2037', width=10)
    image.save(ASSETS / 'FileGuard.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    notices = ['FileGuard includes open-source runtime components. Their license texts follow.\n']
    for name in ('pywebview','pythonnet','clr_loader','cffi','pycparser','bottle','proxy_tools','typing_extensions','pyinstaller'):
        dist = metadata.distribution(name)
        notices.append('\n=== ' + name + ' ' + dist.version + ' ===\n')
        for entry in dist.files or []:
            if 'license' in entry.name.lower() or entry.name.upper() in ('COPYING','NOTICE'):
                path = dist.locate_file(entry)
                if path.is_file():
                    notices.append(path.read_text(encoding='utf-8', errors='replace'))
    python_license = Path(sys.base_prefix) / 'LICENSE.txt'
    if python_license.exists():
        notices.append('\n=== Python ===\n' + python_license.read_text(encoding='utf-8'))
    (ASSETS / 'THIRD-PARTY-NOTICES.txt').write_text('\n'.join(notices), encoding='utf-8')
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
        str(ROOT / 'packaging' / 'FileGuard.spec')], cwd=ROOT, check=True)


if __name__ == '__main__':
    main()

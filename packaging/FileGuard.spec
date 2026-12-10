# Windows x64, windowed application with Python and pywebview bundled.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs
root = Path(SPECPATH).parent
a = Analysis([str(root / 'packaging' / 'windows_entry.py')],
    pathex=[str(root), str(root / 'packaging')],
    binaries=collect_dynamic_libs('webview'),
    datas=collect_data_files('fileguard_ui') + [
        (str(root / 'packaging' / 'assets' / 'THIRD-PARTY-NOTICES.txt'), '.'),
        (str(root / 'packaging' / 'assets' / 'FileGuard.ico'), '.')],
    hiddenimports=['webview.platforms.winforms', 'webview.platforms.edgechromium', 'pythonnet', 'clr_loader'],
    hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=['tkinter','PyQt5','PyQt6','PySide2','PySide6','playwright','pytest','PIL','numpy'],
    noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='FileGuard',
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, icon=str(root / 'packaging' / 'assets' / 'FileGuard.ico'),
    version=str(root / 'packaging' / 'version.txt'))
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='FileGuard')

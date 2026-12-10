"""Verify the installer and packaged app without Python on the child's PATH."""
import json
import os
import subprocess
import tempfile
import uuid
import hashlib
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / 'build' / 'installer-verification' / 'FileGuard-Verification-Setup.exe'
RESULTS = ROOT / 'release' / 'verification-results.json'


def check_app(executable, base, name):
    report = base / (name + '.json')
    env = os.environ.copy()
    env['PATH'] = str(Path(os.environ['SystemRoot']) / 'System32')
    env.pop('PYTHONHOME', None)
    env.pop('PYTHONPATH', None)
    result = subprocess.run([str(executable), '--self-test', str(report)], cwd=base,
                            env=env, timeout=180)
    if result.returncode or not report.exists():
        raise AssertionError(f'{name} executable failed, exit {result.returncode}')
    data = json.loads(report.read_text(encoding='utf-8'))
    assert data['ok'], data
    print(name + ': PASS — ' + ', '.join(data['checks']), flush=True)
    return data


def main():
    # Never overwrite an existing installed FileGuard product during verification.
    uninstall_key = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\{28126166-9E4F-44A3-B297-951A2B39E87B}_is1'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, uninstall_key):
            raise RuntimeError('FileGuard is already installed; refusing to alter that installation.')
    except FileNotFoundError:
        pass
    results = []
    for number in (1, 2):
        print(f'Installer verification pass {number}', flush=True)
        with tempfile.TemporaryDirectory(prefix='fileguard-setup-check-') as tmp:
            base = Path(tmp)
            app = base / 'Installed FileGuard'
            group = 'FileGuard verification ' + uuid.uuid4().hex
            subprocess.run([str(INSTALLER), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART',
                '/SP-', '/DIR=' + str(app), '/GROUP=' + group,
                '/LOG=' + str(base / 'setup.log')], check=True, timeout=180)
            try:
                assert (app / 'FileGuard.exe').is_file()
                assert hashlib.sha256((app / 'FileGuard.exe').read_bytes()).digest() == hashlib.sha256((ROOT / 'dist' / 'FileGuard' / 'FileGuard.exe').read_bytes()).digest(), 'Installed payload differs from the release build'
                assert (app / '_internal' / 'python313.dll').is_file(), 'Bundled Python missing'
                start_menu = Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs' / group
                assert (start_menu / 'FileGuard.lnk').is_file(), 'Start Menu shortcut missing'
                data = check_app(app / 'FileGuard.exe', base, f'installed-pass-{number}')
                results.append({'pass': number, 'install': True, 'start_menu': True, 'app': data})
            finally:
                uninstaller = app / 'unins000.exe'
                if uninstaller.exists():
                    subprocess.run([str(uninstaller), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], check=True, timeout=120)
            assert not (app / 'FileGuard.exe').exists(), 'Uninstall left the app executable behind'
            assert not (start_menu / 'FileGuard.lnk').exists(), 'Uninstall left a shortcut behind'
            results[-1]['uninstall'] = True
    RESULTS.write_text(json.dumps(results, indent=2), encoding='utf-8')
    print('PASS: two install / shortcut / native executable / uninstall cycles. Child PATH contains no Python.', flush=True)


if __name__ == '__main__':
    main()

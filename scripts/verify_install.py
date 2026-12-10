"""Build and test an installed wheel outside the source tree, without changing it."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def bounded_run(args, cwd=None, timeout=240):
    """Stop the entire verifier-owned subprocess tree before temp cleanup."""
    process = subprocess.Popen(list(map(str, args)), cwd=cwd,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                           capture_output=True, timeout=30)
        else:
            process.kill()
        stdout, stderr = process.communicate(timeout=30)
        raise RuntimeError(f'Verification command timed out after {timeout}s: {args}\n{stdout}\n{stderr}')
    return subprocess.CompletedProcess(args, process.returncode, stdout, stderr)


def main():
    source = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix='fileguard-release-') as temp:
        work = Path(temp)
        package = work / 'source'
        package.mkdir()
        for name in ('fileguard.py', 'desktop_app.py', 'desktop_store.py', 'pyproject.toml', 'README.md'):
            shutil.copy2(source / name, package / name)
        shutil.copytree(source / 'fileguard_ui', package / 'fileguard_ui', ignore=shutil.ignore_patterns('__pycache__'))
        env = work / 'venv'
        print('Creating fresh installation environment...', flush=True)
        # Drive pip from the test runner into a clean target interpreter. This
        # avoids bootstrapping another pip with ensurepip on every release pass.
        environment = bounded_run([sys.executable, '-m', 'venv', '--without-pip', str(env)], timeout=120)
        environment.check_returncode()
        binaries = env / ('Scripts' if os.name == 'nt' else 'bin')
        python = binaries / ('python.exe' if os.name == 'nt' else 'python')
        cli = binaries / ('fileguard.exe' if os.name == 'nt' else 'fileguard')

        def run(args, code=0):
            print('Checking: ' + ' '.join(map(str, args[1:])), flush=True)
            result = bounded_run(args, cwd=work)
            if result.returncode != code:
                raise RuntimeError(f'{args}: expected {code}, got {result.returncode}\n{result.stdout}\n{result.stderr}')
            return result.stdout

        wheels = work / 'wheels'
        build_args = [sys.executable, '-m', 'pip', '--disable-pip-version-check', 'wheel', '--no-deps', '--wheel-dir', wheels, package]
        try:
            import setuptools
            build_args.insert(6, '--no-build-isolation')
        except ImportError:
            pass
        run(build_args)
        wheel = next(wheels.glob('*.whl'))
        pip = [sys.executable, '-m', 'pip', '--disable-pip-version-check', '--python', python]
        run([*pip, 'install', '--no-deps', wheel])
        if os.name == 'nt':
            run([*pip, 'install', str(wheel) + '[desktop]'])
        run([*pip, 'check'])
        run([python, '-c', 'import desktop_store; import desktop_app'])
        run([python, '-c', "from desktop_app import page_html; html=page_html(); assert 'No surprises.' in html; assert 'FILEGUARD_CSS' not in html"])
        run([python, '-c', "from desktop_app import page_html; html=page_html(); assert 'seal-roll' in html; assert 'pointerdown' in html; assert 'FILEGUARD_JS' not in html"])
        desktop_cli = binaries / ('fileguard-desktop.exe' if os.name == 'nt' else 'fileguard-desktop')
        assert desktop_cli.is_file(), 'Desktop launcher missing from installed package'
        if os.name == 'nt':
            checks = work / 'scripts'
            checks.mkdir()
            shutil.copy2(source / 'scripts' / 'verify_native.py', checks / 'verify_native.py')
            run([python, '-u', checks / 'verify_native.py'])
        version = run([python, '-c', "from importlib.metadata import version; print(version('fileguard-local'))"]).strip()
        assert version == '2.0.1', version
        run([cli, '--help'])
        folder = work / 'data'
        folder.mkdir()
        sample = folder / 'example.txt'
        sample.write_bytes(b'original')
        digest = hashlib.sha256(b'original').hexdigest()
        assert run([cli, 'hash', sample]).strip() == digest
        run([cli, 'verify', sample, digest])
        baseline = work / 'baseline.json'
        run([cli, 'manifest', folder, baseline])
        run([cli, 'manifest', folder, baseline], 2)
        clean = json.loads(run([cli, 'check-manifest', baseline, '--json']))
        assert clean == {'changed': [], 'missing': [], 'new': []}, clean
        sample.write_bytes(b'modified')
        run([cli, 'verify', sample, digest], 1)
        changed = json.loads(run([cli, 'check-manifest', baseline, '--json'], 1))
        assert changed['changed'] == ['example.txt'], changed
        sample.unlink()
        (folder / 'new.txt').write_bytes(b'new')
        differences = json.loads(run([cli, 'check-manifest', baseline, '--json'], 1))
        assert differences == {'changed': [], 'missing': ['example.txt'], 'new': ['new.txt']}, differences
        run([cli, 'watch', baseline, '--checks', '2', '--interval', '0.01'])
        run([cli, 'watch', baseline, '--interval', 'nan'], 2)
        run([cli, 'hash', folder / 'absent'], 2)
        baseline.write_text('{bad json', encoding='utf-8')
        run([cli, 'check-manifest', baseline], 2)
        print('PASS: wheel build, isolated installation, bundled motion assets, desktop launcher, dependencies and installed workflows', flush=True)


if __name__ == '__main__':
    main()

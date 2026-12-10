"""Write a checksum next to the distributable installer."""
import hashlib
from pathlib import Path

release = Path(__file__).resolve().parents[1] / 'release'
installer = release / 'FileGuard-Setup-2.0.1-x64.exe'
with installer.open('rb') as stream:
    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
(release / 'SHA256SUMS.txt').write_text(digest + '  ' + installer.name + '\n', encoding='ascii')
print(f'{installer.name}: {installer.stat().st_size:,} bytes\nSHA-256: {digest}')

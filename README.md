# FileGuard

**Your files. No surprises.** A private Windows desktop app that tells you what changed in the folders that matter to you.

[Download for Windows](https://github.com/parvezmd2008/FileGuard/releases/latest) · [Security](SECURITY.md) · [Report an issue](https://github.com/parvezmd2008/FileGuard/issues)

**On this page** · [Install](#install-and-start) · [Usage](#how-to-use-it) · [Security](#privacy-and-security) · [Development](#run-from-source) · [Project layout](#project-layout)

![FileGuard desktop interface](docs/images/fileguard.png)

## Install and start

1. Open the [latest release](https://github.com/parvezmd2008/FileGuard/releases/latest).
2. Download **FileGuard-Setup-2.0.1-x64.exe**. You do not need the Source code ZIP.
3. Run Setup, then open **FileGuard** from the Start Menu. A desktop shortcut is optional.

**No Python, terminal commands, account, or subscription required.**

The installer targets Windows 10/11 x64 and installs for your current user. If Microsoft WebView2 is missing, Setup offers to install Microsoft's signed runtime; this first-time prerequisite step needs internet. Once installed, FileGuard's normal checks are local.

The installer is **unsigned**, so Windows may display an unknown-publisher or reputation warning. This project does not disable or bypass Windows security checks. Signed public distribution requires a code-signing certificate.

For download integrity, compare the installer with `SHA256SUMS.txt` attached to the same release. A checksum detects a changed download; it is not a publisher signature.

## How to use it

1. **Add a folder you currently trust.** FileGuard records a starting point for its contents.
2. **Check now.** See a readable list of changed, missing, and added files.
3. **Review the differences.** Open the folder to investigate. Accept reviewed changes only if they were intentional.
4. **Keep a record.** The History tab records checks and accepted changes. Export report saves a readable text file.

| Result | Meaning |
|---|---|
| Unchanged | The checked contents match your saved starting point. |
| Changed | A saved file now has different contents. |
| Missing | A saved filename is no longer present. |
| Added | A file was not in your starting point. |
| Couldn't check | The folder is unavailable or a scan failed. The reference is preserved. |

Search saved folders, filter changes by type, or enable checks every minute for the selected folder while the app is open. Switching folders turns automatic checking off. Closing FileGuard stops monitoring.

**Example:** save a starting point for an invoice folder. Edit an invoice from 1500 to 1800. The next check reports that invoice as Changed. Review the invoice, then accept it if the update is correct. A rename appears as one missing path and one added path.

Save exported reports outside the folder being checked so they do not appear as new files. Removing a folder from FileGuard deletes only its saved reference and history, never the actual documents.

## Where it helps

- **At home:** track important documents, photos, or a backup folder over time.
- **For a small team:** compare approved policies, invoices, configuration folders, or exported reports against a reviewed starting point and share readable results.

FileGuard is a local integrity checker, not a centrally managed enterprise monitoring system, backup/recovery app, antivirus, or tamper-proof audit log.

## Features

- Streaming SHA-256 checks with recursive subfolder scanning.
- Saved folders and local check history in SQLite.
- Explicit review/acceptance, including a recheck before saving a new reference.
- Report export, search, filters, and optional one-minute polling.
- Bundled HTML/CSS/JavaScript interface with an animated emblem, editorial typography, hover effects, and reduced-motion controls.
- Python-free Windows installer with shortcuts and an uninstaller.
- Optional CLI for file hashes and JSON directory manifests.

## Privacy and security

The app has no cloud account, analytics, API keys, or remote file uploads. File contents are read to calculate fingerprints; they are not stored in its database. Paths, hashes, and history are stored at `%LOCALAPPDATA%\FileGuard\desktop.sqlite3`. Exported reports contain filenames/paths, so review them before sharing.

The desktop bridge validates saved-folder IDs, serializes work, and limits repeated requests. Reference changes, removals, and overwrites require native confirmation. SQL values use bound parameters. Reports are limited to `.txt`. The bundled page has a nonce-based script policy, no remote network access, and text-only rendering of filenames and history. Debug mode is explicitly disabled.

See [SECURITY.md](SECURITY.md) for the threat model, audit checklist, residual risks, and verification scope. No audit can guarantee that software has no vulnerabilities.

### Limits to understand

- Matching contents does not mean a file is safe, malware-free, or an authorized change.
- Checks cannot identify who made a change or restore missing files.
- Every scan hashes all regular files; large folders take longer. Links and junctions are skipped.
- Scans are not filesystem snapshots. Files can change during a scan, and brief changes between checks may be missed.
- References use absolute paths. If a folder moves, review it and add its new location.
- Someone with access to your Windows account or saved database can alter the reference/history. The database is not encrypted or independently signed.
- Uninstall preserves local references and history. Your actual documents are never uninstalled.

## Run from source

Requires Python 3.12+; desktop testing targets Windows with WebView2. Users who only want the app should download Setup instead.

```powershell
git clone https://github.com/parvezmd2008/FileGuard.git
cd FileGuard
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install ".[desktop,test]"
```

Then double-click `Start-FileGuard.bat`, or run `.\.venv\Scripts\python.exe desktop_app.py`.

### Optional CLI

```powershell
python fileguard.py hash README.md
python fileguard.py manifest C:\YourDocuments baseline.json
python fileguard.py check-manifest baseline.json --json
python fileguard.py watch baseline.json --interval 5 --checks 3
```

Replace `C:\YourDocuments` with a real folder. Existing manifests are never overwritten. CLI JSON manifests and desktop references are separate. Exit codes: 0 = success/clean check, 1 = differences, 2 = input/filesystem error. Watch returns 0 on normal completion.

## Development and verification

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B scripts/verify_ui.py
.\.venv\Scripts\python.exe -B scripts/verify_native.py
.\.venv\Scripts\python.exe -B scripts/verify_install.py
```

The UI test runs Microsoft Edge with a real Python bridge and disposable data; native picker/confirmation answers are supplied by the test. The native check uses actual WebView2. The package check installs a wheel into a fresh interpreter. Tests include malformed IDs, SQL metacharacters, request throttling, stale review rejection, nonce CSP, attempted HTML/script injection, safe export, and settings-folder protection.

For motion/layout screenshots: `python scripts/verify_identity.py --output <preview-folder>`. Optional recording requires `python -m playwright install ffmpeg` and the `--record` flag.

CI runs core tests on Windows, Linux, and macOS with Python 3.12/3.13, plus Windows desktop checks. Local installer testing uses Windows 11; Windows 10 and the missing-WebView2 installation branch have not been tested on a clean VM.

## Build a Windows installer

Install PyInstaller and Pillow into the build environment. Provide Inno Setup at `packaging/tools/InnoSetup/ISCC.exe` and Microsoft's signature-verified bootstrapper at `packaging/tools/MicrosoftEdgeWebview2Setup.exe`.

```powershell
.\.venv\Scripts\python.exe packaging/build_windows.py
.\packaging\tools\InnoSetup\ISCC.exe packaging/FileGuard.iss
.\packaging\tools\InnoSetup\ISCC.exe /DVerifyBuild packaging/FileGuard.iss
.\.venv\Scripts\python.exe packaging/verify_exe.py
.\.venv\Scripts\python.exe packaging/release_checksum.py
```

The verification build uses a separate installation identity to avoid altering a user's existing installation. It runs two temporary install/shortcut/EXE/uninstall cycles and verifies the installed executable matches the release payload. Child test processes have Python removed from PATH. Releases contain the single Setup EXE and checksum; build tools, virtual environments, databases, and samples stay out of Git.

## Project layout

```text
desktop_app.py       Desktop window and restricted bridge
desktop_store.py     SQLite references and history
fileguard.py         Hashing engine and CLI
fileguard_ui/        Bundled interface and motion
tests/               Regression/security tests
scripts/             UI, native and package checks
packaging/           Executable/installer build and verification
.github/workflows/   Automated checks
file_hasher.py       Original learning-project script, preserved from repository history
```

## Third-party components

Python, pywebview, pythonnet and related runtime license texts are bundled with the installed app in `_internal/THIRD-PARTY-NOTICES.txt`. Motion was implemented locally with CSS/Canvas; the wave was informed by the Figma Glowing wave resource. No Figma shader source, external fonts, or video assets are required at runtime.

The Inno Setup compiler used for this release identifies its license as non-commercial. Review or obtain its commercial license before using that compiler commercially. It is a developer tool and is not installed on recipients' computers.

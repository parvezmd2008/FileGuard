# Security

## Scope and reporting

FileGuard is a single-user local desktop app. Its trust boundary is between the bundled page and the native Python bridge, then between user-selected folders, local references, and exported text reports. It does not provide an internet-facing service or multi-user account system.

For a suspected vulnerability, use GitHub's private vulnerability reporting if enabled. Otherwise contact the repository owner privately before sharing exploit details. Do not put credentials, private files, or personal directory contents in a public issue.

## Security review — v2.0.1

This review covers the source, existing repository history, current desktop dependencies, bundled UI, and installer payload. It is not independent penetration testing or a guarantee of zero vulnerabilities.

| Requested check | FileGuard implementation or applicability |
|---|---|
| API keys and environment variables | No runtime API keys or secrets. `.env`, certificates, private keys and databases are ignored. Build/publishing credentials remain outside the repository and installer. |
| Authentication / admin routes | No web accounts, password login, or admin routes. Access is through the local Windows user session. The app grants no extra OS privileges. |
| Authorization | Bridge calls accept saved-folder IDs, validate type/format/existence, and cannot accept arbitrary folder paths from page JavaScript. New folders and export destinations come from native pickers. |
| Input validation / XSS | Filenames and history use text rendering. Tests inject HTML-like history and an unauthorized script and confirm they are not executed. |
| Rate limiting | At most 60 bridge calls per rolling 10 seconds, plus a non-blocking operation lock. This is local abuse/resource control, not internet DDoS protection. |
| API endpoints / CORS | No public HTTP API or local application HTTP server. CORS and HTTP CSRF middleware are not applicable to this architecture. The native bridge is not shared with external pages. |
| Security policy / headers | A per-window nonce controls scripts. CSP denies network connections, forms, frames, objects and base-URL changes. HTTP response headers are not emitted because no application HTTP server is used. |
| Debug settings | Debug mode, devtools-in-debug, downloads, and file URLs are explicitly disabled in the production entry path. |
| Dependencies | Installed dependencies checked with pip-audit. The old development pip was upgraded; the final audit reported no known vulnerabilities. This is a point-in-time advisory result. |
| Exposed files | Only an allowlisted source set and documentation enter Git. The installer bundles only its frozen runtime/assets and third-party notices, not local history, `.env`, recording, audit uploads or publishing helpers. |
| Database | Bound SQL parameters, transactional writes and closed connections. Stored under the per-user local-data directory; no network database listener. Settings directories cannot be monitored as document folders. |
| Password hashing | Not applicable: FileGuard stores no account passwords. SHA-256 is used for file integrity, never presented as a password-hashing scheme. |
| Reference changes | Native confirmation and a rescan before acceptance protect against accepting an already-stale review. Local attackers can still edit the database. |
| Export safety | Native save picker, `.txt` extension only, settings-directory denial, explicit overwrite confirmation. Exported filenames/paths can be sensitive; share deliberately. |
| Git history / secrets | Gitleaks scans existing history, staged source before publication, and the final committed history with redacted output. No history is rewritten to hide findings. |
| Static review | Bandit reports three low-severity process-launch findings in the folder-opening code. Commands are fixed platform launchers with absolute user-selected paths and no shell; reviewed as intentional. Medium/high findings must not be ignored. |

## Residual risks

- CSP retains `unsafe-eval` for pywebview's native JS-evaluation wrapper. Nonce enforcement blocks additional inline scripts, and no untrusted content is intentionally interpreted as HTML/JS. Inline style permission is needed for live pointer/motion CSS variables.
- The bundled page and bridge rely on the user's OS account and installed binary integrity. An attacker with the same account can modify the database, program files, or source. This is not a sandbox against a compromised local account.
- The database is not encrypted, signed, or tamper-proof. Native pickers and confirmations constrain normal use, not malware controlling the same desktop.
- Scans are not atomic snapshots. Symlink/junction replacement races or simultaneous file changes are not a complete hostile-filesystem boundary. Do not use this tool as an adversarial forensic verifier.
- Checking every minute does not detect every brief change. FileGuard does not restore files, inspect malware, or record who changed a file.
- The installer is unsigned. Publisher signing and a clean Windows VM test remain release-hardening work requiring separate infrastructure. The missing-WebView2 path is implemented but not verified on a machine without the runtime.

## Repeat the checks

```powershell
python -m pip install --upgrade pip
python -m pip install ".[desktop,test]" pip-audit bandit
python -m unittest discover -s tests -v
python scripts/verify_ui.py
python scripts/verify_native.py
python -m pip_audit --local --skip-editable
python -m bandit -ll desktop_app.py desktop_store.py fileguard.py
gitleaks git --redact --log-opts="--all" .
```

Review low-severity Bandit findings with a separate run without `-ll`. Neither an advisory scan nor a checksum replaces publisher signing, OS security, backups, or review of accepted file changes.

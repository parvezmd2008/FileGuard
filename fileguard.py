"""FileGuard: stream files through SHA-256 and verify their integrity."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import math
import os
import sys
import time
from pathlib import Path

DEFAULT_CHUNK_SIZE = 1024 * 1024
MANIFEST_VERSION = 1


def sha256_file(path: str | Path, *, chunk_size: int = DEFAULT_CHUNK_SIZE) -> str:
    """Return the lowercase SHA-256 hex digest for *path*.

    The file is read incrementally so large files do not need to fit in RAM.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sha256(path: str | Path, expected_digest: str) -> bool:
    """Return whether *path* matches the expected SHA-256 digest."""
    normalized = expected_digest.strip().lower()
    if len(normalized) != 64 or any(char not in "0123456789abcdef" for char in normalized):
        raise ValueError("expected_digest must be a 64-character hexadecimal SHA-256 digest")

    actual = sha256_file(path)
    return hmac.compare_digest(actual, normalized)


def _manifest_files(root: Path, excluded_path: Path | None = None) -> dict[str, str]:
    """Return SHA-256 digests for every regular file below root."""
    files = {}
    excluded_resolved = excluded_path.resolve() if excluded_path else None
    if not root.is_dir():
        raise NotADirectoryError(f"root directory does not exist: {root}")
    candidates = []
    def scan_error(error):
        raise error
    for directory, dirs, names in os.walk(root, onerror=scan_error, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not (Path(directory) / d).is_symlink() and not (Path(directory) / d).is_junction())
        candidates.extend(Path(directory) / name for name in names)
    for path in sorted(candidates):
        if path.is_symlink():
            continue
        if not path.is_file() or (excluded_resolved and path.resolve() == excluded_resolved):
            continue
        relative = path.relative_to(root).as_posix()
        files[relative] = sha256_file(path)
    return files


def create_manifest(root: str | Path, manifest_path: str | Path) -> None:
    """Write a JSON integrity manifest for all files below *root*."""
    root_path = Path(root).resolve()
    output_path = Path(manifest_path).resolve()
    if not root_path.is_dir():
        raise NotADirectoryError(f"root directory does not exist: {root_path}")

    data = {
        "version": MANIFEST_VERSION,
        "root": str(root_path),
        "files": _manifest_files(root_path, output_path),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(data, indent=2) + "\n")


def verify_manifest(manifest_path: str | Path) -> dict[str, list[str]]:
    """Compare the current directory against a manifest and report differences."""
    manifest_file = Path(manifest_path).resolve()
    data = json.loads(manifest_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != MANIFEST_VERSION:
        raise ValueError("unsupported manifest version")

    if not isinstance(data.get("root"), str) or not Path(data["root"]).is_absolute():
        raise ValueError("manifest root must be an absolute directory path")
    if not isinstance(data.get("files"), dict):
        raise ValueError("manifest files must be a path-to-digest object")
    for name, digest in data["files"].items():
        if not name or "\\" in name or ":" in name or name.startswith("/") or any(part in ("", ".", "..") for part in name.split("/")):
            raise ValueError("manifest contains an invalid relative path")
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("manifest contains an invalid SHA-256 digest")

    root = Path(data["root"])
    expected = data["files"]
    actual = _manifest_files(root, manifest_file)
    changed = sorted(path for path in expected.keys() & actual.keys() if expected[path] != actual[path])
    missing = sorted(expected.keys() - actual.keys())
    new = sorted(actual.keys() - expected.keys())
    return {"changed": changed, "missing": missing, "new": new}


def watch_manifest(
    manifest_path: str | Path,
    *,
    interval: float = 5,
    max_checks: int | None = None,
    sleep=time.sleep,
    report=print,
) -> None:
    """Continuously check a manifest until interrupted or max_checks is reached."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("interval must be greater than zero")
    if max_checks is not None and max_checks <= 0:
        raise ValueError("max_checks must be greater than zero")

    checks = 0
    while max_checks is None or checks < max_checks:
        result = verify_manifest(manifest_path)
        if any(result.values()):
            for category in ("changed", "missing", "new"):
                report(f"{category.upper()}: {len(result[category])}")
                for path in result[category]:
                    report(f"  {path}")
        else:
            report("No changes detected.")
        checks += 1
        if max_checks is None or checks < max_checks:
            sleep(interval)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Hash files and verify their SHA-256 integrity.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    hash_parser = subparsers.add_parser("hash", help="print a file's SHA-256 digest")
    hash_parser.add_argument("path", type=Path)

    verify_parser = subparsers.add_parser("verify", help="verify a file against a SHA-256 digest")
    verify_parser.add_argument("path", type=Path)
    verify_parser.add_argument("expected_digest")

    manifest_parser = subparsers.add_parser("manifest", help="create a directory integrity manifest")
    manifest_parser.add_argument("root", type=Path)
    manifest_parser.add_argument("output", type=Path)

    check_parser = subparsers.add_parser("check-manifest", help="verify a directory against a manifest")
    check_parser.add_argument("manifest", type=Path)

    watch_parser = subparsers.add_parser("watch", help="continuously monitor a manifest")
    watch_parser.add_argument("manifest", type=Path)
    watch_parser.add_argument("--interval", type=float, default=5, help="seconds between checks")
    watch_parser.add_argument("--checks", type=int, help="stop after this many checks")
    check_parser.add_argument("--json", action="store_true", help="output machine-readable JSON")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "hash":
            print(sha256_file(args.path))
            return 0

        if args.command == "manifest":
            create_manifest(args.root, args.output)
            print(f"Manifest written to {args.output}")
            return 0

        if args.command == "check-manifest":
            result = verify_manifest(args.manifest)
            if args.json:
                print(json.dumps(result))
                return 0 if not any(result.values()) else 1
            for category in ("changed", "missing", "new"):
                print(f"{category.upper()}: {len(result[category])}")
                for path in result[category]:
                    print(f"  {path}")
            return 0 if not any(result.values()) else 1

        if args.command == "watch":
            print("Watching for changes. Press Ctrl+C to stop.")
            try:
                watch_manifest(args.manifest, interval=args.interval, max_checks=args.checks)
            except KeyboardInterrupt:
                print("Monitoring stopped.")
            return 0

        matches = verify_sha256(args.path, args.expected_digest)
        print("MATCH" if matches else "MISMATCH")
        return 0 if matches else 1
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

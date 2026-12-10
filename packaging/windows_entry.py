"""Windowed executable entry point with startup diagnostics."""
import ctypes
import json
import os
import sys
import traceback
from pathlib import Path


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--self-test':
        from frozen_smoke import run
        run(Path(sys.argv[2]))
        return
    try:
        from desktop_app import main as launch
        launch()
    except Exception:
        folder = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'FileGuard'
        folder.mkdir(parents=True, exist_ok=True)
        log = folder / 'startup-error.log'
        log.write_text(traceback.format_exc(), encoding='utf-8')
        ctypes.windll.user32.MessageBoxW(0,
            'FileGuard could not start. Please reinstall FileGuard using Setup.\n\n'
            'Details were saved to:\n' + str(log), 'FileGuard — startup problem', 0x10)
        sys.exit(1)


if __name__ == '__main__':
    main()

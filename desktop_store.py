"""Persistent desktop workspace. Baselines stay outside monitored folders."""
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from fileguard import _manifest_files


class Store:
    def __init__(self, directory=None):
        self.directory = Path(directory or Path(os.environ.get('LOCALAPPDATA', Path.home() / '.local/share')) / 'FileGuard').resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS folders (id TEXT PRIMARY KEY, path TEXT UNIQUE, baseline TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, folder TEXT, time TEXT, status TEXT, details TEXT)')

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.directory / 'desktop.sqlite3', timeout=30)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def folders(self):
        with self.connect() as db:
            return db.execute('SELECT id,path FROM folders ORDER BY path').fetchall()

    def add(self, path):
        root = Path(path).resolve()
        if root == self.directory or root in self.directory.parents or self.directory in root.parents:
            raise ValueError('Choose a more specific folder that does not contain FileGuard’s saved settings.')
        baseline = _manifest_files(root)
        key = uuid.uuid4().hex
        with self.connect() as db:
            db.execute('INSERT INTO folders VALUES (?,?,?)', (key, str(root), json.dumps(baseline)))
            self.record(db, key, 'Starting point saved', {})
        return key

    def record(self, db, key, status, details):
        db.execute('INSERT INTO history(folder,time,status,details) VALUES (?,?,?,?)',
                   (key, datetime.now().astimezone().isoformat(timespec='seconds'), status, json.dumps(details)))

    def check(self, key):
        with self.connect() as db:
            row = db.execute('SELECT path,baseline FROM folders WHERE id=?', (key,)).fetchone()
            if not row:
                raise ValueError('Select a saved folder first.')
            try:
                actual = _manifest_files(Path(row[0]))
                expected = json.loads(row[1])
                result = {'Changed': sorted(p for p in actual.keys() & expected.keys() if actual[p] != expected[p]),
                          'Missing': sorted(expected.keys() - actual.keys()), 'Added': sorted(actual.keys() - expected.keys())}
                self.record(db, key, 'Needs review' if any(result.values()) else 'Unchanged', result)
            except (OSError, ValueError) as error:
                self.record(db, key, 'Couldn’t check', {'Error': str(error)})
                db.commit()
                raise
        return actual, result

    def accept(self, key, reviewed):
        with self.connect() as db:
            row = db.execute('SELECT path FROM folders WHERE id=?', (key,)).fetchone()
            if not row:
                raise ValueError('Folder no longer exists in FileGuard.')
            if _manifest_files(Path(row[0])) != reviewed:
                raise ValueError('Files changed again since your check. Check again before accepting.')
            db.execute('UPDATE folders SET baseline=? WHERE id=?', (json.dumps(reviewed), key))
            self.record(db, key, 'Changes accepted', {})

    def history(self, key, limit=None):
        with self.connect() as db:
            if limit is not None:
                return db.execute('SELECT time,status,details FROM history WHERE folder=? ORDER BY id DESC LIMIT ?', (key, limit)).fetchall()
            return db.execute('SELECT time,status,details FROM history WHERE folder=? ORDER BY id DESC', (key,)).fetchall()

    def forget(self, key):
        with self.connect() as db:
            db.execute('DELETE FROM history WHERE folder=?', (key,))
            db.execute('DELETE FROM folders WHERE id=?', (key,))

    def report(self, key):
        folder = dict(self.folders())[key]
        rows = ['FileGuard — folder change history', folder, '', 'Unchanged means matching saved contents, not a security assessment.', '']
        for time, status, details in self.history(key):
            rows.extend([f'{time} | {status}', json.dumps(json.loads(details), indent=2, ensure_ascii=False), ''])
        return '\n'.join(rows)

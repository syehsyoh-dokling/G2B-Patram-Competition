"""SQLite storage: bills, settings and the log of what people confirmed or corrected."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS bills (
  id INTEGER PRIMARY KEY, created TEXT, name TEXT, file TEXT, digest TEXT,
  state TEXT,            -- queued, reading, review, done, failed, removed
  error TEXT, reading TEXT, fields TEXT, items TEXT, title TEXT, keep_duplicate INTEGER DEFAULT 0, sec REAL, calls INTEGER);
CREATE TABLE IF NOT EXISTS corrections (
  id INTEGER PRIMARY KEY, at TEXT, bill INTEGER, field TEXT, action TEXT, old TEXT, new TEXT, status_before TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""
JSON_COLUMNS = ("reading", "fields", "items")


class Store:
    def __init__(self, folder: Path):
        self.folder = folder
        (folder / "images").mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(folder / "bills.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.execute("UPDATE bills SET state='queued' WHERE state='reading'")  # the program was closed while reading
        self.db.commit()

    @contextmanager
    def write(self):
        """One change at a time; undone as a whole if something fails."""
        with self.lock:
            try:
                yield self.db
                self.db.commit()
            except BaseException:
                self.db.rollback()
                raise

    def _bill(self, row) -> dict:
        b = dict(row)
        for k in JSON_COLUMNS:
            b[k] = json.loads(b[k]) if b[k] else None
        return b

    def bills(self) -> list[dict]:
        with self.lock:
            return [self._bill(r) for r in self.db.execute("SELECT * FROM bills WHERE state!='removed' ORDER BY id")]

    def bill(self, i: int) -> dict | None:
        with self.lock:
            r = self.db.execute("SELECT * FROM bills WHERE id=? AND state!='removed'", (i,)).fetchone()
        return self._bill(r) if r else None

    def add(self, name: str, file: str, digest: str) -> int:
        with self.write() as db:
            return db.execute("INSERT INTO bills (created, name, file, digest, state) VALUES (?,?,?,?,'queued')",
                              (now(), name, file, digest)).lastrowid

    def update(self, i: int, **values) -> None:
        values = {k: json.dumps(v, ensure_ascii=False) if k in JSON_COLUMNS else v for k, v in values.items()}
        with self.write() as db:
            db.execute(f"UPDATE bills SET {', '.join(f'{k}=?' for k in values)} WHERE id=?", (*values.values(), i))

    def take(self) -> dict | None:
        """The next bill to read; marks it, so two workers never take the same one."""
        with self.write() as db:
            r = db.execute("SELECT * FROM bills WHERE state='queued' ORDER BY id LIMIT 1").fetchone()
            if r:
                db.execute("UPDATE bills SET state='reading' WHERE id=?", (r["id"],))
        return self._bill(r) if r else None

    def log(self, bill: int, field: str, action: str, old, new, status_before: str, reason) -> None:
        with self.write() as db:
            db.execute("INSERT INTO corrections (at, bill, field, action, old, new, status_before, reason) VALUES (?,?,?,?,?,?,?,?)",
                       (now(), bill, field, action, *(None if x is None else str(x) for x in (old, new)), status_before, reason))

    def corrections(self) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT * FROM corrections ORDER BY id")]

    def setting(self, key: str, value: str | None = None) -> str:
        if value is not None:
            with self.write() as db:
                db.execute("INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        with self.lock:
            r = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else ""

    def close(self) -> None:
        with self.lock:
            self.db.close()


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")

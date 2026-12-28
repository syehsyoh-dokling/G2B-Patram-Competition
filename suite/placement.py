"""Where Patram 1.5 runs: saved answers, the hosted API of BharatGen, or a server of your own. Chosen under Settings, kept in the data folder.

run.py reads the choice and starts the modules with it; when it changes, run.py starts them again. Keys are written, never shown. A key belongs
to one address and goes to no other.
"""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator

HOSTED = "https://api-fnvaqy8u.bharatgen.com/v1"
DEMO_DAY = "2026-12-18"  # the sample papers are from December 2026


class Placement(BaseModel):
    mode: Literal["demo", "hosted", "own"] = "demo"
    server: str = Field("http://localhost:8000/v1", max_length=300)
    per_minute: int = Field(60, ge=1, le=600)

    @field_validator("server")
    @classmethod
    def _server(cls, v: str) -> str:
        u = urlparse(v.strip())
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.query or u.fragment:
            raise ValueError("the address must look like http://localhost:8000/v1")
        return v.strip().rstrip("/")

    def base(self) -> str:
        return HOSTED if self.mode == "hosted" else self.server


def folder() -> Path:
    return Path(os.environ["SUITE_DATA"])


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _write(path: Path, what: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_text(json.dumps(what), encoding="utf-8", newline="\n")
    part.replace(path)


def load(data: Path) -> Placement | None:
    got = _read(data / "placement.json")
    return Placement(**got) if got else None


def save(data: Path, p: Placement) -> None:
    _write(data / "placement.json", p.model_dump())


INSIDE = (("camera/camera.db", "folders", "path"), ("inbox/disk.db", "documents", "path"), ("inbox/inbox.db", "sources", "config"))  # where a full path is kept


def moved(data: Path) -> int:
    """The data folder was copied to another place or computer: folders inside it are looked for where it stands now. -> how many paths were changed"""
    note, n = data / "where.txt", 0
    old, new = note.read_text(encoding="utf-8").strip() if note.exists() else "", str(data)
    if old == new:
        return 0

    def there(p: str) -> str:
        rest = p[len(old):]
        return str(data.joinpath(*rest.replace("\\", "/").strip("/").split("/"))) if p.lower().startswith(old.lower()) and rest[:1] in ("/", "\\") else p

    for file, table, column in INSIDE if old else ():
        if not (data / file).exists():
            continue
        with closing(sqlite3.connect(data / file)) as db, db:
            for i, v in db.execute(f"SELECT rowid, {column} FROM {table}").fetchall():
                c = json.loads(v) if column == "config" else v
                w = json.dumps({**c, "address": there(c["address"])}) if column == "config" and "address" in c else v if column == "config" else there(v or "")
                if w != v and v:
                    n += db.execute(f"UPDATE {table} SET {column}=? WHERE rowid=?", (w, i)).rowcount
    data.mkdir(parents=True, exist_ok=True)
    note.write_text(new + "\n", encoding="utf-8", newline="\n")
    return n


def environment(p: Placement, day: str | None) -> dict[str, str]:
    """What every module is told. day: a date fixed at the start, or none."""
    return {"SUITE_MODE": p.mode, "PATRAM_UPSTREAM": p.server, "PATRAM_PER_MINUTE": str(p.per_minute), "SUITE_TODAY": day or (DEMO_DAY if p.mode == "demo" else "")}


def key(base: str) -> str:
    """The key saved for this address; for the hosted API else the one of this installation (patram_orch/keys.py)."""
    k = _read(folder() / "patram" / "keys.json").get(base, "")
    if not k and base == HOSTED:
        from patram_orch.reader import api_key

        k = api_key()
    return k or (os.environ.get("PATRAM_OWN_KEY", "") if base != HOSTED else "")


def save_key(base: str, value: str) -> None:
    path = folder() / "patram" / "keys.json"
    _write(path, {**_read(path), base: value})


def may_carry_key(base: str) -> bool:
    """A key never travels over plain http to another computer."""
    u = urlparse(base)
    return u.scheme == "https" or u.hostname in ("localhost", "127.0.0.1")

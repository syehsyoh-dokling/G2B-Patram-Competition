"""The one table that ties the modules together.

One row = one record of one module. Rows with the same txn_id belong to the same business transaction, for
example a truck, its invoice and its entry in the books. The table knows only IDs and a short status; the
papers and results stay in the modules. It calls no module: the page writes the links.

One trip of a truck is one transaction. Its ID is made when its papers are taken up and stays with it: go-ahead, arrival, invoice, books, payment.
The table "events" is its diary: one line for everything that happened, in this order, never changed afterwards.
"""
from __future__ import annotations

import sqlite3
import threading
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from suite.common import data_folder, guard, now

Module = Literal["trucks", "invoices", "books", "payments", "transport", "library"]  # payments: the goods; transport: the second payment, for the truck that brought them
Status = Literal["running", "ok", "person", "stop", "failed"]


class Link(BaseModel):
    module: Module
    record_id: int = Field(ge=1)
    title: str = Field("", max_length=200)


class Update(BaseModel):
    module: Module
    record_id: int
    status: Status
    summary: str = Field("", max_length=300)


class Event(BaseModel):
    kind: str = Field(max_length=20, pattern=r"^[a-z]+$")
    text: str = Field(max_length=300)
    at: str = Field("", max_length=19, pattern=r"^(\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?)?$", description="when it happened, if that is not now, for example the time of the camera")
    key: str = Field("", max_length=80, description="the same key is written once")


lock = threading.RLock()
db = sqlite3.connect(data_folder("transactions") / "transactions.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.execute("""CREATE TABLE IF NOT EXISTS transactions (
  txn_id TEXT NOT NULL, module TEXT NOT NULL, record_id INTEGER NOT NULL, title TEXT, status TEXT NOT NULL, summary TEXT,
  created TEXT NOT NULL, updated TEXT NOT NULL, UNIQUE (module, record_id))""")
db.execute("CREATE INDEX IF NOT EXISTS by_txn ON transactions (txn_id)")
db.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, txn_id TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL, at TEXT NOT NULL, noted TEXT NOT NULL, key TEXT, UNIQUE (txn_id, key))")
NAME = {"trucks": "Truck papers", "invoices": "Invoice check", "books": "Purchase books", "payments": "Payment", "transport": "Payment of the transport", "library": "Question to the library"}
WORD = {"ok": "passed", "person": "needs a person", "stop": "on hold", "failed": "failed"}
db.commit()
app = guard(FastAPI(title="Transactions", docs_url=None, redoc_url=None))


def rows(where: str = "", args=()) -> list[dict]:
    with lock:
        return [dict(r) for r in db.execute(f"SELECT * FROM transactions {where} ORDER BY rowid", args)]


def event(txn_id: str, kind: str, text: str, at: str = "", key: str | None = None) -> None:
    db.execute("INSERT OR IGNORE INTO events (txn_id, kind, text, at, noted, key) VALUES (?,?,?,?,?,?)", (txn_id, kind, text, at or now(), now(), key or None))


def insert(txn_id: str, x: Link) -> list[dict]:
    try:
        with lock, db:
            db.execute("INSERT INTO transactions VALUES (?,?,?,?,'running','',?,?)", (txn_id, x.module, x.record_id, x.title, now(), now()))
            event(txn_id, x.module, f"{NAME[x.module]}: started")
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "this record already belongs to a transaction") from exc
    return one(txn_id)


@app.get("/health")
def health():
    return {"module": "transactions", "ok": True}


@app.get("/v1/transactions")
def index():
    out: dict[str, dict] = {}
    for r in rows():
        out.setdefault(r["txn_id"], {"txn_id": r["txn_id"], "created": r["created"], "title": r["title"], "links": []})["links"].append(r)
    return list(reversed(out.values()))


@app.get("/v1/transactions/{txn_id}")
def one(txn_id: str):
    got = rows("WHERE txn_id=?", (txn_id,))
    if not got:
        raise HTTPException(404, "no such transaction")
    return got


@app.post("/v1/transactions", status_code=201)
def create(x: Link):
    """Start a transaction with its first record; the ID is made here."""
    with lock:
        last = db.execute("SELECT MAX(CAST(SUBSTR(txn_id, 4) AS INTEGER)) FROM transactions").fetchone()[0] or 0
        return insert(f"TX-{last + 1:06d}", x)


@app.post("/v1/transactions/{txn_id}/links", status_code=201)
def link(txn_id: str, x: Link):
    """Add a record of another module to a transaction."""
    one(txn_id)
    return insert(txn_id, x)


@app.post("/v1/status")
def status(x: Update):
    with lock, db:
        for r in db.execute("SELECT * FROM transactions WHERE module=? AND record_id=? AND (status<>? OR summary<>?)", (x.module, x.record_id, x.status, x.summary)).fetchall():
            if x.status != "running" or x.summary:
                event(r["txn_id"], x.module, f"{NAME[x.module]}: {x.summary or WORD.get(x.status, x.status)}")
        n = db.execute("UPDATE transactions SET status=?, summary=?, updated=? WHERE module=? AND record_id=?",
                       (x.status, x.summary, now(), x.module, x.record_id)).rowcount
    if not n:
        raise HTTPException(404, "no such record")
    return {"ok": True}


@app.get("/v1/transactions/{txn_id}/events")
def events(txn_id: str):
    one(txn_id)
    with lock:
        return [dict(r) for r in db.execute("SELECT id, kind, text, at, noted FROM events WHERE txn_id=? ORDER BY id", (txn_id,))]


@app.post("/v1/transactions/{txn_id}/events", status_code=201)
def add_event(txn_id: str, x: Event):
    """What happened outside the four steps: the papers came in, a go-ahead was mailed, the truck arrived."""
    one(txn_id)
    with lock, db:
        event(txn_id, x.kind, x.text, x.at, x.key)
    return {"ok": True}

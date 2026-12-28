"""Module "freight": the transport of the goods, trip by trip: who drove, what was agreed, what is due. The goods themselves are paid to the supplier in the module "payments".

The UI server hands over the lorry receipt of every truck that arrived. Patram reads it, the rules in suite/haulage.py find the agreed price and work out the amount.
Agreed prices are typed by a person, or read by Patram from a price paper and saved by a person. A price is never changed: it is ended, and a new one is added.
The payment is made in the module "payments", as a second record of the same trip; this module only remembers its number and how it ended.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError, model_validator

from suite import haulage
from suite.common import MAX_BYTES, NotInDemo, data_folder, guard, most, now, patram, patram_text, to_pages

FOLDER = data_folder("freight")
OPEN = ("ready", "approved", "paying", "paid", "returned", "queued", "running", "new", "failed")  # a payment in one of these states still counts
lock = threading.RLock()
db = sqlite3.connect(FOLDER / "freight.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, created TEXT, txn TEXT UNIQUE, truck_record INTEGER, vehicle TEXT, invoice TEXT, packages TEXT, truck TEXT, arrived TEXT, state TEXT, read TEXT, edits TEXT,
  billed TEXT, chosen INTEGER, result TEXT, error TEXT, payment INTEGER, pay_state TEXT, paid TEXT, reference TEXT, paid_amount TEXT);
CREATE TABLE IF NOT EXISTS rates (id INTEGER PRIMARY KEY, created TEXT, transporter TEXT, from_place TEXT, to_place TEXT, per TEXT, price TEXT, valid_from TEXT, valid_until TEXT, source TEXT, document INTEGER, ended TEXT, why TEXT);
CREATE TABLE IF NOT EXISTS readings (id INTEGER PRIMARY KEY, created TEXT, name TEXT, document INTEGER, pages INTEGER, state TEXT, result TEXT);
UPDATE jobs SET state='queued' WHERE state='running';
UPDATE readings SET state='queued' WHERE state='running';
""")
db.commit()
wake, stop = threading.Event(), threading.Event()


class Trip(BaseModel):
    txn: str = Field(pattern=r"^TX-\d+$")
    record: int
    vehicle: str | None = Field(None, max_length=20)
    invoice: str | None = Field(None, max_length=60)
    packages: str | float | None = None
    truck: Literal["GO", "HOLD", "PERSON"]
    arrived: str = Field(pattern=r"^\d{4}-\d\d-\d\d")


class Rate(BaseModel):
    transporter: str = Field(min_length=2, max_length=120)
    from_place: str = Field("", max_length=80)
    to_place: str = Field("", max_length=80)
    per: Literal["trip", "tonne"]
    price: Decimal = Field(gt=0, lt=10_000_000, max_digits=12, decimal_places=2)
    valid_from: date
    valid_until: date | None = None
    source: str = Field("Typed by a person", max_length=200)
    document: int | None = None

    @model_validator(mode="after")
    def right_way_round(self):
        if self.valid_until and self.valid_until < self.valid_from:
            raise ValueError("the last day is before the first day")
        return self


class Why(BaseModel):
    why: str = Field(min_length=3, max_length=200)


class Values(BaseModel):
    transporter: str = Field(min_length=2, max_length=120)
    receipt_number: str = Field(min_length=1, max_length=40)
    from_place: str = Field("", max_length=80)
    to_place: str = Field("", max_length=80)
    weight_kg: Decimal | None = Field(None, gt=0, lt=200_000)
    note: str = Field("", max_length=300)


class Billed(BaseModel):
    number: str = Field("", max_length=40)
    amount: Decimal | None = Field(None, gt=0, lt=10_000_000, max_digits=12, decimal_places=2, description="empty: take the bill away again")


class Choice(BaseModel):
    rate: int
    why: str = Field(min_length=3, max_length=200)


class Paid(BaseModel):
    payment: int
    state: str = Field(max_length=20)
    paid: str | None = None
    reference: str | None = None
    amount: str | None = None


def run(sql: str, args=()) -> sqlite3.Cursor:
    with lock, db:
        return db.execute(sql, args)


def rows(sql: str, args=()) -> list[dict]:
    with lock:
        out = [dict(r) for r in db.execute(sql, args)]
    for r in out:
        for k in ("read", "edits", "billed", "result"):
            if k in r:
                r[k] = json.loads(r[k]) if r[k] else None
    return out


def one(i: int) -> dict:
    r = rows("SELECT * FROM jobs WHERE id=?", (i,))
    if not r:
        raise HTTPException(404, "no such trip")
    return r[0]


def rates() -> list[dict]:
    return rows("SELECT * FROM rates WHERE ended IS NULL ORDER BY id")


def paying(j: dict) -> bool:
    return bool(j["payment"]) and j["pay_state"] in OPEN


def judge(j: dict) -> dict:
    others = [{"txn": x["txn"], "receipt_number": x["read"]["receipt_number"], "transporter": x["read"]["transporter"]} for x in rows("SELECT * FROM jobs WHERE id<>? AND payment IS NOT NULL AND read IS NOT NULL", (j["id"],)) if paying(x)]
    return haulage.decide(j, rates(), others)


def same(a: dict | None, b: dict) -> bool:
    return bool(a) and all(a.get(k) == b[k] for k in ("outcome", "why", "amount", "how"))


def work(j: dict) -> None:
    if not j["read"]:
        try:
            ask = patram()
            j["read"] = haulage.receipt([ask(FOLDER / f"{j['id']:06d}.jpg", p, 300) for p in haulage.RECEIPT])
        except NotInDemo:  # a person can still type the values
            j["read"] = haulage.receipt(["", ""])
        run("UPDATE jobs SET read=? WHERE id=?", (json.dumps(j["read"], ensure_ascii=False), j["id"]))
    d = judge(j)
    try:
        said, facts = haulage.note(patram_text(), j, d)
        d["note"] = {"text": said.text, "by": said.by, "facts": facts}
    except NotInDemo:
        facts, _ = haulage.facts(j, d)
        d["note"] = {"text": " ".join(facts), "by": "engine", "facts": facts}
    run("UPDATE jobs SET state='ready', result=? WHERE id=? AND state='running'", (json.dumps(d, ensure_ascii=False), j["id"]))


def read_paper(r: dict) -> None:
    try:
        ask = patram()
        got = haulage.prices([[ask(FOLDER / f"paper_{r['id']:06d}_{k}.jpg", p, 900) for p in haulage.PRICES] for k in range(1, r["pages"] + 1)])
        run("UPDATE readings SET state='ready', result=? WHERE id=?", (json.dumps(got, ensure_ascii=False), r["id"]))
    except NotInDemo:
        run("UPDATE readings SET state='not in the demo' WHERE id=?", (r["id"],))


def again() -> None:
    """Prices, payments or papers changed: every trip that is not paid is judged again; only a changed result costs a new note."""
    for j in rows("SELECT * FROM jobs WHERE state='ready'"):
        if not paying(j) and not same(j["result"], judge(j)):
            run("UPDATE jobs SET state='queued' WHERE id=? AND state='ready'", (j["id"],))
    wake.set()


def loop() -> None:
    while not stop.is_set():
        with lock:
            j, table = next(iter(rows("SELECT * FROM jobs WHERE state='queued' ORDER BY id LIMIT 1")), None), "jobs"
            if not j:
                j, table = next(iter(rows("SELECT * FROM readings WHERE state='queued' ORDER BY id LIMIT 1")), None), "readings"
            if j:
                run(f"UPDATE {table} SET state='running' WHERE id=?", (j["id"],))
        if not j:
            wake.wait(1)
            wake.clear()
            continue
        try:
            (work if table == "jobs" else read_paper)(j)
        except Exception as exc:  # the text of an error may hold an address, so only its type is kept
            print("freight failed:", type(exc).__name__, flush=True)
            run(f"UPDATE {table} SET state='failed' WHERE id=?", (j["id"],))


@asynccontextmanager
async def life(_):
    threading.Thread(target=loop, daemon=True).start()
    yield
    stop.set()
    wake.set()


app = guard(FastAPI(title="Transport: agreed prices and what is due for each trip", lifespan=life, docs_url=None, redoc_url=None))


@app.get("/health")
def health():
    return {"module": "freight", "ok": True}


# ---------------------------------------------------------------- the trips
@app.post("/v1/trips", status_code=201)
def trip(file: UploadFile, trip: Annotated[str, Form()]):
    """A truck that arrived. file: its lorry receipt. Sent again when something about its papers changed: the newest state counts."""
    try:
        t = Trip.model_validate_json(trip)
    except ValidationError as exc:
        raise HTTPException(422, "the values of the trip are not complete") from exc
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or data[:3] != b"\xff\xd8\xff":
        raise HTTPException(415, "the lorry receipt must be a JPEG of at most 20 MB")
    packages = None if t.packages is None else str(t.packages).removesuffix(".0")
    with lock:
        old = next(iter(rows("SELECT * FROM jobs WHERE txn=?", (t.txn,))), None)
        if not old:
            i = run("INSERT INTO jobs (created, txn, truck_record, vehicle, invoice, packages, truck, arrived, state) VALUES (?,?,?,?,?,?,?,?,'new')", (now(), t.txn, t.record, t.vehicle, t.invoice, packages, t.truck, t.arrived)).lastrowid
            (FOLDER / f"{i:06d}.jpg").write_bytes(data)
            run("UPDATE jobs SET state='queued' WHERE id=?", (i,))
        else:
            i, new = old["id"], old["truck_record"] != t.record
            if new:  # corrected papers took the place of the first ones
                (FOLDER / f"{i:06d}.jpg").write_bytes(data)
            run("UPDATE jobs SET truck_record=?, vehicle=?, invoice=?, packages=?, truck=?, arrived=?, read=CASE WHEN ? THEN NULL ELSE read END WHERE id=?", (t.record, t.vehicle, t.invoice, packages, t.truck, t.arrived, new, i))
            if not paying(old):
                run("UPDATE jobs SET state='queued' WHERE id=? AND state IN ('ready','failed')", (i,))
    wake.set()
    return one(i)


@app.get("/v1/trips")
def trips(limit: int = 500, txn: str = ""):
    if txn:
        return rows("SELECT * FROM jobs WHERE txn=?", (txn,))
    return rows("SELECT * FROM jobs ORDER BY arrived DESC, id DESC LIMIT ?", (most(limit),))


@app.get("/v1/trips/{i}")
def trip_one(i: int):
    """With the agreed prices of the same transport company, so that a person can choose if the route has another name."""
    j = one(i)
    who = haulage.plain((j["read"] or {}).get("transporter"))
    return {**j, "rates": [r for r in rates() if who and haulage.plain(r["transporter"]) == who]}


@app.get("/v1/trips/{i}/pages/1")
def page(i: int):
    one(i)
    return FileResponse(FOLDER / f"{i:06d}.jpg", media_type="image/jpeg")


@app.get("/v1/trips/{i}/check")
def check(i: int):
    """Judged at this moment, for the UI server before a payment is prepared or approved."""
    j = one(i)
    if not j["read"]:
        raise HTTPException(409, "the lorry receipt is not read yet")
    d = judge(j)
    return {**d, "txn": j["txn"], "read": j["read"], "arrived": j["arrived"], "vehicle": j["vehicle"], "payment": j["payment"] if paying(j) else None}


def free(i: int) -> dict:
    j = one(i)
    if paying(j):
        raise HTTPException(409, "this trip has a payment already; refuse that one first")
    if j["state"] not in ("ready", "failed"):
        raise HTTPException(409, "this trip is being read")
    return j


def queue(i: int) -> dict:
    run("UPDATE jobs SET state='queued' WHERE id=?", (i,))
    wake.set()
    return one(i)


@app.post("/v1/trips/{i}/values")
def values(i: int, v: Values):
    """A person compared the values with the lorry receipt and corrected them."""
    with lock:
        j = free(i)
        read = j["read"] or haulage.receipt(["", ""])
        new = {**read, **{k: getattr(v, k).strip() or None for k in ("transporter", "receipt_number", "from_place", "to_place")}, "weight_kg": None if v.weight_kg is None else str(v.weight_kg), "doubt": []}
        new["weight"] = None if v.weight_kg is None else f"{v.weight_kg.normalize():f} kg"
        changed = [k for k in ("transporter", "receipt_number", "from_place", "to_place", "weight_kg") if new[k] != read[k]]
        may = {*("weight_kg" if d == "weight" else d for d in read["doubt"]), *(c[0] for e in j["edits"] or [] for c in e["changed"])} | {k for k in changed if read[k] is None}
        if fixed := [k for k in changed if k not in may]:
            raise HTTPException(409, f"{fixed[0].replace('_', ' ')}: Patram read this value for certain, so it stays as it is printed")
        edits = [*(j["edits"] or []), {"at": now(), "note": v.note.strip(), "changed": [[k, read[k], new[k]] for k in changed]}]
        run("UPDATE jobs SET read=?, edits=? WHERE id=?", (json.dumps(new, ensure_ascii=False), json.dumps(edits, ensure_ascii=False), i))
        return queue(i)


@app.post("/v1/trips/{i}/bill")
def bill(i: int, b: Billed):
    """What the transport company asks for. It is held against the agreed price."""
    with lock:
        free(i)
        run("UPDATE jobs SET billed=? WHERE id=?", (json.dumps({"number": b.number.strip(), "amount": str(b.amount)}) if b.amount else None, i))
        return queue(i)


@app.post("/v1/trips/{i}/choose")
def choose(i: int, c: Choice):
    """The route has another name in the contract: a person says which agreed price counts."""
    with lock:
        j = free(i)
        r = next((r for r in rates() if r["id"] == c.rate), None)
        if not r or not j["read"] or haulage.plain(r["transporter"]) != haulage.plain(j["read"]["transporter"]):
            raise HTTPException(409, "this price does not belong to this transport company")
        edits = [*(j["edits"] or []), {"at": now(), "note": c.why.strip(), "changed": [["agreed price", None, f"{r['price']} per {r['per']}"]]}]
        run("UPDATE jobs SET chosen=?, edits=? WHERE id=?", (c.rate, json.dumps(edits, ensure_ascii=False), i))
        return queue(i)


@app.post("/v1/trips/{i}/payment")
def payment(i: int, p: Paid):
    """The UI server tells which payment belongs to this trip, and how it stands."""
    run("UPDATE jobs SET payment=?, pay_state=?, paid=?, reference=?, paid_amount=? WHERE id=?", (p.payment, p.state, p.paid, p.reference, p.amount, i))
    again()  # another trip may show the same lorry receipt
    return one(i)


# ---------------------------------------------------------------- the agreed prices
@app.get("/v1/rates")
def rate_list():
    return {"rates": rows("SELECT * FROM rates ORDER BY ended IS NOT NULL, transporter, id DESC"), "readings": rows("SELECT * FROM readings ORDER BY id DESC LIMIT 20")}


@app.post("/v1/rates", status_code=201)
def rate_add(r: Rate):
    x = {**r.model_dump(mode="json"), "transporter": r.transporter.strip(), "from_place": r.from_place.strip(), "to_place": r.to_place.strip(), "price": f"{r.price:.2f}"}
    keys = ("transporter", "from_place", "to_place", "per", "price", "valid_from", "valid_until")
    with lock:
        if any(all((o[k] or None) == (x[k] or None) for k in keys) for o in rates()):
            raise HTTPException(409, "this price is in the list already")
        run("INSERT INTO rates (created, transporter, from_place, to_place, per, price, valid_from, valid_until, source, document) VALUES (?,?,?,?,?,?,?,?,?,?)", (now(), *(x[k] for k in keys), x["source"], x["document"]))
    again()
    return rate_list()


@app.post("/v1/rates/{i}/end")
def rate_end(i: int, w: Why):
    if not run("UPDATE rates SET ended=?, why=? WHERE id=? AND ended IS NULL", (now(), w.why.strip(), i)).rowcount:
        raise HTTPException(409, "this price has ended already")
    again()
    return rate_list()


@app.post("/v1/readings", status_code=202)
def reading(files: list[UploadFile], name: Annotated[str, Form(max_length=200)] = "", document: Annotated[int | None, Form()] = None):
    """A contract or rate card of a transport company. Patram reads it twice; its prices count only after a person saved them."""
    pages = to_pages([(f.filename or "paper", f.file.read(MAX_BYTES + 1)) for f in files])
    with lock:
        i = run("INSERT INTO readings (created, name, document, pages, state) VALUES (?,?,?,?,'new')", (now(), name or files[0].filename or "Price paper", document, len(pages))).lastrowid
        for k, data in enumerate(pages, 1):
            (FOLDER / f"paper_{i:06d}_{k}.jpg").write_bytes(data)
        run("UPDATE readings SET state='queued' WHERE id=?", (i,))
    wake.set()
    return {"id": i}


@app.get("/v1/readings/{i}/pages/{k}")
def reading_page(i: int, k: int):
    r = rows("SELECT * FROM readings WHERE id=?", (i,))
    if not r or not 1 <= k <= r[0]["pages"]:
        raise HTTPException(404, "no such page")
    return FileResponse(FOLDER / f"paper_{i:06d}_{k}.jpg", media_type="image/jpeg")


@app.post("/v1/readings/{i}/close")
def reading_close(i: int):
    run("UPDATE readings SET state='closed' WHERE id=?", (i,))
    return {"ok": True}

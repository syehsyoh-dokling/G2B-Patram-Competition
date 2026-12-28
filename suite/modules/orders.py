"""Module "orders": purchase orders and contracts, the baseline of every purchase.

An order comes in as a file (Patram reads it, a person confirms) or is written in the form. With it a person says which papers the vendor has to hand in, and whether a purchase
that has all of them may be approved and paid without a person. The UI server tells this module about every delivery; the rules in suite/orders.py say if it keeps to its order.
What is found holds the payment. A person may accept a difference with a reason, but not a missing paper: that one has to come.

  order:     queued -> check (a person compares and confirms) -> open -> closed or cancelled
  delivery:  belongs to one order, found by the number on the invoice or by the vendor, or chosen by a person
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError

from suite import order_sheet
from suite import orders as rules
from suite.common import MAX_BYTES, NotInDemo, data_folder, guard, most, now, patram, to_pages

FOLDER = data_folder("orders")
JSON = ("read", "vals", "required", "sent", "edits", "shape", "facts", "have", "accepted", "result", "came")
lock = threading.RLock()
db = sqlite3.connect(FOLDER / "orders.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, created TEXT, kind TEXT, origin TEXT, name TEXT, state TEXT, pages INTEGER, read TEXT, vals TEXT, required TEXT, auto INTEGER DEFAULT 0,
  once INTEGER DEFAULT 0, confirmed TEXT, sent TEXT, edits TEXT, why TEXT, shape TEXT);
CREATE TABLE IF NOT EXISTS deliveries (txn TEXT PRIMARY KEY, created TEXT, facts TEXT, have TEXT, number TEXT, number_state TEXT, order_id INTEGER, how TEXT, person INTEGER DEFAULT 0, accepted TEXT);
CREATE TABLE IF NOT EXISTS papers (id INTEGER PRIMARY KEY, created TEXT, order_id INTEGER, txn TEXT, kind TEXT, name TEXT, pages INTEGER, state TEXT, said TEXT, why TEXT);
CREATE TABLE IF NOT EXISTS formats (id INTEGER PRIMARY KEY, created TEXT, name TEXT, pages INTEGER, state TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);
UPDATE orders SET state='queued' WHERE state='running'; UPDATE papers SET state='queued' WHERE state='running'; UPDATE formats SET state='queued' WHERE state='running';
UPDATE deliveries SET number_state='queued' WHERE number_state='running';
""")
if "released" not in {r["name"] for r in db.execute("PRAGMA table_info(deliveries)")}:
    db.execute("ALTER TABLE deliveries ADD COLUMN released INTEGER NOT NULL DEFAULT 0")
if "came" not in {r["name"] for r in db.execute("PRAGMA table_info(orders)")}:
    db.execute("ALTER TABLE orders ADD COLUMN came TEXT")
if "via" not in {r["name"] for r in db.execute("PRAGMA table_info(orders)")}:  # how it came in: upload, form, api, email, folder or phone
    db.executescript("ALTER TABLE orders ADD COLUMN via TEXT; UPDATE orders SET via=CASE WHEN came IS NOT NULL THEN 'email' WHEN origin='form' THEN 'form' ELSE 'upload' END;")
db.commit()
wake, stop = threading.Event(), threading.Event()


class Terms(BaseModel):
    """What the buyer asks for: the check list and what happens when it is complete."""
    required: list[str] = Field([], max_length=30)
    auto: bool = False
    once: bool = False


class Order(Terms):
    kind: Literal["po", "contract"] = "po"
    values: dict[str, str | None] = Field(max_length=80)
    lines: list[dict[str, str | None]] = Field(max_length=200)
    shape: int | None = Field(None, description="the number of a saved form")


class Why(BaseModel):
    why: str = Field(min_length=3, max_length=300)


class Close(Why):
    state: Literal["closed", "cancelled"]


class Vendor(BaseModel):
    name: str = Field(max_length=200)
    gstin: str | None = Field(None, max_length=20)


class Sent(BaseModel):
    way: Literal["mail", "hand", "copy"] = Field(description="copy: a person mailed it to the vendor, and a copy came to G2B")
    vendor: str = Field("", max_length=200)
    email: str = Field("", max_length=200)
    mail: int | None = None


class Came(BaseModel):
    """Who or what brought this order."""
    way: Literal["email", "folder", "phone", "manual", "api"] = "email"
    sender: str = Field(max_length=200)
    to: list[str] = Field([], max_length=10, description="whom else the mail was written to; empty: it was written to G2B only")
    at: str = Field(max_length=30)


class Delivery(BaseModel):
    txn: str = Field(pattern=r"^TX-\d+$")
    began: str = Field(max_length=30)
    counts: bool = True
    ready: bool = False
    record: str = Field("", max_length=40, description="which papers the picture shows; another one is read again")
    supplier_name: str | None = Field(None, max_length=300)
    supplier_gstin: str | None = Field(None, max_length=20)
    buyer_gstin: str | None = Field(None, max_length=20)
    invoice_number: str | None = Field(None, max_length=80)
    invoice_date: str | None = Field(None, max_length=20)
    grand_total: float | None = None
    arrived: str | None = Field(None, max_length=30)
    lines: list[dict] = Field([], max_length=200)
    have: list[str] = Field([], max_length=30)


class Choice(BaseModel):
    order: int | None = Field(None, description="empty: this purchase has no order, and that is accepted")
    why: str = Field("", max_length=300)


class Accept(Why):
    key: str = Field(max_length=40)


class Must(BaseModel):
    on: bool


def run(sql: str, args=()) -> sqlite3.Cursor:
    with lock, db:
        return db.execute(sql, args)


def rows(sql: str, args=()) -> list[dict]:
    with lock:
        out = [dict(r) for r in db.execute(sql, args)]
    for r in out:
        for k in JSON:
            if k in r:
                r[k] = json.loads(r[k]) if r[k] else None
    return out


def one(table: str, i, key: str = "id") -> dict:
    r = rows(f"SELECT * FROM {table} WHERE {key}=?", (i,))
    if not r:
        raise HTTPException(404, "it is not there")
    return r[0]


def pack(x) -> str:
    return json.dumps(x, ensure_ascii=False)


def text_of(file: UploadFile) -> bytes:
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "a file is larger than 20 MB")
    return data


def page(kind: str, i: int, k: int) -> Path:
    return FOLDER / f"{kind}_{i:06d}_{k}.jpg"


def keep(kind: str, i: int, files: list[tuple[str, bytes]], pages: list[bytes]) -> None:
    for k, data in enumerate(pages, 1):
        page(kind, i, k).write_bytes(data)
    if kind == "order" and len(files) == 1 and files[0][1][:5] == b"%PDF-":
        (FOLDER / f"order_{i:06d}.pdf").write_bytes(files[0][1])


# ---------------------------------------------------------------- the work of Patram
def work(table: str, r: dict) -> None:
    ask = patram()
    if table == "orders":
        try:
            got = rules.read(ask, [page("order", r["id"], k) for k in range(1, r["pages"] + 1)], r["kind"], own())
        except NotInDemo:
            got = {"values": {}, "lines": [], "doubt": [], "demo": True}
        run("UPDATE orders SET state='check', read=? WHERE id=? AND state='running'", (pack(got), r["id"]))
    elif table == "formats":
        try:
            got = rules.layout(ask(page("format", r["id"], 1), rules.FORMAT, 2500))
        except NotInDemo:
            got = None
        run("UPDATE formats SET state=?, result=? WHERE id=?", ("ready" if got else "unread", pack(got) if got else None, r["id"]))
    elif table == "papers":
        try:
            said = rules.which(ask(page("paper", r["id"], 1), rules.WHAT, 12)) or "other"
        except NotInDemo:
            said = "demo"
        run("UPDATE papers SET state=?, said=? WHERE id=?", ("ok" if said == r["kind"] else "look", said, r["id"]))
    else:
        try:
            n, state = rules.printed_number([ask(FOLDER / f"invoice_{r['txn']}.jpg", q, 200) for q in rules.ORDER_ASK]), "ready"
        except NotInDemo:
            n, state = None, "demo"
        run("UPDATE deliveries SET number=?, number_state=? WHERE txn=? AND number_state='running'", (n, state, r["txn"]))


def loop() -> None:
    while not stop.is_set():
        job = None
        with lock:
            for table, state, key in (("orders", "state", "id"), ("formats", "state", "id"), ("papers", "state", "id"), ("deliveries", "number_state", "txn")):
                if r := next(iter(rows(f"SELECT * FROM {table} WHERE {state}='queued' ORDER BY created LIMIT 1")), None):
                    run(f"UPDATE {table} SET {state}='running' WHERE {key}=?", (r[key],))
                    job = (table, state, key, r)
                    break
        if not job:
            wake.wait(1)
            wake.clear()
            continue
        table, state, key, r = job
        try:
            work(table, r)
        except Exception as exc:  # the text of an error may hold an address, so only its type is kept
            print("orders failed:", type(exc).__name__, flush=True)
            run(f"UPDATE {table} SET {state}='failed' WHERE {key}=? AND {state}='running'", (r[key],))


@asynccontextmanager
async def life(_):
    threading.Thread(target=loop, daemon=True).start()
    yield
    stop.set()
    wake.set()


app = guard(FastAPI(title="Purchase orders and contracts", lifespan=life, docs_url=None, redoc_url=None))


@app.get("/health")
def health():
    return {"module": "orders", "ok": True}


class Company(BaseModel):
    name: str = Field("", max_length=80)
    gstin: str = Field("", max_length=15)


def own() -> dict:
    r = rows("SELECT value FROM settings WHERE name='company'")
    return json.loads(r[0]["value"]) if r else {}


@app.post("/company")
def company(c: Company):
    """Who we are, from the UI server: on every order we are the buyer."""
    run("INSERT OR REPLACE INTO settings VALUES ('company', ?)", (pack(c.model_dump()),))
    return {"ok": True}


# ---------------------------------------------------------------- orders
def brief(o: dict) -> dict:
    """The order as the rules want it."""
    v = o["vals"] or {}
    return {"id": o["id"], "kind": o["kind"], "state": o["state"], "once": bool(o["once"]), "auto": bool(o["auto"]), "required": o["required"] or [], "values": v.get("values", {}), "lines": v.get("lines", []), "before": []}


def handed(where: str, x) -> list[dict]:
    return rows(f"SELECT * FROM papers WHERE {where}=? ORDER BY id", (x,))


def counted(papers: list[dict]) -> set[str]:
    return {p["kind"] for p in papers if p["state"] == "ok" or p["state"] == "look" and p["why"]}


def shown(o: dict, whole: bool = True) -> dict:
    out = {**{k: o[k] for k in ("id", "created", "kind", "origin", "name", "state", "pages", "confirmed", "why", "sent", "came", "via")}, **{k: v for k, v in brief(o).items() if k != "before"}, "print": (FOLDER / f"order_{o['id']:06d}.pdf").exists()}
    mine = [check(d["txn"]) for d in rows("SELECT * FROM deliveries WHERE order_id=? ORDER BY txn", (o["id"],))]
    papers = handed("order_id", o["id"])
    out |= {"deliveries": [{**{k: c[k] for k in ("txn", "stop", "why", "missing", "facts", "ready")}, "counts": c["counts"]} for c in mine], "start": rules.lacking([k for k in out["required"] if rules.PAPERS[k][0] == "start" and k not in rules.BY_ITSELF], counted(papers))}
    if not whole and not o["vals"] and o["read"]:  # the list shows what Patram read, marked as not confirmed
        out["values"] = o["read"]["values"]
    if whole:
        v = o["vals"] or o["read"] or {"values": {}, "lines": []}
        out |= {"read": o["read"], "edits": o["edits"] or [], "papers": papers, "total": rules.total(v["values"], v["lines"]), "shape": o["shape"]}
    return out


@app.get("/v1/fields")
def fields():
    """For the form: everything that an order may carry, and the papers that can be asked for."""
    return {"groups": rules.FIELDS, "money": rules.MONEY, "printed": rules.PRINTED, "columns": rules.COLUMNS, "key": rules.KEY, "papers": {k: {"when": w, "name": n, "own": k in rules.BY_ITSELF} for k, (w, n) in rules.PAPERS.items()}}


@app.get("/v1/orders")
def index(limit: int = 0):
    return {"orders": [shown(o, False) for o in rows("SELECT * FROM orders ORDER BY id DESC LIMIT ?", (most(limit),))], "must": must(), "live": os.environ.get("SUITE_MODE", "demo") != "demo"}


@app.get("/v1/brief")
def how_many():
    """Asked all the time by the UI server: is there any order at all?"""
    return {"orders": rows("SELECT COUNT(*) AS n FROM orders WHERE confirmed IS NOT NULL")[0]["n"]}


@app.get("/v1/orders/{i}")
def order(i: int):
    return shown(one("orders", i))


@app.get("/v1/orders/{i}/pages/{k}")
def order_page(i: int, k: int):
    if not 1 <= k <= one("orders", i)["pages"]:
        raise HTTPException(404, "no such page")
    return FileResponse(page("order", i, k), media_type="image/jpeg")


@app.get("/v1/orders/{i}/file")
def order_file(i: int):
    """The paper itself: the PDF as it came in, or the pages put together."""
    o, path = one("orders", i), FOLDER / f"order_{i:06d}.pdf"
    if not path.exists():
        from PIL import Image

        path.write_bytes(order_sheet.pdf([Image.open(page("order", i, k)).convert("RGB") for k in range(1, o["pages"] + 1)]))
    name = "".join(ch if ch.isascii() and ch.isalnum() else "-" for ch in ((o["vals"] or {}).get("values") or {}).get("order_number") or f"order-{i}")
    return FileResponse(path, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}.pdf"'})


@app.post("/v1/orders", status_code=202)
def upload(files: list[UploadFile], kind: Annotated[Literal["po", "contract"], Form()] = "po"):
    """A purchase order or contract that exists already. Patram reads it; it counts only after a person confirmed it."""
    blobs = [(f.filename or "order", text_of(f)) for f in files]
    pages = to_pages(blobs)
    i = run("INSERT INTO orders (created, kind, origin, via, name, state, pages) VALUES (?,?,'file','upload',?,'new',?)", (now(), kind, Path(blobs[0][0]).name[:120], len(pages))).lastrowid
    keep("order", i, blobs, pages)
    run("UPDATE orders SET state='queued' WHERE id=?", (i,))
    wake.set()
    return order(i)


def clean(x: Order) -> tuple[dict, list[dict]]:
    if bad := next((k for k in x.values if k not in rules.LABEL), None):
        raise HTTPException(422, f"unknown field: {bad[:40]}")
    given, v = {k: s for k, s in x.values.items() if s and s.strip()}, {}
    for k, s in given.items():
        v[k] = rules.tidy(k, s)
        if v[k] is None:
            raise HTTPException(422, f"{rules.LABEL[k]}: this value cannot be used")
        if k.endswith("_gstin") and len(v[k]) != 15:
            raise HTTPException(422, f"{rules.LABEL[k]}: a GSTIN has 15 characters")
    lines = []
    for n, r in enumerate(x.lines, 1):
        ln = {k: rules.tidy(k, r.get(k), t) for k, _, t in rules.COLUMNS}
        if bad := next((k for k, _, _ in rules.COLUMNS if (r.get(k) or "").strip() and ln[k] is None), None):
            raise HTTPException(422, f"line {n}, {bad}: this value cannot be used")
        if any(ln.values()):
            lines.append({k: s for k, s in ln.items() if s is not None})
    if why := rules.needed(x.kind, v, lines):
        raise HTTPException(422, why)
    if bad := next((k for k in x.required if k not in rules.PAPERS), None):
        raise HTTPException(422, f"unknown paper: {bad[:40]}")
    t = rules.total(v, lines)
    if x.kind == "po" and not v.get("grand_total"):
        v["grand_total"] = t["grand_total"]
    return v, lines


def free_number(v: dict, me: int = 0) -> None:
    for o in rows("SELECT * FROM orders WHERE state IN ('open','closed') AND id<>?", (me,)):
        old = o["vals"]["values"]
        if rules.code(old["order_number"]) == rules.code(v["order_number"]) and rules.vendor_fits(old, v["vendor_name"], v.get("vendor_gstin")) is None:
            raise HTTPException(409, f"{old['order_number']} of this vendor is on the list already")


@app.post("/v1/orders/{i}/confirm")
def confirm(i: int, x: Order):
    """A person compared the values with the paper. From now on every invoice of this vendor is held against them."""
    with lock:
        o = one("orders", i)
        if o["state"] not in ("check", "failed"):
            raise HTTPException(409, "this order is not waiting for a confirmation")
        x.kind = o["kind"]
        v, lines = clean(x)
        free_number(v, i)
        read = (o["read"] or {}).get("values", {})
        changed = [[k, read.get(k), v.get(k)] for k in {*read, *v} if read.get(k) != v.get(k) and k in rules.HEAD_KEYS]
        run("UPDATE orders SET state='open', vals=?, required=?, auto=?, once=?, confirmed=?, edits=? WHERE id=?",
            (pack({"values": v, "lines": lines}), pack(x.required), x.auto, x.once, now(), pack([{"at": now(), "changed": changed}]) if changed and read else None, i))
        first()
        again()
    return order(i)


@app.post("/v1/written", status_code=201)
def written(x: Order):
    """An order that is made here. It is open at once, and its PDF is ready for the vendor."""
    v, lines = clean(x)
    shape = one("formats", x.shape)["result"] if x.shape else None
    pages = order_sheet.draw(v, lines, shape)
    with lock:
        free_number(v)
        i = run("INSERT INTO orders (created, kind, origin, via, name, state, pages, vals, required, auto, once, confirmed, shape) VALUES (?,?,'form','form',?,'new',?,?,?,?,?,?,?)",
                (now(), x.kind, v["order_number"], len(pages), pack({"values": v, "lines": lines}), pack(x.required), x.auto, x.once, now(), pack(shape) if shape else None)).lastrowid
        for k, img in enumerate(pages, 1):
            img.save(page("order", i, k), quality=90)
        if order_sheet.plain_letters(v, lines):
            (FOLDER / f"order_{i:06d}.pdf").write_bytes(order_sheet.pdf(pages))
        run("UPDATE orders SET state='open' WHERE id=?", (i,))
        first()
        again()
    return order(i)


@app.post("/v1/sum")
def add_up(x: Order):
    """The totals while the form is being filled in, and what does not fit."""
    v = {k: s for k in x.values if k in rules.LABEL and (s := rules.tidy(k, x.values[k]))}
    lines = [{k: s for k, _, t in rules.COLUMNS if (s := rules.tidy(k, r.get(k), t))} for r in x.lines]
    lines = [ln for ln in lines if ln]
    return {**rules.total(v, lines), "problems": rules.problems(x.kind, v, lines, own())}


@app.post("/v1/orders/{i}/terms")
def terms(i: int, t: Terms):
    """The check list and the kind of approval can be changed while the order is open. What was bought for how much cannot."""
    if one("orders", i)["state"] != "open":
        raise HTTPException(409, "this order is not open")
    if any(k not in rules.PAPERS for k in t.required):
        raise HTTPException(422, "unknown paper")
    run("UPDATE orders SET required=?, auto=?, once=? WHERE id=?", (pack(t.required), t.auto, t.once, i))
    return order(i)


@app.post("/v1/orders/{i}/close")
def close(i: int, c: Close):
    if not run("UPDATE orders SET state=?, why=? WHERE id=? AND state IN ('open','check','failed')", (c.state, c.why.strip(), i)).rowcount:
        raise HTTPException(409, "this order is not open")
    return order(i)


@app.post("/v1/orders/{i}/retry")
def retry(i: int):
    if not run("UPDATE orders SET state='queued' WHERE id=? AND state='failed'", (i,)).rowcount:
        raise HTTPException(409, "only an order that could not be read is read again")
    wake.set()
    return order(i)


@app.post("/v1/orders/{i}/match")
def match(i: int, x: Vendor):
    """May this order go to this vendor? Asked by the UI server before anything is mailed."""
    o = one("orders", i)
    if o["state"] != "open":
        raise HTTPException(409, "confirm the order first")
    if why := rules.vendor_fits(o["vals"]["values"], x.name, x.gstin):
        raise HTTPException(409, why)
    return {"ok": True}


@app.post("/v1/orders/{i}/came")
def came(i: int, x: Came):
    """Asked by the UI server only: this order was not uploaded on the page. If the mail went to somebody else as well, the vendor has it already."""
    one("orders", i)
    run("UPDATE orders SET via=?, came=?, sent=? WHERE id=?", (x.way, pack(x.model_dump()), pack({"way": "copy", "vendor": "", "email": ", ".join(x.to), "mail": None, "at": x.at}) if x.to else None, i))
    return order(i)


@app.post("/v1/orders/{i}/sent")
def sent(i: int, x: Sent):
    if one("orders", i)["state"] != "open":
        raise HTTPException(409, "confirm the order first")
    run("UPDATE orders SET sent=? WHERE id=?", (pack({**x.model_dump(), "at": now()}), i))
    return order(i)


# ---------------------------------------------------------------- the form of the company
@app.get("/v1/formats")
def formats():
    return rows("SELECT * FROM formats WHERE state<>'removed' ORDER BY id DESC")


@app.post("/v1/formats", status_code=202)
def format_in(files: list[UploadFile]):
    """A sample of a purchase order. Patram reads how it is laid out, and the form here takes over its heading, labels, columns and terms."""
    data = text_of(files[0])
    pages = to_pages([(files[0].filename or "sample", data)])
    i = run("INSERT INTO formats (created, name, pages, state) VALUES (?,?,?,'new')", (now(), Path(files[0].filename or "Sample").stem[:80], len(pages))).lastrowid
    keep("format", i, [], pages)
    run("UPDATE formats SET state='queued' WHERE id=?", (i,))
    wake.set()
    return one("formats", i)


@app.get("/v1/formats/{i}/pages/1")
def format_page(i: int):
    one("formats", i)
    return FileResponse(page("format", i, 1), media_type="image/jpeg")


@app.post("/v1/formats/{i}/remove")
def format_out(i: int):
    run("UPDATE formats SET state='removed' WHERE id=?", (i,))
    return {"ok": True}


# ---------------------------------------------------------------- further papers
@app.post("/v1/papers", status_code=202)
def paper(files: list[UploadFile], kind: Annotated[str, Form()], order: Annotated[int | None, Form()] = None, txn: Annotated[str, Form(pattern=r"^(TX-\d+)?$")] = ""):
    """A paper of the check list. Patram says what it is; if that is another kind, a person has to accept it with a reason."""
    if kind not in rules.PAPERS or kind in rules.BY_ITSELF:
        raise HTTPException(422, "this paper is not added here")
    if (rules.PAPERS[kind][0] == "start") != bool(order) or bool(order) == bool(txn):
        raise HTTPException(422, "this paper belongs to " + ("the order" if rules.PAPERS[kind][0] == "start" else "one delivery"))
    one("orders", order) if order else one("deliveries", txn, "txn")
    blobs = [(f.filename or "paper", text_of(f)) for f in files]
    pages = to_pages(blobs)
    i = run("INSERT INTO papers (created, order_id, txn, kind, name, pages, state) VALUES (?,?,?,?,?,?,'new')", (now(), order, txn or None, kind, Path(blobs[0][0]).name[:120], len(pages))).lastrowid
    keep("paper", i, [], pages)
    run("UPDATE papers SET state='queued' WHERE id=?", (i,))
    wake.set()
    return one("papers", i)


@app.get("/v1/papers/{i}/pages/{k}")
def paper_page(i: int, k: int):
    if not 1 <= k <= one("papers", i)["pages"]:
        raise HTTPException(404, "no such page")
    return FileResponse(page("paper", i, k), media_type="image/jpeg")


@app.post("/v1/papers/{i}/accept")
def paper_ok(i: int, w: Why):
    if not run("UPDATE papers SET why=?, state='look' WHERE id=? AND state IN ('look','failed') AND why IS NULL", (w.why.strip(), i)).rowcount:
        raise HTTPException(409, "this paper is not waiting for you")
    return one("papers", i)


@app.post("/v1/papers/{i}/remove")
def paper_out(i: int):
    run("DELETE FROM papers WHERE id=?", (i,))
    return {"ok": True}


# ---------------------------------------------------------------- deliveries
def must() -> dict:
    """Every purchase needs an order: from the first confirmed order on, unless root switched the rule off."""
    s = {r["name"]: r["value"] for r in rows("SELECT * FROM settings")}
    return {"on": s.get("must", "1") == "1", "since": s.get("since")}


def first() -> None:
    run("INSERT OR IGNORE INTO settings VALUES ('since', ?)", (now(),))


@app.post("/v1/must")
def set_must(m: Must):
    run("INSERT OR REPLACE INTO settings VALUES ('must', ?)", ("1" if m.on else "0",))
    return must()


def before(o: dict, txn: str) -> list[dict]:
    """The other deliveries of this order that count: those that went on to a payment, whatever their number; and the earlier ones, as long as this one did not go on itself."""
    mine = rows("SELECT released FROM deliveries WHERE txn=? AND order_id=?", (txn, o["id"]))
    return [{**d["facts"], "txn": d["txn"]} for d in rows("SELECT * FROM deliveries WHERE order_id=? AND txn<>? AND (released=1 OR txn<? AND ?=0) ORDER BY txn", (o["id"], txn, txn, mine[0]["released"] if mine else 0)) if d["facts"].get("counts")]


def find(d: dict) -> None:
    """Which order does this delivery belong to? Only while no person has said it."""
    if d["person"] or not d["facts"]["ready"] or d["number_state"] not in ("ready", "demo", "failed"):
        return
    open_ = [{**(b := brief(o)), "before": before(b, d["txn"])} for o in rows("SELECT * FROM orders WHERE state='open' ORDER BY id")]
    if d["order_id"] and any(o["id"] == d["order_id"] for o in open_) and not (d["number"] and rules.code(d["number"]) != rules.key_of(next(o for o in open_ if o["id"] == d["order_id"]))):
        return
    o, how, _ = rules.pick(open_, d["facts"], d["number"])
    if o or not d["order_id"]:
        run("UPDATE deliveries SET order_id=?, how=?, released=0 WHERE txn=? AND person=0", (o["id"] if o else None, how, d["txn"]))


def again() -> None:
    """A new order may be the one that an earlier delivery was waiting for."""
    for d in rows("SELECT * FROM deliveries WHERE order_id IS NULL AND person=0"):
        find(d)


def check(txn: str) -> dict:
    """How this delivery stands at this moment. stop: no payment."""
    d = one("deliveries", txn, "txn")
    facts, rule, given = d["facts"], must(), d["accepted"] or {}
    out = {"txn": txn, "facts": facts, "counts": facts["counts"], "number": d["number"], "how": d["how"], "person": bool(d["person"]), "order": None, "findings": [], "missing": [], "papers": handed("txn", txn), "choices": [], "auto": True,
           "ready": facts["ready"] and d["number_state"] in ("ready", "demo", "failed") or bool(d["person"]) and facts["ready"], "needed": rule["on"] and bool(rule["since"]) and facts["began"] >= rule["since"]}
    if d["person"] and not d["order_id"]:  # bought without an order, and a person said why
        out |= {"auto": False}
    elif not d["order_id"]:
        if d["number"]:
            no = next((o for o in rows("SELECT * FROM orders WHERE state='cancelled' ORDER BY id DESC") if rules.key_of(o["vals"] or o["read"] or {"values": {}}) == rules.code(d["number"])), None)
            out["findings"].append({"key": "number", "text": f"The invoice names the order {d['number']}, which " + ("was refused here and is not in use. Ask the purchase desk before anything is paid." if no else "is not on the list. Add it, or choose the right one."), "stop": out["needed"]})
        elif out["needed"] and out["ready"]:
            out["findings"].append({"key": "none", "text": "This purchase has no purchase order or contract yet.", "stop": True})
        out["choices"] = [{"id": o["id"], "number": o["vals"]["values"]["order_number"], "vendor": o["vals"]["values"]["vendor_name"], "same": rules.of_vendor(brief(o), facts)} for o in rows("SELECT * FROM orders WHERE state='open' ORDER BY id DESC")]
    else:
        o = brief(one("orders", d["order_id"]))
        own = handed("order_id", o["id"])
        have = counted(out["papers"]) | counted(own) | set(facts["have"])
        closed_after = o["state"] == "closed"  # the last delivery of a closed order still belongs to it
        out["findings"] = [{**f, "accepted": given.get(f["key"], {}).get("why") if f["text"] == given.get(f["key"], {}).get("text") else None} for f in rules.compare({**o, "state": "open"} if closed_after else o, facts, before(o, txn), d["number"])]
        out["missing"] = rules.lacking(o["required"], have)
        out |= {"order": {**{k: o[k] for k in ("id", "kind", "state", "once", "auto", "required")}, "number": o["values"]["order_number"], "vendor": o["values"]["vendor_name"]}, "auto": o["auto"], "have": sorted(have)}
    held = [f["text"] for f in out["findings"] if f["stop"] and not f.get("accepted")]
    if out["missing"]:
        held.append("Still missing: " + ", ".join(rules.PAPERS[k][1] for k in out["missing"]) + ".")
    return {**out, "stop": bool(held), "why": held}


@app.post("/v1/deliveries")
def delivery(x: Annotated[str, Form()], file: UploadFile | None = None):
    """The newest state of one purchase. file: its invoice, needed once, so that Patram can look for the number of the order on it."""
    try:
        d = Delivery.model_validate_json(x)
    except ValidationError as exc:
        raise HTTPException(422, "the values of the delivery are not complete") from exc
    facts = {k: v for k, v in d.model_dump().items() if k != "txn"}
    with lock:
        old = next(iter(rows("SELECT * FROM deliveries WHERE txn=?", (d.txn,))), None)
        fresh = not old or old["number_state"] == "new" or old["facts"].get("record") != d.record
        if fresh and d.ready and not file:
            return {"txn": d.txn, "picture": True}  # the UI server sends it again with the picture
        if fresh and file:
            (FOLDER / f"invoice_{d.txn}.jpg").write_bytes(to_pages([("invoice", text_of(file))])[0])
        run("INSERT INTO deliveries (txn, created, facts, number_state) VALUES (?,?,?,'new') ON CONFLICT(txn) DO UPDATE SET facts=excluded.facts", (d.txn, now(), pack(facts if d.ready or not old else {**facts, "record": old["facts"].get("record", "")})))
        if fresh and file:
            run("UPDATE deliveries SET number=NULL, number_state='queued', order_id=CASE WHEN person THEN order_id END WHERE txn=?", (d.txn,))
        find(one("deliveries", d.txn, "txn"))
    wake.set()
    return check(d.txn)


@app.get("/v1/deliveries")
def deliveries():
    return [check(d["txn"]) for d in rows("SELECT txn FROM deliveries ORDER BY txn DESC")]


@app.get("/v1/deliveries/{txn}")
def delivery_one(txn: str):
    find(one("deliveries", txn, "txn"))
    return check(txn)


@app.post("/v1/deliveries/{txn}/order")
def choose(txn: str, c: Choice):
    """A person says which order it is, or why there is none."""
    one("deliveries", txn, "txn")
    if c.order and one("orders", c.order)["state"] != "open":
        raise HTTPException(409, "this order is not open")
    if not c.order and len(c.why.strip()) < 3:
        raise HTTPException(422, "write a short reason first")
    run("UPDATE deliveries SET order_id=?, how=?, person=1, accepted=NULL, released=0 WHERE txn=?", (c.order, c.why.strip() or "chosen by a person", txn))
    return check(txn)


@app.post("/v1/deliveries/{txn}/unlink")
def unlink(txn: str):
    """The wrong order: the rules look again, and a person can choose."""
    one("deliveries", txn, "txn")
    run("UPDATE deliveries SET order_id=NULL, how=NULL, person=0, accepted=NULL, released=0 WHERE txn=?", (txn,))
    return check(txn)


@app.post("/v1/deliveries/{txn}/release")
def release(txn: str):
    """Its payment begins: from now on this delivery takes its place on the order. Only the server says so; two at once cannot take the same place."""
    with lock:
        if (x := check(txn))["stop"]:
            raise HTTPException(409, x["why"][0])
        run("UPDATE deliveries SET released=1 WHERE txn=?", (txn,))
    return {"ok": True}


@app.post("/v1/deliveries/{txn}/accept")
def accept(txn: str, a: Accept):
    """A difference is accepted with a reason. It counts for exactly this sentence: if the numbers change, the question comes back."""
    with lock:
        f = next((f for f in check(txn)["findings"] if f["key"] == a.key), None)
        if not f or not f["stop"]:
            raise HTTPException(409, "there is nothing to accept")
        if a.key in rules.KEPT or a.key == "none":
            raise HTTPException(409, "this cannot be accepted with a reason; choose another order")
        given = one("deliveries", txn, "txn")["accepted"] or {}
        run("UPDATE deliveries SET accepted=? WHERE txn=?", (pack({**given, a.key: {"text": f["text"], "why": a.why.strip(), "at": now()}}), txn))
    return check(txn)


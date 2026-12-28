"""Module "billing": bills to customers, and the money that came in for them. Two parts of a company sell: the truck company its trips, the distributor its goods.

The rules are in suite/selling.py. Patram reads a lorry receipt twice, to fill the form; a person issues the bill, and the program works out the amount again at that moment.
A bill is never changed. It is cancelled with a reason, as long as no money came in for it, and its number is not used again.
The UI server says in the header x-parts which parts a person may see, and carries bills and money to the module "ledger" (/books, not open to a browser).
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import FastAPI, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from suite import haulage, selling, sheets
from suite.common import MAX_BYTES, NotInDemo, data_folder, guard, now, patram, to_pages, today
from track1.rules import gstin_ok

FOLDER = data_folder("billing")
lock = threading.RLock()
db = sqlite3.connect(FOLDER / "billing.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS prices (id INTEGER PRIMARY KEY, created TEXT, by TEXT, unit TEXT, customer TEXT, item TEXT, from_place TEXT, to_place TEXT, per TEXT, price TEXT, rate TEXT, hsn TEXT, valid_from TEXT, valid_until TEXT, ended TEXT, why TEXT);
CREATE TABLE IF NOT EXISTS bills (id INTEGER PRIMARY KEY, created TEXT, by TEXT, unit TEXT, number TEXT UNIQUE, date TEXT, due TEXT, receipt TEXT, receipt_key TEXT, paper INTEGER, body TEXT, cancelled TEXT, why TEXT);
CREATE TABLE IF NOT EXISTS money (id INTEGER PRIMARY KEY, created TEXT, by TEXT, bill INTEGER, date TEXT, way TEXT, amount TEXT, reference TEXT, gone TEXT, why TEXT);
CREATE TABLE IF NOT EXISTS papers (id INTEGER PRIMARY KEY, created TEXT, unit TEXT);
CREATE TABLE IF NOT EXISTS company (id INTEGER PRIMARY KEY CHECK (id=1), body TEXT);
""")
app = guard(FastAPI(title="Bills to customers", docs_url=None, redoc_url=None))
Parts = Annotated[str, Header(alias="x-parts")]
By = Annotated[str, Header(alias="x-by")]
Unit = Literal["transport", "goods"]
Money = Annotated[Decimal, Field(gt=0, lt=10_000_000_000, max_digits=14, decimal_places=2)]


class Price(BaseModel):
    unit: Unit
    customer: str = Field("", max_length=120, description="empty: any customer")
    item: str = Field("", max_length=120, description="goods only")
    from_place: str = Field("", max_length=80)
    to_place: str = Field("", max_length=80)
    per: Literal["trip", "tonne", "piece"]
    price: Money
    rate: Literal["0", "0.25", "1.5", "3", "5", "18", "40"] = "0"
    hsn: str = Field("", pattern=r"^(\d{4,8})?$")
    valid_from: date
    valid_until: date | None = None

    @model_validator(mode="after")
    def fits(self):
        if self.per not in selling.PER[self.unit]:
            raise ValueError("a transport is priced for a trip or a tonne, goods for a tonne or a piece")
        if self.unit == "goods" and not self.item.strip():
            raise ValueError("name the goods")
        if self.valid_until and self.valid_until < self.valid_from:
            raise ValueError("the last day is before the first day")
        return self


class Prices(BaseModel):
    rows: list[Price] = Field(min_length=1, max_length=500)


class Bill(BaseModel):
    unit: Unit
    customer: str = Field(min_length=2, max_length=120)
    gstin: str = Field("", max_length=15)
    place: str = Field("", pattern=r"^(\d\d)?$")
    date: date
    days: int = Field(30, ge=0, le=365, description="the customer pays within so many days")
    item: str = Field("", max_length=120)
    from_place: str = Field("", max_length=80)
    to_place: str = Field("", max_length=80)
    receipt: str = Field("", max_length=40, description="number of the lorry receipt")
    weight_kg: Annotated[Decimal, Field(gt=0, lt=10_000_000)] | None = None
    pieces: Annotated[Decimal, Field(gt=0, lt=10_000_000)] | None = None
    paper: int | None = None


class Issue(Bill):
    total: Money = Field(description="the amount the person saw; the bill is only made if it is still the same")


class Received(BaseModel):
    date: date
    way: Literal["cash", "bank"] = "bank"
    amount: Money
    reference: str = Field("", max_length=80)


class Why(BaseModel):
    why: str = Field(min_length=3, max_length=200)


class Company(BaseModel):
    name: str = ""
    gstin: str = ""
    city: str = ""
    contact: str = ""


def rows(sql: str, args=()) -> list[dict]:
    with lock:
        return [dict(r) for r in db.execute(sql, args)]


def own() -> dict:
    r = rows("SELECT body FROM company")
    return json.loads(r[0]["body"]) if r else {}


def mine(unit: str, parts: str) -> None:
    if parts != "*" and unit not in parts.split(","):
        raise HTTPException(403, "This part of the company belongs to another account")


def full(b: dict) -> dict:
    """A bill with what was paid for it and what is open."""
    got = rows("SELECT * FROM money WHERE bill=? ORDER BY date, id", (b["id"],))
    x = {**json.loads(b["body"]), **{k: b[k] for k in b if k not in ("body", "receipt_key")}, "money": got}
    paid = sum((Decimal(m["amount"]) for m in got if not m["gone"]), Decimal(0))
    left = Decimal(x["total"]) - paid
    x["received"], x["open"] = f"{paid:.2f}", "0.00" if b["cancelled"] else f"{left:.2f}"
    x["state"] = "cancelled" if b["cancelled"] else "paid" if not left else "late" if b["due"] < today().isoformat() else "part" if paid else "open"
    return x


def one(i: int, parts: str) -> dict:
    r = rows("SELECT * FROM bills WHERE id=?", (i,))
    if not r:
        raise HTTPException(404, "no such bill")
    mine(r[0]["unit"], parts)
    return full(r[0])


def seen(parts: str) -> tuple[str, list]:
    units = [u for u in selling.SERIES if parts == "*" or u in parts.split(",")]
    return f"unit IN ({','.join('?' * len(units))})", units


# ---------------------------------------------------------------- between the UI server and this module
@app.get("/health")
def health():
    return {"module": "billing", "ok": True}


@app.post("/company")
def company(c: Company):
    with lock, db:
        db.execute("INSERT OR REPLACE INTO company VALUES (1,?)", (c.model_dump_json(),))
    return {"ok": True}


@app.get("/books")
def books():
    """Everything the ledger has to know, whole each time: a cancelled bill leaves it again."""
    bills = {b["id"]: b for b in map(full, rows("SELECT * FROM bills WHERE cancelled IS NULL"))}
    keep = ("id", "unit", "number", "date", "customer", "gstin", "place", "hsn", "rate", "taxable", "tax", "total", "what")
    return {"sold": [{k: b[k] for k in keep} for b in bills.values()],
            "received": [{**{k: m[k] for k in ("id", "bill", "date", "way", "amount", "reference")}, **{k: bills[m["bill"]][k] for k in ("customer", "number", "unit")}} for m in rows("SELECT * FROM money WHERE gone IS NULL") if m["bill"] in bills]}


# ---------------------------------------------------------------- prices
def price_rows(parts: str) -> list[dict]:
    where, units = seen(parts)
    return rows(f"SELECT * FROM prices WHERE {where} ORDER BY ended IS NOT NULL, unit, customer, item, id DESC", units)


@app.get("/v1/state")
def state(parts: Parts = "*"):
    where, units = seen(parts)
    return {"today": today().isoformat(), "units": units, "company": own(), "prices": price_rows(parts), "rates": selling.RATES, "bills": [full(b) for b in rows(f"SELECT * FROM bills WHERE {where} ORDER BY id DESC", units)]}


@app.post("/v1/prices", status_code=201)
def price_add(x: Prices, parts: Parts = "*", by: By = ""):
    """One price or a whole table: all rows, or none."""
    keys = ("unit", "customer", "item", "from_place", "to_place", "per", "price", "rate", "hsn", "valid_from", "valid_until")
    new = 0
    with lock, db:
        for p in x.rows:
            mine(p.unit, parts)
        old = {tuple(r[k] or "" for k in keys) for r in rows("SELECT * FROM prices WHERE ended IS NULL")}
        for p in x.rows:
            d = {**p.model_dump(mode="json"), **{k: " ".join(getattr(p, k).split()) for k in ("customer", "item", "from_place", "to_place")}, "price": f"{p.price:.2f}"}
            if p.unit == "goods":
                d["from_place"] = d["to_place"] = ""
            else:
                d["item"] = ""
            if (key := tuple(d[k] or "" for k in keys)) in old:
                continue
            old.add(key)
            db.execute(f"INSERT INTO prices (created, by, {', '.join(keys)}) VALUES ({','.join('?' * (len(keys) + 2))})", (now(), unquote(by), *(d[k] for k in keys)))
            new += 1
    if not new:
        raise HTTPException(409, "These prices are in the list already")
    return {"new": new}


@app.post("/v1/prices/{i}/end")
def price_end(i: int, w: Why, parts: Parts = "*"):
    r = rows("SELECT unit FROM prices WHERE id=?", (i,))
    if not r:
        raise HTTPException(404, "no such price")
    mine(r[0]["unit"], parts)
    with lock, db:
        if not db.execute("UPDATE prices SET ended=?, why=? WHERE id=? AND ended IS NULL", (now(), w.why.strip(), i)).rowcount:
            raise HTTPException(409, "this price has ended already")
    return {"ok": True}


HEADS = {"customer": ("customer", "buyer", "party"), "item": ("goods", "item", "product", "material"), "from_place": ("from", "origin"), "to_place": ("to", "destination"), "per": ("per", "unit", "basis"), "price": ("price", "rate", "price (rs)", "amount"),
         "rate": ("gst", "gst rate", "gst %"), "hsn": ("hsn", "sac", "hsn/sac"), "valid_from": ("valid from", "from day", "start"), "valid_until": ("valid until", "until day", "valid to", "end")}
WORDS = {"tonne": "tonne", "ton": "tonne", "mt": "tonne", "per tonne": "tonne", "trip": "trip", "per trip": "trip", "truck": "trip", "piece": "piece", "pcs": "piece", "per piece": "piece"}


@app.post("/v1/prices/table")
def price_table(file: UploadFile, unit: Annotated[Unit, Form()], parts: Parts = "*"):
    """What a price table holds. Nothing is saved here: a person looks at the rows first."""
    mine(unit, parts)
    try:
        heads, body = sheets.table(file.filename or "", file.file.read(MAX_BYTES + 1), HEADS)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if missing := [k for k in ("price", "per", "valid_from", *(("item",) if unit == "goods" else ())) if k not in heads]:
        raise HTTPException(422, "The table needs the columns " + ", ".join({"price": "Price", "per": "Per", "valid_from": "Valid from", "item": "Goods"}[k] for k in missing))
    out = []
    for n, r in body[:501]:
        first, last, price, gst = sheets.day(r["valid_from"]), sheets.day(r.get("valid_until")), sheets.amount(r["price"]), sheets.amount((r.get("rate") or "0").replace("%", ""))
        x = {"unit": unit, **{k: r.get(k) or "" for k in ("customer", "item", "from_place", "to_place", "hsn")}, "per": WORDS.get(r["per"].lower(), r["per"]), "price": None if price is None else str(price),
             "rate": "" if gst is None else f"{gst.normalize():f}", "valid_from": first.isoformat() if first else "", "valid_until": last.isoformat() if last else None}
        try:
            if r.get("valid_until") and not last:
                raise ValueError("the last day cannot be read")
            Price(**x)
            bad = ""
        except ValueError as exc:
            errors = getattr(exc, "errors", None)
            bad = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}".lstrip(": ").replace("Value error, ", "") for e in errors()) if errors else str(exc)
        out.append({"row": n, "values": x, "bad": bad})
    if not out:
        raise HTTPException(422, "No price was found")
    if len(out) > 500:
        raise HTTPException(422, "At most 500 prices at once")
    return {"rows": out}


# ---------------------------------------------------------------- the lorry receipt, read by Patram
@app.post("/v1/papers", status_code=201)
def paper(file: UploadFile, unit: Annotated[Unit, Form()], page: Annotated[int, Form(ge=1, le=8)] = 1, parts: Parts = "*"):
    """Two looks at a lorry receipt. A value counts only if both gave the same; the person sees the rest as empty fields."""
    mine(unit, parts)
    pages = to_pages([(file.filename or "receipt", file.file.read(MAX_BYTES + 1))])
    if page > len(pages):
        raise HTTPException(422, "This paper has no such page")
    with lock, db:
        i = db.execute("INSERT INTO papers (created, unit) VALUES (?,?)", (now(), unit)).lastrowid
    path = FOLDER / f"paper_{i:06d}.jpg"
    path.write_bytes(pages[page - 1])
    try:
        ask = patram()
        v = haulage.receipt([ask(path, p, 300) for p in haulage.RECEIPT])
    except NotInDemo:
        return {"paper": i, "read": None}
    except Exception as exc:  # the text of an error may hold an address, so only its type is kept
        print("billing failed:", type(exc).__name__, flush=True)
        raise HTTPException(502, "Patram did not answer") from exc
    return {"paper": i, "read": {k: v[k] for k in ("transporter", "receipt_number", "from_place", "to_place", "weight_kg", "freight", "doubt")}}


@app.get("/v1/papers/{i}")
def paper_page(i: int, parts: Parts = "*"):
    r = rows("SELECT unit FROM papers WHERE id=?", (i,))
    if not r:
        raise HTTPException(404, "no such paper")
    mine(r[0]["unit"], parts)
    return FileResponse(FOLDER / f"paper_{i:06d}.jpg", media_type="image/jpeg")


# ---------------------------------------------------------------- the bills
def key_of(b: Bill) -> str:
    """One lorry receipt is billed once. The numbers of a distributor's receipts come from many transport companies, so there the customer belongs to it."""
    r = re.sub(r"\W", "", b.receipt).upper()
    return r and (r if b.unit == "transport" else f"{r}/{haulage.plain(b.customer)}")


def worked(b: Bill, parts: str) -> dict:
    mine(b.unit, parts)
    gstin = b.gstin.strip().upper()
    if gstin and not gstin_ok(gstin):
        raise HTTPException(422, "The GSTIN of the customer is not valid: its check digit does not fit")
    if b.date > today():
        raise HTTPException(422, "This day has not come yet")
    if gstin and b.place and b.place != gstin[:2] and b.unit == "transport":
        raise HTTPException(422, "The state and the GSTIN of the customer do not fit together")
    if b.paper and not rows("SELECT 1 FROM papers WHERE id=? AND unit=?", (b.paper, b.unit)):
        raise HTTPException(422, "This paper is not known")
    if (k := key_of(b)) and (old := rows("SELECT number FROM bills WHERE unit=? AND receipt_key=? AND cancelled IS NULL", (b.unit, k))):
        raise HTTPException(409, f"Lorry receipt {b.receipt.strip()} is on bill {old[0]['number']} already")
    x = {"unit": b.unit, **{k: " ".join(getattr(b, k).split()) for k in ("customer", "item", "from_place", "to_place")}, "gstin": gstin, "place": b.place, "day": b.date.isoformat(),
         "weight_kg": None if b.weight_kg is None else str(b.weight_kg), "pieces": None if b.pieces is None else str(b.pieces)}
    try:
        return {**x, **selling.work_out(x, [p for p in price_rows("*") if not p["ended"]], own())}
    except selling.NoBill as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/v1/quote")
def quote(b: Bill, parts: Parts = "*"):
    """What the bill would be. Nothing is kept."""
    return worked(b, parts)


@app.post("/v1/bills", status_code=201)
def issue(b: Issue, parts: Parts = "*", by: By = ""):
    with lock, db:
        x = worked(b, parts)
        if Decimal(x["total"]) != b.total:
            raise HTTPException(409, f"The amount is now {x['total']}: a price changed. Look at it again")
        series = selling.number(b.unit, x["day"], 0)[:-4]
        last = max((int(r["number"][len(series):]) for r in rows("SELECT number FROM bills WHERE number LIKE ?", (series + "%",))), default=0)
        i = db.execute("INSERT INTO bills (created, by, unit, number, date, due, receipt, receipt_key, paper, body) VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (now(), unquote(by), b.unit, selling.number(b.unit, x["day"], last), x["day"], (b.date + timedelta(days=b.days)).isoformat(), b.receipt.strip(), key_of(b) or None, b.paper, json.dumps(x, ensure_ascii=False))).lastrowid
    return one(i, "*")


@app.get("/v1/bills/{i}")
def bill(i: int, parts: Parts = "*"):
    return {**one(i, parts), "company": own()}


@app.post("/v1/bills/{i}/received", status_code=201)
def received(i: int, m: Received, parts: Parts = "*", by: By = ""):
    with lock, db:
        b = one(i, parts)
        if m.date > today() or m.date.isoformat() < b["date"]:
            raise HTTPException(422, "The money came in between the day of the bill and today")
        if m.amount > Decimal(b["open"]):
            raise HTTPException(409, f"Only {b['open']} is open on this bill")
        db.execute("INSERT INTO money (created, by, bill, date, way, amount, reference) VALUES (?,?,?,?,?,?,?)", (now(), unquote(by), i, m.date.isoformat(), m.way, f"{m.amount:.2f}", m.reference.strip()))
    return one(i, "*")


@app.post("/v1/bills/{i}/received/{k}/withdraw")
def not_received(i: int, k: int, w: Why, parts: Parts = "*"):
    one(i, parts)
    with lock, db:
        if not db.execute("UPDATE money SET gone=?, why=? WHERE id=? AND bill=? AND gone IS NULL", (now(), w.why.strip(), k, i)).rowcount:
            raise HTTPException(409, "this entry was withdrawn already")
    return one(i, "*")


@app.post("/v1/bills/{i}/cancel")
def cancel(i: int, w: Why, parts: Parts = "*"):
    with lock, db:
        b = one(i, parts)
        if b["cancelled"]:
            raise HTTPException(409, "this bill is cancelled already")
        if Decimal(b["received"]):
            raise HTTPException(409, "Money came in for this bill. Withdraw that entry first")
        db.execute("UPDATE bills SET cancelled=?, why=? WHERE id=?", (now(), w.why.strip(), i))
    return one(i, "*")

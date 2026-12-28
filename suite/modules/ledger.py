"""Module "ledger": the one table of all entries of the shop, and the statements for the owner, the bank and the tax office (track4/ledger.py, track4/reports.py).

It calls no other module. The UI server brings the finished bills and the confirmed payments with the ID of their transaction (/feed); this address is not open to
a browser. What no paper shows (opening balances, daily sales, expenses, loans, a stock count) is entered by a person on the page "Accounts" or on the phone of the shop.
An entry is never overwritten: a person withdraws it with a reason, and it stays in the list of withdrawn entries.
Every entry belongs to one part of the company (truck company, distributor and warehouse, operations). The UI server says in the header x-parts which parts the person may see;
everything here then works on these entries only. "*" is the root account: the one journal of the whole company, and the forms for the bank and the tax office.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
import threading
from datetime import date
from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import FastAPI, Header, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from suite import sheets
from suite.common import MAX_BYTES, ROOT, NotInDemo, data_folder, guard, now, patram_text, today

sys.path.insert(0, str(ROOT / "track4"))
import engine as E  # noqa: E402
import ledger as L  # noqa: E402
import reports as R  # noqa: E402
from engines.say import say  # noqa: E402

lock = threading.RLock()
db = sqlite3.connect(data_folder("ledger") / "ledger.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS vouchers (key TEXT PRIMARY KEY, body TEXT NOT NULL, created TEXT NOT NULL, by TEXT, gone TEXT, why TEXT);
CREATE TABLE IF NOT EXISTS own (id INTEGER PRIMARY KEY, once TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS uses (bill INTEGER PRIMARY KEY, use TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);
""")
app = guard(FastAPI(title="Ledger", docs_url=None, redoc_url=None))
USES = {"goods": "Goods to sell", "Equipment": "Equipment", "own": "No GST credit allowed (section 17(5))", **{k: k for k in L.EXPENSES}}
Amount = Annotated[float, Field(ge=0, le=1e10, allow_inf_nan=False)]
Period = Annotated[str, Query(pattern=r"^\d{4}-\d\d$")]
Parts = Annotated[str, Header(alias="x-parts")]
By = Annotated[str, Header(alias="x-by")]
FOR_A_PART = ("table", "trial", "profit", "payables", "receivables", "cash")  # the other reports speak for the whole company


class Feed(BaseModel):
    company: dict = {}
    bills: list[dict] | None = Field(None, description="all bills that are in the purchase books now, each with txn; None: the module did not answer")
    payments: list[dict] | None = None
    sold: list[dict] | None = Field(None, description="all bills to customers that were not cancelled")
    received: list[dict] | None = Field(None, description="the money customers paid for them")


class Entry(BaseModel):
    kind: Literal["sale", "expense", "opening", "stock", "capital", "drawings", "loan", "loan_repaid", "limit", "limit_repaid", "customer", "supplier", "gst", "banked", "equipment", "income", "depreciation"]
    date: date
    amount: Amount = 0
    way: Literal["cash", "bank"] = "cash"
    account: str = Field("", max_length=60)
    rate: float = 0
    cash: Amount = 0
    bank: Amount = 0
    credit: Amount = 0
    party: str = Field("", max_length=120)
    gstin: str = Field("", max_length=15)
    number: str = Field("", max_length=40)
    hsn: str = Field("", max_length=8, pattern=r"^\d*$")
    place: str = Field("", max_length=2, pattern=r"^(\d\d)?$")
    note: str = Field("", max_length=200)
    opening: dict[str, Amount] = {}
    once: str = Field("", max_length=80, description="the same number when a phone sends again after a lost answer")
    by: str = Field("", max_length=80)
    unit: Literal["", "transport", "goods", "office"] = Field("", description="the part of the company; empty: the usual one for this kind of entry")


class Many(BaseModel):
    file: str = Field(pattern=r"^[0-9a-f]{16}$", description="the mark of the table, from /v1/import, so that the same row is never entered twice")
    rows: Annotated[dict[int, Entry], Field(min_length=1, max_length=2000)]


class Why(BaseModel):
    why: str = Field(min_length=3, max_length=200)


class Use(BaseModel):
    bill: int
    use: str


def rows(sql: str, args=()) -> list[dict]:
    with lock:
        return [dict(r) for r in db.execute(sql, args)]


def vouchers(parts: str = "*") -> dict[str, dict]:
    every = {r["key"]: json.loads(r["body"]) for r in rows("SELECT key, body FROM vouchers WHERE gone IS NULL ORDER BY key")}
    return every if parts == "*" else {k: v for k, v in every.items() if L.unit_of(v) in parts.split(",")}


def units(parts: str) -> list[str]:
    return [u for u in L.UNITS if parts == "*" or u in parts.split(",")]


def whole(parts: str) -> None:
    if parts != "*":
        raise HTTPException(403, "Only the root account sees the whole company")


def into(e: Entry, v: dict, parts: str) -> dict:
    """The entry with its part: the one that was chosen, else the usual one, else the first part of this person."""
    mine = units(parts)
    u = e.unit or (L.unit_of(v) if L.unit_of(v) in mine else mine[0])
    if u not in mine:
        raise HTTPException(403, "This part of the company belongs to another account")
    if e.kind == "stock" and u != "goods":
        raise HTTPException(422, "Only the warehouse has a stock to count")
    return {**v, "unit": u}


def company() -> dict:
    r = rows("SELECT value FROM settings WHERE name='company'")
    return json.loads(r[0]["value"]) if r else {}


def book(entry: Entry) -> dict:
    """An entry of a person as a voucher. The rules of the books refuse what cannot be."""
    e = entry
    if e.date > today():
        raise ValueError("this day has not come yet")
    if e.gstin and not E.gstin_ok(e.gstin):
        raise ValueError("this GSTIN is not valid")
    if e.kind == "sale":
        own = (company().get("gstin") or "")[:2]
        place = e.place or e.gstin[:2]
        return L.sale(e.date, e.rate, e.cash, e.bank, e.credit, e.party.strip(), e.gstin, e.number.strip(), e.hsn, bool(own and place and own != place), place, e.note.strip())
    if e.kind == "expense":
        return L.expense(e.date, e.account, e.amount, e.way, e.note.strip())
    if e.kind == "opening":
        return L.opening(e.date, e.note.strip(), **e.opening)
    if e.kind == "stock":
        return L.count(e.date, e.amount, e.note.strip())
    return L.move(e.kind, e.date, e.amount, e.way, e.party.strip(), e.note.strip())


@app.get("/health")
def health():
    return {"module": "ledger", "ok": True}


# ---------------------------------------------------------------- what the other modules know, brought by the UI server
@app.post("/feed")
def feed(x: Feed):
    """The whole present state each time, so that a bill that was taken out of the books leaves the ledger too."""
    with lock, db:
        if x.company:
            db.execute("INSERT OR REPLACE INTO settings VALUES ('company',?)", (json.dumps(x.company),))
        uses = {r["bill"]: r["use"] for r in db.execute("SELECT * FROM uses")}
        before = {v["record"]: v.get("refused") for k, v in vouchers().items() if k.startswith("bill-")}  # Pay did not answer: what it said before still counts
        for kind, items in (("bill", x.bills), ("payment", x.payments), ("sold", x.sold), ("received", x.received)):
            if items is None:
                continue
            new = {}
            for i in items:
                v = L.from_bill(i, uses.get(i["id"], "goods")) if kind == "bill" else L.from_sold(i) if kind == "sold" else L.from_received(i) if kind == "received" else L.from_payment(i, f"bill-{i['bill_id']}" if i.get("bill_id") else "")
                if v:
                    mark = i.get("refused") if kind == "bill" and x.payments is not None else before.get(i["id"]) if kind == "bill" else None
                    new[f"{kind}-{i['id']}"] = json.dumps({**v, "txn": i.get("txn") or i.get("number") or "", "record": i["id"], **({"refused": mark} if mark else {})}, ensure_ascii=False)
            for r in db.execute("SELECT key, gone FROM vouchers WHERE key LIKE ?", (f"{kind}-%",)).fetchall():
                if r["key"] not in new and not r["gone"]:
                    db.execute("UPDATE vouchers SET gone=?, why='Taken out in its own module' WHERE key=?", (now(), r["key"]))
            for k, body in new.items():
                db.execute("INSERT INTO vouchers (key, body, created, by) VALUES (?,?,?,'') ON CONFLICT(key) DO UPDATE SET body=excluded.body, gone=NULL, why=NULL WHERE body<>excluded.body OR gone IS NOT NULL", (k, body, now()))
    return {"ok": True}


@app.get("/v1/paid")
def paid(parts: Parts = "*"):
    """The payments of the module Pay as they stand in the journal: number of the payment -> what left the bank. For the check in the report of all purchases."""
    v = vouchers(parts)
    entry = {**{k: k for k in v if k.startswith("payment-")}, **{r["once"]: f"LG-{r['id']:06d}" for r in rows("SELECT id, once FROM own WHERE once LIKE 'freight-%'")}}
    return {once: L.r2(sum(c - d for acc, _, d, c in v[k]["lines"] if acc == "Bank")) for once, k in entry.items() if k in v}


# ---------------------------------------------------------------- entries of a person
@app.get("/v1/state")
def state(parts: Parts = "*"):
    v, mine = vouchers(parts), units(parts)
    uses = {r["bill"]: r["use"] for r in rows("SELECT * FROM uses")}
    return {"today": today().isoformat(), "periods": L.periods(v, today()), "root": parts == "*", "units": {u: L.UNITS[u] for u in mine}, "groups": R.GROUPS if parts == "*" else {"books": R.GROUPS["books"]}, "reports": {k: {"group": g, "title": t, "whose": w} for k, (g, t, w) in R.REPORTS.items() if parts == "*" or k in FOR_A_PART},
            "import": {"in": IN, "out": OUT}, "expenses": list(L.EXPENSES), "rates": L.RATES, "uses": USES,
            "opening": {L.unit_of(x): k for k, x in v.items() if x["kind"] == "opening"}, "openings": L.OPENING, "entries": len(v), "moves": {k: m[2] for k, m in L.MOVES.items()}, "sample": any(x.get("sample") for x in v.values()),
            "bills": [{"bill": x["record"], "key": k, "txn": x["txn"], "date": x["date"], "party": x["party"], "number": x["number"], "use": uses.get(x["record"], "goods")} for k, x in v.items() if k.startswith("bill-")],
            "own": [{"key": r["key"], "kind": L.KINDS[b["kind"]], "unit": L.unit_of(b), "created": r["created"], "by": r["by"], "gone": r["gone"], "why": r["why"]} for r in rows("SELECT * FROM vouchers WHERE key LIKE 'LG-%' ORDER BY key DESC")
                    if L.unit_of(b := json.loads(r["body"])) in mine][:100]}


@app.post("/v1/entries", status_code=201)
def add(e: Entry, parts: Parts = "*", by: By = ""):
    try:
        v = into(e, book(e), parts)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    with lock, db:
        if e.once and (old := db.execute("SELECT id FROM own WHERE once=?", (e.once,)).fetchone()):
            return {"key": f"LG-{old['id']:06d}"}
        opened = [x for x in vouchers().values() if x["kind"] == "opening"] if e.kind == "opening" else []
        if any(L.unit_of(x) == v["unit"] for x in opened):
            raise HTTPException(409, "there are opening balances already: withdraw them first")
        if e.opening.get("stock") and any(acc == "Stock" for x in opened for acc, *_ in x["lines"]):
            raise HTTPException(409, "the stock stands in the opening balances of another part already")
        key = f"LG-{db.execute('INSERT INTO own (once) VALUES (?)', (e.once or None,)).lastrowid:06d}"
        db.execute("INSERT INTO vouchers (key, body, created, by) VALUES (?,?,?,?)", (key, json.dumps({**v, "txn": key}, ensure_ascii=False), now(), unquote(by) or e.by))
    return {"key": key}


# ---------------------------------------------------------------- a table of money in and money out, for example from the bank
IN = {"sale": "Sales", "customer": "A customer paid a bill", "income": "Other income", "capital": "Owner put money in", "loan": "Loan received", "limit": "Taken from the cash credit limit"}
OUT = {**{k: k for k in L.EXPENSES}, "supplier": "A supplier was paid", "equipment": "Equipment bought", "loan_repaid": "Loan repaid", "drawings": "Owner took money out", "gst": "GST paid with a challan", "limit_repaid": "Paid back to the cash credit limit", "banked": "Cash taken to the bank"}
SAME = {"salary": "Salaries and wages", "salaries": "Salaries and wages", "wages": "Salaries and wages", "diesel": "Fuel", "petrol": "Fuel", "toll": "Tolls and permits", "tolls": "Tolls and permits", "freight": "Transport", "power": "Electricity",
        "internet": "Telephone and internet", "phone": "Telephone and internet", "bank charges": "Bank charges and interest", "interest": "Bank charges and interest", "sales": "sale", "sale": "sale", "other": "Other expenses"}
HEADS = {"date": ("date", "day", "txn date", "transaction date", "value date", "tanggal"), "in": ("money in", "in", "income", "credit", "deposit", "deposits", "received", "pemasukan"), "out": ("money out", "out", "expense", "debit", "withdrawal", "withdrawals", "paid", "pengeluaran"),
         "what": ("what for", "account", "category", "head", "kategori"), "way": ("cash or bank", "way", "mode", "paid with"), "party": ("name", "party", "customer", "supplier", "nama"), "note": ("note", "description", "narration", "particulars", "remarks", "keterangan"), "rate": ("gst rate", "gst", "gst %")}


@app.post("/v1/import")
def read_table(file: UploadFile, parts: Parts = "*"):
    """What a table holds. Nothing is entered here: a person looks at the rows first."""
    data = file.file.read(MAX_BYTES + 1)
    try:
        heads, body = sheets.table(file.filename or "", data, HEADS)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if "date" not in heads or not {"in", "out"} & set(heads):
        raise HTTPException(422, "The first rows must name the columns Date, Money in and Money out")
    names = {str(t).lower(): k for k, t in (*IN.items(), *OUT.items())}
    known = [(L.day(v["date"]), L.r2(sum(d - c for acc, _, d, c in v["lines"] if acc in ("Cash", "Bank")))) for v in vouchers(parts).values()]
    out = []
    for n, r in body:
        came, went, when, bad = sheets.amount(r.get("in")), sheets.amount(r.get("out")), sheets.day(r.get("date")), []
        if not r.get("date") and not came and not went:
            continue  # a line without a value
        said = (r.get("what") or "").strip().lower()
        what = names.get(said) or SAME.get(said) or ""
        way = "cash" if (r.get("way") or "").strip().lower() == "cash" else "bank"
        if not when:
            bad.append("the day cannot be read")
        elif when > today():
            bad.append("this day has not come yet")
        if bool(came) == bool(went) or (came or went or 0) <= 0:
            bad.append("one amount, in or out, is needed")
        if what and what not in (IN if came else OUT):
            what = ""
        amount = float(came or went or 0)
        twin = bool(when) and any(abs((d - when).days) <= 3 and abs(x - (amount if came else -amount)) < 0.005 for d, x in known)
        rate = sheets.amount((r.get("rate") or "").replace("%", ""))
        out.append({"row": n, "date": when.isoformat() if when else "", "in": bool(came), "amount": amount, "what": what, "said": (r.get("what") or "")[:60], "way": way, "party": (r.get("party") or "")[:120], "note": (r.get("note") or "")[:200],
                    "rate": None if rate is None else float(rate), "bad": bad, "twin": twin})
    if not out:
        raise HTTPException(422, "No row with a day and an amount was found")
    if len(out) > 2000:
        raise HTTPException(422, "At most 2,000 rows at once")
    return {"file": hashlib.sha256(data).hexdigest()[:16], "rows": out}


@app.post("/v1/entries/many", status_code=201)
def add_many(x: Many, parts: Parts = "*", by: By = ""):
    """The rows of one table that a person looked at: all of them, or none."""
    made = []
    for n, e in sorted(x.rows.items()):
        if e.kind in ("opening", "stock"):
            raise HTTPException(422, f"Row {n}: this is no money in or out")
        try:
            made.append((n, into(e, book(e), parts)))
        except ValueError as exc:
            raise HTTPException(422, f"Row {n}: {exc}") from exc
    keys = []
    with lock, db:
        for n, v in made:
            once = f"table-{x.file}-{n}"
            if db.execute("SELECT 1 FROM own WHERE once=?", (once,)).fetchone():
                continue
            key = f"LG-{db.execute('INSERT INTO own (once) VALUES (?)', (once,)).lastrowid:06d}"
            db.execute("INSERT INTO vouchers (key, body, created, by) VALUES (?,?,?,?)", (key, json.dumps({**v, "txn": key}, ensure_ascii=False), now(), unquote(by)))
            keys.append(key)
    return {"entered": len(keys), "before": len(made) - len(keys)}


@app.post("/v1/entries/{key}/withdraw")
def withdraw(key: str, x: Why, parts: Parts = "*"):
    if key.startswith("LG-") and key not in vouchers(parts) and key in vouchers():
        raise HTTPException(403, "This part of the company belongs to another account")
    with lock, db:
        if not key.startswith("LG-") or not db.execute("UPDATE vouchers SET gone=?, why=? WHERE key=? AND gone IS NULL", (now(), x.why.strip(), key)).rowcount:
            raise HTTPException(409, "only an entry that a person made can be withdrawn here, and only once")
    return {"ok": True}


@app.post("/v1/use")
def use(x: Use, parts: Parts = "*"):
    """What a bill was for. It decides in which account its value stands, and if its GST can be a credit."""
    if "goods" not in units(parts):
        raise HTTPException(403, "This part of the company belongs to another account")
    if x.use not in USES:
        raise HTTPException(422, "choose what this bill was for")
    with lock, db:
        db.execute("INSERT OR REPLACE INTO uses VALUES (?,?)", (x.bill, x.use))
    return {"ok": True}


@app.post("/v1/samples", status_code=201)
def samples(parts: Parts = "*"):
    """Invented figures for the demo: three months of a small shop. Only in the demo, and only into empty books of a person."""
    whole(parts)
    if os.environ.get("SUITE_MODE", "demo") != "demo":
        raise HTTPException(403, "sample figures exist in the demo only")
    if any(k.startswith("LG-") for k in vouchers()):
        raise HTTPException(409, "there are entries already")
    y, made = 2026, []
    made.append(L.opening(date(y, 9, 30), "Sample figures", cash=38000, bank=212000, stock=465000, receivables=24000, equipment=185000, deposits=30000, term_loan=140000, limit=60000, payables=96000, credit_cgst=4100, credit_sgst=4100))
    for m, last, five, eighteen in ((10, 31, 182000, 236000), (11, 30, 201000, 268000), (12, 15, 96000, 131000)):
        for rate, total in ((5, five), (18, eighteen)):
            made.append(L.sale(date(y, m, last), rate, cash=round(total * .22), bank=round(total * .7), credit=total - round(total * .22) - round(total * .7), note="Sample figures"))
        for k, (name, taxable, rate, inter) in enumerate((("Sample Grain Traders", 96000, 5, False), ("Sample Spice Mill", 61000, 5, False), ("Sample Soap Agency", 118000, 18, False), ("Sample Hardware Depot", 52000, 18, True)), 1):
            net, d = round(taxable * (five + eighteen) / 418000), date(y, m, min(3 * k + 1, last))
            tax = {"cgst": 0, "sgst": 0, "igst": L.r2(net * rate / 100)} if inter else {"cgst": L.r2(net * rate / 200), "sgst": L.r2(net * rate / 200), "igst": 0}
            total = float(round(net + sum(tax.values())))
            bill = {"supplier_name": name, "supplier_gstin": None, "invoice_number": f"SAMPLE/{m}/{k}", "invoice_date": d.isoformat(), "place_of_supply": None, "taxable_value": net, **tax, "grand_total": total}
            made.append({**L.from_bill({"id": 0, "state": "done", "values": bill, "split": [{"rate": rate, "taxable": net, "tax": sum(tax.values())}], "itc": "claim"}), "inter": inter, "note": "Sample figures"})
            if m < 12:
                made.append(L.move("supplier", date(y, m, min(last, 16 + 3 * k)), total, "bank", name, "Sample figures"))
        for account, amount, way in (("Rent", 18000, "bank"), ("Salaries and wages", 26000, "bank"), ("Electricity", 4300, "bank"), ("Bank charges and interest", 1950, "bank"), ("Transport", 3200, "cash")):
            made.append(L.expense(date(y, m, min(last, 28)), account, amount, way, "Sample figures"))
        made.append(L.move("drawings", date(y, m, min(last, 20)), 15000, "bank", note="Sample figures"))
        made.append(L.move("banked", date(y, m, last), 60000 if m < 12 else 30000, note="Sample figures"))
    made += [L.move("supplier", date(y, 10, 20), 96000, "bank", "Opening balance", "Sample figures"),
             L.move("customer", date(y, 11, 5), 24000, "bank", "Opening balance", "Sample figures"), L.move("loan_repaid", date(y, 12, 5), 10000, "bank", note="Sample figures"), L.count(date(y, 12, 17), 548000, "Sample figures")]
    for due, paid in (("2026-10", date(y, 11, 20)), ("2026-11", date(y, 12, 18))):  # the GST of a month is paid by the 20th of the next one
        if cash := L.r2(sum(L.gst(dict(enumerate(made)), due + "-31")[due]["cash"].values())):
            made.append(L.move("gst", paid, cash, "bank", note="Sample figures"))
    with lock, db:
        for v in made:
            key = f"LG-{db.execute('INSERT INTO own (once) VALUES (NULL)').lastrowid:06d}"
            db.execute("INSERT INTO vouchers (key, body, created, by) VALUES (?,?,?,'Sample figures')", (key, json.dumps({**v, "txn": key, "sample": True}), now()))
    return {"entries": len(made)}


# ---------------------------------------------------------------- the reports
def made(key: str, period: str, margin: float, parts: str = "*") -> dict:
    if key not in R.REPORTS:
        raise HTTPException(404, "no such report")
    if key not in FOR_A_PART:
        whole(parts)
    try:
        v = vouchers(parts)
        r = R.make(key, v, period or L.year_of(today()), today(), company(), margin)
    except ValueError as exc:
        raise HTTPException(422, "choose a month such as 2026-12 or a financial year such as 2026-27") from exc
    if parts != "*":
        r["notes"].insert(0, f"Only the entries of: {', '.join(L.UNITS[u] for u in units(parts))}.")
    if any(x.get("sample") for x in v.values()):
        r["notes"].insert(0, "Holds invented sample figures of the demo.")
    return r


def file(data: bytes, name: str, kind: str) -> Response:
    return Response(data, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{name}"'})


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
Margin = Annotated[float, Query(ge=0, le=100)]


@app.get("/v1/reports/{key}")
def report(key: str, period: Period = "", margin: Margin = 30, parts: Parts = "*"):
    return made(key, period, margin, parts)


@app.get("/v1/reports/{key}/csv")
def report_csv(key: str, period: Period = "", margin: Margin = 30, parts: Parts = "*"):
    r = made(key, period, margin, parts)
    return file(R.to_csv(r).encode("utf-8-sig"), f"{key}_{r['period']}.csv", "text/csv; charset=utf-8")


@app.get("/v1/reports/{key}/xlsx")
def report_xlsx(key: str, period: Period = "", margin: Margin = 30, parts: Parts = "*"):
    """key "all" (one file with every report), or one of the groups books, bank, tax"""
    keys = [k for k, x in R.REPORTS.items() if key in ("all", x[0], k) and (parts == "*" or k in FOR_A_PART)]
    if not keys:
        raise HTTPException(404, "no such report")
    some = [made(k, period, margin, parts) for k in keys]
    return file(R.to_xlsx(some), f"{key}_{period or some[0]['period']}.xlsx", XLSX)


def plain_letter(text: str) -> list[str]:
    """Patram once wrote the figures one after the other, without a word for them. So the letter holds sentences only, and the program lists the figures below it."""
    whole = [s for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) >= 4]
    return ([] if len(whole) >= 2 and len(text.split()) >= 25 else ["the text is not a letter of two or more whole sentences"]) + (["the text names a sum of money"] if re.search(r"\brupees\b|\brs\b|₹|\b(lakh|crore|thousand|hundred)\b", text.lower()) else [])


@app.post("/v1/letter")
def letter(period: Period = "", parts: Parts = "*"):
    """Patram writes the sentences, without any number. The program lists the figures below them, each with its name."""
    whole(parts)
    table, profit = R.figures(vouchers(), period or L.year_of(today()), today())
    name = company().get("name") or "Our shop"
    facts = [f"{name} is a small shop that buys and sells goods.", f"{name} asks its bank for a working capital limit, to pay for goods before they are sold.", "The main figures are listed below the letter.",
             "The statements are attached. They are drafts from the books of the shop.", *([] if profit is None else [f"The shop made a {'profit' if profit >= 0 else 'loss'} in this period."])]
    no = ((r"audited(?<!not audited)|guarantee|certif", "the text promises something that the facts do not hold"), *([] if profit is not None and profit >= 0 else [(r"profit", "the facts do not speak of a profit")]))
    plain = f"{name} asks for a working capital limit, to pay for goods before they are sold. The main figures are listed below. The statements are attached. They are drafts from the books of the shop."
    try:
        s = say(patram_text(), f"Write the text of a polite letter from {name} to its bank: three to five whole sentences, in the we-form. Ask for the working capital limit, say what it is for, point to the figures listed below the letter, and say that the "
                "attached statements are drafts from the books. Do not write any number, date or sum of money. No greeting line, no signature.", facts, [name, "working capital", "draft"], forbid=no, most_words=130, fallback=plain, check=plain_letter)
        text, by = s.text, s.by
    except NotInDemo:
        text, by = plain, "engine"
    except Exception as exc:
        print("letter failed:", type(exc).__name__, flush=True)
        raise HTTPException(502, "Patram did not answer") from exc
    return {"text": text, "by": by, "figures": table}


@app.get("/v1/brief")
def brief(parts: Parts = "*"):
    """The few numbers that the phone of the shop shows."""
    whole(parts)
    v, d = vouchers(), today().isoformat()
    m = d[:7] + "-01"
    sold = lambda a: L.r2(sum(sum(x["paid"].values()) for x in v.values() if x["kind"] == "sale" and a <= x["date"] <= d))  # noqa: E731
    w = L.balance(v, d)
    return {"today": d, "sold_today": sold(d), "sold_month": sold(m), "bills_month": sum(x["kind"] == "bill" and x["date"] >= m for x in v.values()), "to_pay": w["payables"], "customers_owe": w["receivables"],
            "credit": w["gst_credit"], "on_hold": w["gst_hold"], "rates": L.RATES, "expenses": list(L.EXPENSES)}

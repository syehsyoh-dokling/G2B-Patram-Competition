"""Module "payments": may a bill from the books be paid, to which account and by when? Payments go to a SANDBOX bank only: no real money moves.

It gets the picture of the bill and the values the books hold (from the page, it calls no other module). Patram reads the bank details, the rules
in suite/payable.py compare them with the account saved for the supplier, and Patram writes the note. A photo of the supplier's passbook or cancelled
cheque can be added; Patram reads it too, and it is compared, never trusted alone. An approved bill is sent to the sandbox bank (suite/bank_client.py),
or gives a payment instruction as CSV. Automatic payment is off until a person switches it on, and only for accounts that were paid before.

One purchase can have two payments: "goods" to the supplier, and "freight" to the transport company. The second one comes from the module "freight" with the
amount that was worked out there; it goes the same way, but a person always releases it.

  ready -> approved -> paying -> paid
                              -> returned (the bank sent it back) -> confirm the account or pay again
"""
from __future__ import annotations

import csv
import io
import json
import os
import secrets
import sqlite3
import threading
import time
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, ValidationError

from suite import bank_client, haulage, payable, vendors
from suite.common import MAX_BYTES, NotInDemo, data_folder, guard, masked, most, now, patram, patram_text, to_pages, today

FOLDER = data_folder("payments")
DONE = ("approved", "paying", "paid")
AUTO = {"on": False, "bank": bank_client.WHICH, "limit": 500_000.0, "day_limit": 1_000_000.0, "two": False, "since": None}
lock = threading.RLock()
db = sqlite3.connect(FOLDER / "payments.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS payments (id INTEGER PRIMARY KEY, created TEXT, name TEXT, state TEXT, bill TEXT, bank TEXT, result TEXT, error TEXT,
  gstin TEXT, approved TEXT, approve_note TEXT, instruction TEXT, paid TEXT, reference TEXT, rejected TEXT);
CREATE TABLE IF NOT EXISTS suppliers (gstin TEXT PRIMARY KEY, name TEXT, holder TEXT, account TEXT, ifsc TEXT, size TEXT, agreed_days INTEGER, how TEXT, confirmed TEXT);
CREATE TABLE IF NOT EXISTS changes (id INTEGER PRIMARY KEY, at TEXT, gstin TEXT, old TEXT, new TEXT, how TEXT);
CREATE TABLE IF NOT EXISTS bank_log (id INTEGER PRIMARY KEY, payment INTEGER, at TEXT, bank TEXT, call TEXT, http INTEGER, trace TEXT, status TEXT, answer TEXT);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);
UPDATE payments SET state='queued' WHERE state='running';
""")
for table, column in (("payments", "transfer TEXT"), ("payments", "auto INTEGER DEFAULT 0"), ("payments", "proof TEXT"), ("payments", "proof_at TEXT"), ("suppliers", "first_paid TEXT"), ("changes", "who TEXT")):
    if column.split()[0] not in {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {column}")
db.execute("INSERT OR IGNORE INTO settings VALUES ('install', ?)", (secrets.token_hex(4),))  # part of every order number, so two installations never share one
if os.environ.get("SUITE_MODE", "demo") == "demo" or os.environ.get("SUITE_SAMPLES"):  # the samples need a supplier who was paid before; all values are invented
    db.execute("INSERT OR IGNORE INTO suppliers VALUES (?,?,?,?,?,?,?,?,?,?)", ("27ZZZFX4208G6ZD", "Konkan Supplies (SYNTHETIC)", "Konkan Supplies", "990200117284821",
                                                                            "SYNB0004208", "small", None, "sample data", "2026-11-02T10:00:00", "2026-11-04T10:00:00"))
    db.execute("INSERT OR IGNORE INTO suppliers VALUES (?,?,?,?,?,?,?,?,?,?)", (f"TRANSPORT {haulage.plain('Sagar Goods Carriers')}", "Sagar Goods Carriers (SYNTHETIC)", "Sagar Goods Carriers", "990200335510427",
                                                                            "SYNB0004208", "small", None, "sample data", "2026-11-02T10:00:00", "2026-11-05T10:00:00"))
db.commit()
wake, stop, go, new_keys = threading.Event(), threading.Event(), threading.Event(), threading.Event()


Way = Literal["local", "airwallex"]
Who = Annotated[str, Header(alias="x-by")]  # the account of the person, set by the UI server


class Bill(BaseModel):
    kind: Literal["goods", "freight"] = "goods"
    txn: str = Field("", max_length=20)
    supplier_name: str | None = Field(None, max_length=200)
    supplier_gstin: str | None = Field(None, max_length=15)
    invoice_number: str | None = Field(None, max_length=40)
    invoice_date: date | None = None
    grand_total: float | None = Field(None, gt=0, lt=1e11)
    accepted_on: date
    accepted_from: Literal["arrival", "invoice"]
    steps: dict[Literal["trucks", "invoices", "books"], str] = {}
    order: str | None = Field(None, max_length=100, description="number of its purchase order or contract")
    by_hand: bool = False  # its order asks for a person before every payment


class Account(BaseModel):
    holder: str = Field(min_length=1, max_length=120)
    account: str
    ifsc: str
    size: Literal["small", "other", "unknown"] = "unknown"
    agreed_days: int | None = Field(None, ge=1, le=365)
    how: str = Field(max_length=300)


class Words(BaseModel):
    note: str = Field("", max_length=300)
    pay: bool = False  # approve and send it to the sandbox bank at once
    bank: Way | None = None


class Send(BaseModel):
    bank: Way | None = None


class Auto(BaseModel):
    on: bool
    bank: Way = bank_client.WHICH
    limit: float = Field(gt=0, le=1e9)
    day_limit: float = Field(gt=0, le=1e9)
    two: bool | None = Field(None, description="a new account: whoever confirmed it may not release the first payment to it; empty = as it was")


def run(sql: str, args=()) -> sqlite3.Cursor:
    with lock, db:
        return db.execute(sql, args)


def one(i: int) -> dict:
    with lock:
        r = db.execute("SELECT * FROM payments WHERE id=?", (i,)).fetchone()
    if not r:
        raise HTTPException(404, "no such payment")
    return shown(r)


def shown(r) -> dict:
    r = dict(r)
    for k in ("bill", "bank", "result", "instruction", "transfer", "proof"):
        r[k] = json.loads(r[k]) if r[k] else None
    return r


def key(bill: dict) -> str:
    """Suppliers are known by their GSTIN; without one, by nothing: every such bill needs its account confirmed again. A transport company is known by its name,
    because the lorry receipt does not always show a GSTIN."""
    if payable.freight(bill):
        return f"TRANSPORT {haulage.plain(bill['supplier_name'])}"
    return (bill["supplier_gstin"] or "").upper()


def supplier(gstin: str) -> dict | None:
    with lock:
        r = db.execute("SELECT * FROM suppliers WHERE gstin=?", (gstin,)).fetchone() if gstin else None
    return dict(r) if r else None


def decide(r: dict) -> dict:
    k = key(r["bill"]) or f"payment {r['id']}"
    with lock:
        earlier = [shown(x) for x in db.execute("SELECT * FROM payments WHERE gstin=? AND id<>? AND state IN ('approved','paying','paid')", (k, r["id"]))]
        like = [] if payable.freight(r["bill"]) or not (name := payable.plain(r["bill"]["supplier_name"])) else \
            [{**b, "payment": x["id"]} for x in db.execute("SELECT id, bill FROM payments WHERE id<>? AND (id<? AND state<>'rejected' OR state IN ('approved','paying','paid')) ORDER BY id", (r["id"], r["id"]))
             if not payable.freight(b := json.loads(x["bill"])) and not (b["supplier_gstin"] and r["bill"]["supplier_gstin"]) and payable.plain(b["supplier_name"]) == name]
    return payable.decide(r["bill"], r["bank"], supplier(k), [{**e["bill"], "approved": e["approved"]} for e in earlier], today(), r["proof"], like)


def other_account(change) -> bool:
    old, new = json.loads(change["old"] or "null"), json.loads(change["new"])
    return not old or [old["account"], old["ifsc"]] != new[3:5]


def second(r: dict, by: str) -> None:
    """With the rule for two people: the first payment to an account is released by somebody else than the person who confirmed that account."""
    s = supplier(r["gstin"]) if auto()["two"] else None
    if s and not s["first_paid"]:
        with lock:
            c = next((x for x in db.execute("SELECT * FROM changes WHERE gstin=? ORDER BY id DESC", (r["gstin"],)) if other_account(x)), None)  # new days or a new size are no new account
        if c and (c["who"] or "") == by:
            raise HTTPException(409, "You confirmed this new account yourself. Another person has to release the first payment to it")


def work(r: dict) -> None:
    if not r["bank"] and payable.freight(r["bill"]):  # a lorry receipt is no bill: the account comes from a person
        r["bank"] = {"state": "none", "account": None, "ifsc": None, "holder": None}
        run("UPDATE payments SET bank=? WHERE id=?", (json.dumps(r["bank"]), r["id"]))
    if not r["bank"]:
        try:
            read, page = patram(), FOLDER / f"{r['id']:06d}.jpg"
            r["bank"] = payable.bank([read(page, p, 200) for p in payable.PROMPTS])
        except NotInDemo:  # the demo knows the samples only; a person can still give the account
            r["bank"] = {"state": "doubt", "account": None, "ifsc": None, "holder": None}
        run("UPDATE payments SET bank=? WHERE id=?", (json.dumps(r["bank"]), r["id"]))
    if r["proof_at"] and not r["proof"]:
        try:
            read, src = patram(), FOLDER / f"{r['id']:06d}_proof.jpg"
            two = (src, payable.larger(src, FOLDER / f"{r['id']:06d}_proof_large.jpg"))
            r["proof"] = payable.bank([read(p, q, 200) for p, q in zip(two, payable.PROOF_PROMPTS)])
        except NotInDemo:
            r["proof"] = {"state": "doubt", "account": None, "ifsc": None, "holder": None}
        run("UPDATE payments SET proof=? WHERE id=?", (json.dumps(r["proof"]), r["id"]))
    d = decide(r)
    try:
        said, facts = payable.note(patram_text(), r["bill"], d)
        d["note"] = {"text": said.text, "by": said.by, "facts": facts}
    except NotInDemo:
        facts, _ = payable.facts(r["bill"], d)
        d["note"] = {"text": " ".join(facts), "by": "engine", "facts": facts}
    if r["proof"]:
        d["proof"] = payable.compare(r["proof"], r["bank"].get("read") or r["bank"], supplier(r["gstin"]))
    with lock:  # judged again at this moment, because writing the note took a while
        fresh = decide(r)
        why = ["The papers changed while they were read."] if fresh["outcome"] != d["outcome"] else ["The bank returned this payment before."] if r["transfer"] else \
            ["This payment was prepared before automatic payment was switched on."] if r["created"] < auto().get("from", "") else \
            payable.not_automatic(r["bill"], r["bank"], supplier(r["gstin"]), fresh, auto(), spent())
        d["not_automatic"] = why
        if run("UPDATE payments SET state='ready', result=? WHERE id=? AND state='running'", (json.dumps(d, ensure_ascii=False), r["id"])).rowcount and not why:
            run("UPDATE payments SET state='approved', auto=1, approved=?, approve_note='', instruction=? WHERE id=?", (stamp(), json.dumps(order(r["bill"], fresh)), r["id"]))
            start(r["id"], auto()["bank"])


def stamp() -> str:
    return f"{today()}T{now()[11:]}"


def auto() -> dict:
    with lock:
        r = db.execute("SELECT value FROM settings WHERE name='auto'").fetchone()
    return {**AUTO, **(json.loads(r["value"]) if r else {})}


def spent() -> float:
    with lock:
        return sum(json.loads(r["bill"])["grand_total"] for r in db.execute("SELECT bill FROM payments WHERE auto=1 AND state IN ('approved','paying','paid') AND approved LIKE ?", (f"{today()}%",)))


def order(b: dict, d: dict) -> dict:
    return {"pay_to": d["account"]["holder"], "account_number": d["account"]["account"], "ifsc": d["account"]["ifsc"], "amount": f"{b['grand_total']:.2f}",
            "currency": "INR", "invoice_number": b["invoice_number"] or "", "supplier_gstin": b["supplier_gstin"] or "", "last_day_to_pay": d["due"] or "", **({"for": "transport"} if payable.freight(b) else {})}


def usable(way: str | None) -> str:
    way = way or bank_client.WHICH
    if way not in bank_client.ways():
        raise HTTPException(409, "this bank is not set up: its sandbox keys are missing")
    return way


def start(i: int, way: str) -> None:
    """The number of the order is saved before anything is sent. Whatever happens after that, the same number is asked for again: money moves once."""
    with lock:
        r = one(i)
        n = (r["transfer"] or {}).get("attempt", 0) + 1
        me = db.execute("SELECT value FROM settings WHERE name='install'").fetchone()["value"]
        t = {"request_id": f"g2b-{me}-{i}-{n}", "attempt": n, "id": None, "status": "NEW", "bank": bank_client.NAMES[way], "way": way, "why": None}
        if bank_client.branch(r["instruction"]["ifsc"], way) != r["instruction"]["ifsc"]:
            t["ifsc_used"] = bank_client.branch(r["instruction"]["ifsc"], way)
        run("UPDATE payments SET state='paying', transfer=? WHERE id=?", (json.dumps(t), i))
    go.set()


def keep(i: int, way: str):
    """The log of what the bank answered, word for word, except who owns the sandbox account. The same answer twice in a row is kept once."""
    def record(call: str, http: int, trace: str | None, answer) -> None:
        text = json.dumps(answer, ensure_ascii=False)
        status = answer.get("status") or answer.get("code") if isinstance(answer, dict) else None
        with lock:
            last = db.execute("SELECT http, status FROM bank_log WHERE payment=? AND call=? ORDER BY id DESC LIMIT 1", (i, call)).fetchone()
            if not last or (last["http"], last["status"]) != (http, status):
                run("INSERT INTO bank_log (payment, at, bank, call, http, trace, status, answer) VALUES (?,?,?,?,?,?,?,?)", (i, now(), bank_client.NAMES[way], call, http, trace, status, text))
    return record


def settle(r: dict, bank: bank_client.Bank) -> None:
    """One look at one payment on its way."""
    t = r["transfer"]
    bank.record = keep(r["id"], bank.way)
    save = lambda state="paying", **kw: run("UPDATE payments SET state=?, transfer=? WHERE id=? AND state='paying'", (state, json.dumps({**t, **kw}), r["id"])).rowcount  # noqa: E731
    try:
        x = bank.look(t["id"]) if t["id"] else bank.send(t["request_id"], r["instruction"])
    except bank_client.Unknown as exc:
        save(why=str(exc), asked=True)
        return
    except bank_client.Refused as exc:
        if t["id"] or t.get("asked") and isinstance(exc, bank_client.NoEntry):  # the bank has this order, or may have it: wrong or missing keys say nothing about it
            save(why=str(exc))
            return
        save("returned", status="REFUSED", why=str(exc))
        return
    t.update(id=x["id"], status=x["status"], why=None)
    account = (r["instruction"]["account_number"], r["instruction"]["ifsc"], r["gstin"])
    if x["status"] == "PAID":
        with lock:
            if save("paid"):
                run("UPDATE payments SET paid=?, reference=? WHERE id=?", (stamp(), x.get("short_reference_id") or x["id"], r["id"]))
                run("UPDATE suppliers SET first_paid=COALESCE(first_paid, ?) WHERE account=? AND ifsc=? AND gstin=?", (stamp(), *account))
    elif x["status"] in ("FAILED", "CANCELLED"):
        save("returned", why=x.get("failure_reason") or "the bank gave no reason")
        run("UPDATE suppliers SET first_paid=NULL WHERE account=? AND ifsc=? AND gstin=?", account)
    else:
        save()
        try:
            bank.push(x)
        except bank_client.Unknown:
            pass


def pay_loop() -> None:
    banks, later = {}, {}
    while not stop.is_set():
        with lock:
            rows = [shown(r) for r in db.execute("SELECT * FROM payments WHERE state='paying' ORDER BY id")]
        if new_keys.is_set():  # the next order logs in again
            new_keys.clear()
            banks = {}
        for r in rows:
            way = r["transfer"].get("way") or next(k for k, v in bank_client.NAMES.items() if v == r["transfer"]["bank"])
            if time.time() < later.get(r["transfer"]["request_id"], 0):
                continue
            later[r["transfer"]["request_id"]] = time.time() + bank_client.PAUSE[way]
            try:
                banks[way] = banks.get(way) or bank_client.Bank(way=way)
                settle(r, banks[way])
            except Exception as exc:  # stays on its way under the same number; nothing is sent twice
                print("bank:", type(exc).__name__, flush=True)
        go.wait(bank_client.PAUSE["local"] if rows else 5)
        go.clear()


def loop() -> None:
    while not stop.is_set():
        with lock:
            r = db.execute("SELECT * FROM payments WHERE state='queued' ORDER BY id LIMIT 1").fetchone()
            if r:
                run("UPDATE payments SET state='running', error=NULL WHERE id=?", (r["id"],))
        if not r:
            wake.wait(1)
            wake.clear()
            continue
        try:
            work(shown(r))
        except Exception as exc:  # the text of an error may hold an address, so only its type is kept
            print("payments failed:", type(exc).__name__, flush=True)
            run("UPDATE payments SET state='failed', error='Patram did not answer' WHERE id=?", (r["id"],))


@asynccontextmanager
async def life(_):
    threading.Thread(target=loop, daemon=True).start()
    threading.Thread(target=pay_loop, daemon=True).start()
    yield
    stop.set()
    wake.set()
    go.set()


app = guard(FastAPI(title="Payments: approval, and transfer in a sandbox", lifespan=life, docs_url=None, redoc_url=None))


@app.get("/health")
def health():
    return {"module": "payments", "ok": True}


@app.post("/v1/records", status_code=202)
def create(files: list[UploadFile], bill: Annotated[str, Form()], txn: Annotated[str, Form(max_length=20)] = ""):
    """files: the picture of the bill. bill: JSON with the values from the books, the day of acceptance and how the earlier steps ended."""
    try:
        b = Bill.model_validate_json(bill)
    except ValidationError as exc:
        raise HTTPException(422, "the values of the bill are not complete") from exc
    if b.accepted_on > today():
        raise HTTPException(422, "the day of acceptance is in the future")
    if b.kind == "freight" and not (b.txn and b.supplier_name and b.invoice_number and b.grand_total):
        raise HTTPException(422, "the payment of a transport needs its trip, the company, the lorry receipt and the amount")
    data = files[0].file.read(MAX_BYTES + 1)
    if len(files) != 1 or len(data) > MAX_BYTES:
        raise HTTPException(413, "one picture of at most 20 MB")
    page, v = to_pages([(files[0].filename or "bill", data)])[0], b.model_dump(mode="json")
    v["supplier_gstin"] = (v["supplier_gstin"] or "").strip().upper() or None
    v["txn"] = b.txn if b.kind == "freight" else txn
    with lock:
        if b.kind == "freight":  # one trip, one payment for its transport
            for r in db.execute("SELECT * FROM payments WHERE gstin=? AND state<>'rejected'", (key(v),)):
                if json.loads(r["bill"]).get("txn") == b.txn:
                    return shown(r)
        elif txn and (r := next((r for r in db.execute("SELECT * FROM payments WHERE state<>'rejected'") if (x := json.loads(r["bill"])).get("txn") == txn and not payable.freight(x)), None)):
            raise HTTPException(409, f"this purchase has a payment for its goods already: payment {r['id']}")
        i = run("INSERT INTO payments (created, name, state, bill) VALUES (?,?,'new',?)", (stamp(), f"{v['supplier_name'] or 'Supplier'}, {v['invoice_number'] or 'no number'}"[:120], json.dumps(v))).lastrowid
        (FOLDER / f"{i:06d}.jpg").write_bytes(page)
        run("UPDATE payments SET state='queued', gstin=? WHERE id=?", (key(v) or f"payment {i}", i))
    wake.set()
    return one(i)


@app.get("/v1/records")
def index(limit: int = 200):
    with lock:
        return [shown(r) for r in db.execute("SELECT * FROM payments ORDER BY id DESC LIMIT ?", (most(limit),))]


@app.get("/v1/money")
def money():
    """Every payment, in short: for the journal and the reports, which need all of them and not only the newest."""
    with lock:
        got = [dict(r) for r in db.execute("""SELECT id, created, state, bill, paid, reference, rejected, transfer IS NOT NULL AS transfer, json_extract(result, '$.due') AS due,
                                              json_extract(result, '$.why[0]') AS why FROM payments ORDER BY id DESC""")]
    return [{"result": {"due": r.pop("due")}, **r, "bill": json.loads(r["bill"]), "transfer": bool(r["transfer"])} for r in got]


@app.get("/v1/records/{i}")
def record(i: int):
    r = one(i)
    s = supplier(r["gstin"])
    return {**r, "supplier": s, "pages": 2 if r["proof_at"] else 1, "sandbox": bank_client.NAMES[bank_client.WHICH], "banks": banks()}


def banks() -> dict:
    """The banks to choose from, the usual one first."""
    ways = bank_client.ways()
    return {w: bank_client.NAMES[w] for w in sorted(ways, key=lambda w: w != bank_client.WHICH)}


@app.get("/v1/records/{i}/bank-log")
def bank_log(i: int):
    """What the bank answered to this payment, in order."""
    one(i)
    with lock:
        return [{**dict(r), "answer": json.loads(r["answer"])} for r in db.execute("SELECT * FROM bank_log WHERE payment=? ORDER BY id", (i,))]


@app.get("/v1/records/{i}/pages/1")
def page(i: int):
    one(i)
    return FileResponse(FOLDER / f"{i:06d}.jpg", media_type="image/jpeg")


@app.get("/v1/records/{i}/pages/2")
def proof_page(i: int):
    if not one(i)["proof_at"]:
        raise HTTPException(404, "no passbook or cheque was added")
    return FileResponse(FOLDER / f"{i:06d}_proof.jpg", media_type="image/jpeg")


@app.post("/v1/records/{i}/proof")
def proof(i: int, files: list[UploadFile]):
    """A photo of the supplier's passbook or cancelled cheque. Patram reads it, and it is compared with the bill and the saved account."""
    data = files[0].file.read(MAX_BYTES + 1)
    if len(files) != 1 or len(data) > MAX_BYTES:
        raise HTTPException(413, "one picture of at most 20 MB")
    page = to_pages([(files[0].filename or "passbook", data)])[0]
    with lock:
        if one(i)["state"] not in ("ready", "returned"):
            raise HTTPException(409, "this payment is not open")
        (FOLDER / f"{i:06d}_proof.jpg").write_bytes(page)
        run("UPDATE payments SET state='queued', proof=NULL, proof_at=? WHERE id=?", (now(), i))
    wake.set()
    return one(i)


# ---------------------------------------------------------------- the keys of the sandbox bank
class BankKeys(BaseModel):
    client_id: str = Field("", max_length=200, pattern=r"^[!-~]*$")
    api_key: str = Field("", max_length=500, pattern=r"^[!-~]*$", description="empty = keep the saved one, if the client ID stays the same")
    address: Literal["https://api.sandbox.airwallex.com", "https://api-demo.airwallex.com"] = bank_client.AIRWALLEX


@app.get("/v1/bank")
def bank_keys():
    """Which sandbox can be used, and that its keys are there. Never the keys."""
    on, own = "airwallex" in bank_client.ways(), bank_client.saved()
    return {"ready": on, "usual": bank_client.WHICH, "banks": banks(), "address": bank_client.address(), "addresses": list(bank_client.SANDBOXES), "client_id": masked(bank_client.secret("AIRWALLEX_CLIENT_ID")) if on else "",
            "api_key": masked(bank_client.secret("AIRWALLEX_API_KEY")) if on else "", "kept": "here" if own and own.exists() else "at the start" if on else ""}


@app.post("/v1/bank")
def set_bank_keys(k: BankKeys):
    """Tested with a login at the sandbox before they are kept. No payment is made."""
    old = (bank_client.secret("AIRWALLEX_CLIENT_ID"), bank_client.secret("AIRWALLEX_API_KEY")) if "airwallex" in bank_client.ways() else ("", "")
    who = k.client_id or old[0]
    key = k.api_key or (old[1] if who == old[0] else "")
    if not who or not key:
        raise HTTPException(422, "The client ID and the API key belong together: write both")
    try:
        with httpx.Client(timeout=20) as http:
            r = http.post(k.address + "/api/v1/authentication/login", headers={"x-client-id": who, "x-api-key": key})
    except httpx.HTTPError as exc:
        raise HTTPException(422, "The sandbox does not answer") from exc
    if r.status_code not in (200, 201):
        raise HTTPException(422, "The sandbox did not accept these keys. Nothing was changed")
    bank_client.save(who, key, k.address)
    new_keys.set()
    return bank_keys()


@app.post("/v1/bank/remove")
def forget_bank_keys():
    """Only the keys written here. Those of the start command count again, if there are any."""
    if p := bank_client.saved():
        p.unlink(missing_ok=True)
    new_keys.set()
    return bank_keys()


@app.get("/v1/auto")
def auto_rule():
    return {**auto(), "spent_today": spent(), "banks": banks()}


@app.post("/v1/auto")
def set_auto(a: Auto):
    """A person's standing approval, with a limit for one bill and one day. It counts for bills that come after it."""
    usable(a.bank)
    old = auto()
    run("INSERT OR REPLACE INTO settings VALUES ('auto', ?)", (json.dumps({**a.model_dump(), "two": old["two"] if a.two is None else a.two, "since": now(), "from": old.get("from", "") if old["on"] else stamp()}),))
    return auto_rule()


@app.post("/v1/records/{i}/account")
def confirm(i: int, a: Account, by: Who = ""):
    """A person has checked the account of the supplier. It is saved for the next bills, and this bill is judged again."""
    with lock:
        r = one(i)
        if r["state"] not in ("ready", "returned"):
            raise HTTPException(409, "this payment is not open")
        old, was = supplier(r["gstin"]), r["bank"]
        account, ifsc = save_account(r["gstin"], r["bill"]["supplier_name"], a, by)
        if was.get("state") == "sure" and was.get("by") != "person" and (was["account"], was["ifsc"]) != (account, ifsc) and (not old or (old["account"], old["ifsc"]) != (account, ifsc)):
            run("UPDATE payments SET state='queued' WHERE id=?", (i,))  # the bill clearly asks for another account: held, until the saved one is confirmed once more
            wake.set()
            return one(i)
        bank = {**r["bank"], "state": "sure", "account": account, "ifsc": ifsc, "holder": a.holder.strip()}  # the person's word replaces the reading
        run("UPDATE payments SET state='queued', bank=? WHERE id=?", (json.dumps({**bank, "read": r["bank"].get("read") or r["bank"], "by": "person"}), i))
    wake.set()
    return one(i)


def save_account(gstin: str, name: str, a: Account, by: str = "") -> tuple[str, str]:
    """The one place where the account of a vendor is written. Every change is kept, with the old account and the words of the person."""
    account, ifsc = a.account.replace(" ", ""), a.ifsc.replace(" ", "").upper()
    if not payable.ACCOUNT.fullmatch(account):
        raise HTTPException(422, "an account number has 9 to 18 digits")
    if not payable.IFSC.fullmatch(ifsc):
        raise HTTPException(422, "an IFSC has 11 characters: 4 letters, a zero and 6 more")
    if len(a.how.strip()) < 3:
        raise HTTPException(422, "write how you checked the account")
    with lock:
        old = supplier(gstin)
        new = (gstin, name, a.holder.strip(), account, ifsc, a.size, a.agreed_days, a.how.strip(), now(),
               old["first_paid"] if old and (old["account"], old["ifsc"]) == (account, ifsc) else None)  # another account is a new account
        run("INSERT OR REPLACE INTO suppliers VALUES (?,?,?,?,?,?,?,?,?,?)", new)
        run("INSERT INTO changes (at, gstin, old, new, how, who) VALUES (?,?,?,?,?,?)", (now(), gstin, json.dumps(old), json.dumps(new), a.how.strip(), by))
    return account, ifsc


vendors.routes(app, db, lock, FOLDER, supplier, save_account, Account)


@app.post("/v1/records/{i}/approve")
def approve(i: int, w: Words, by: Who = ""):
    """Judged again at this moment: another bill may have been approved, or the saved account changed, since the page was opened."""
    with lock:
        r = one(i)
        if r["state"] != "ready":
            raise HTTPException(409, "this payment is not open")
        second(r, by)
        d = decide(r)
        if d["blocked"]:
            raise HTTPException(409, d["why"][0])
        if d["need"] or not d["account"]:
            raise HTTPException(409, "confirm the account of the supplier first")
        if d["outcome"] != "READY" and len(w.note.strip()) < 3:
            raise HTTPException(422, "write a short reason first")
        way = usable(w.bank) if w.pay else ""
        run("UPDATE payments SET state='approved', auto=0, approved=?, approve_note=?, instruction=? WHERE id=?", (stamp(), w.note.strip(), json.dumps(order(r["bill"], d)), i))
        if w.pay:
            start(i, way)
    return one(i)


@app.post("/v1/records/{i}/pay")
def pay(i: int, s: Send | None = None, by: Who = ""):
    """Send an approved payment to the sandbox bank, or try again one that the bank returned."""
    with lock:
        r = one(i)
        if r["state"] not in ("approved", "returned"):
            raise HTTPException(409, "not approved, or on its way already")
        second(r, by)
        d = decide(r)
        if d["blocked"] or d["need"] or not d["account"]:
            raise HTTPException(409, (d["why"] or ["confirm the account of the supplier first"])[0])
        if (d["account"]["account"], d["account"]["ifsc"]) != (r["instruction"]["account_number"], r["instruction"]["ifsc"]):
            raise HTTPException(409, "the saved account changed after the approval; refuse this payment and prepare it again")
        start(i, usable(s and s.bank))
    return one(i)


@app.get("/v1/records/{i}/instruction.csv")
def instruction(i: int):
    r = one(i)
    if r["state"] not in DONE:
        raise HTTPException(409, "not approved yet")
    safe = lambda k, v: "'" + v if k in ("pay_to", "invoice_number") and v[:1] in "=+-@\t\r" and v else v  # noqa: E731  (a spreadsheet must not run a name)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(r["instruction"])
    w.writerow([safe(k, str(v)) for k, v in r["instruction"].items()])
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="payment_{i}.csv"'})


@app.post("/v1/records/{i}/paid")
def paid(i: int, w: Words, by: Who = ""):
    """A person has paid at the bank. note: the reference of the bank (UTR)."""
    if len(w.note.strip()) < 3:
        raise HTTPException(422, "write the reference of the bank")
    second(one(i), by)
    if not run("UPDATE payments SET state='paid', paid=?, reference=? WHERE id=? AND state='approved'", (stamp(), w.note.strip(), i)).rowcount:
        one(i)
        raise HTTPException(409, "not approved yet")
    return one(i)


@app.post("/v1/records/{i}/reject")
def reject(i: int, w: Words):
    if len(w.note.strip()) < 3:
        raise HTTPException(422, "write a short reason first")
    if not run("UPDATE payments SET state='rejected', rejected=? WHERE id=? AND state IN ('ready','approved','returned','failed')", (w.note.strip(), i)).rowcount:
        one(i)
        raise HTTPException(409, "this payment is closed")
    return one(i)


@app.post("/v1/records/{i}/retry")
def retry(i: int):
    if not run("UPDATE payments SET state='queued' WHERE id=? AND state='failed'", (i,)).rowcount:
        one(i)
        raise HTTPException(409, "only a failed record can be tried again")
    wake.set()
    return one(i)

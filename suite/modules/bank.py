"""A sandbox bank for the step "Pay". It stands outside the application, like a real bank would. NO REAL MONEY: balances and transfers are numbers in a file.

It speaks the few calls of the Airwallex sandbox that suite/bank_client.py uses, so the same client works with this bank (offline, for the demo and
the tests) and with the sandbox of Airwallex. An account number that ends in 0000 does not exist here: its transfer fails and the money comes back.
"""
from __future__ import annotations

import hmac
import os
import secrets
import sqlite3
import threading

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from suite.common import data_folder, now

KEY, SESSION = os.environ.get("SUITE_TOKEN") or "sandbox", secrets.token_hex(24)
NEXT = {"SCHEDULED": ("PROCESSING", "CANCELLED"), "PROCESSING": ("SENT", "FAILED"), "SENT": ("PAID", "FAILED")}
START = 5_000_000.00
lock = threading.RLock()
db = sqlite3.connect(data_folder("bank") / "bank.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.execute("""CREATE TABLE IF NOT EXISTS transfers (n INTEGER PRIMARY KEY, id TEXT UNIQUE, request_id TEXT UNIQUE, created TEXT, name TEXT, account TEXT, ifsc TEXT,
  paise INTEGER, reference TEXT, status TEXT, utr TEXT, failure TEXT)""")
db.commit()
app = FastAPI(title="Sandbox bank: no real money", docs_url=None, redoc_url=None)


@app.middleware("http")
async def check(request: Request, call_next):
    open_ = request.url.path in ("/health", "/api/v1/authentication/login")
    if not open_ and not hmac.compare_digest(request.headers.get("authorization", "").encode(), f"Bearer {SESSION}".encode()):
        return JSONResponse({"code": "credentials_invalid"}, 401)
    return await call_next(request)


class Bank(BaseModel):
    account_name: str = Field(min_length=2, max_length=200)
    account_number: str = Field(pattern=r"^\d{6,20}$")
    account_routing_type1: str = Field(pattern="^bank_code$")
    account_routing_value1: str = Field(pattern=r"^[A-Z]{4}0[A-Z0-9]{6}$")
    account_currency: str = Field(pattern="^INR$")
    bank_country_code: str = Field(pattern="^IN$")


class Beneficiary(BaseModel):
    bank_details: Bank


class Transfer(BaseModel):
    request_id: str = Field(min_length=8, max_length=80)
    beneficiary: Beneficiary
    transfer_amount: str = Field(pattern=r"^\d{1,11}\.\d{2}$")
    transfer_currency: str = Field(pattern="^INR$")
    transfer_method: str = Field(pattern="^LOCAL$")
    reference: str = Field(min_length=1, max_length=140)
    reason: str


class Step(BaseModel):
    next_status: str


def shown(r) -> dict:
    return {"id": r["id"], "request_id": r["request_id"], "status": r["status"], "short_reference_id": r["utr"], "transfer_amount": r["paise"] / 100, "transfer_currency": "INR",
            "failure_reason": r["failure"]}


def find(i: str):
    r = db.execute("SELECT * FROM transfers WHERE id=?", (i,)).fetchone()
    if not r:
        raise HTTPException(404, "not_found")
    return r


@app.get("/health")
def health():
    return {"module": "bank", "ok": True}


@app.post("/api/v1/authentication/login", status_code=201)
def login(x_client_id: str = Header(), x_api_key: str = Header()):
    if not hmac.compare_digest(x_api_key.encode(), KEY.encode()):
        raise HTTPException(401, "credentials_invalid")
    return {"token": SESSION, "expires_at": "2099-01-01T00:00:00+0000"}


@app.post("/api/v1/transfers/create", status_code=201)
def create(t: Transfer):
    b, paise = t.beneficiary.bank_details, int(t.transfer_amount.replace(".", ""))
    with lock, db:
        if db.execute("SELECT 1 FROM transfers WHERE request_id=?", (t.request_id,)).fetchone():
            return JSONResponse({"code": "request_id_duplicate"}, 400)  # the same order twice moves money once
        spent = db.execute("SELECT COALESCE(SUM(paise),0) FROM transfers WHERE status NOT IN ('FAILED','CANCELLED')").fetchone()[0]
        if not paise or spent + paise > START * 100:
            return JSONResponse({"code": "insufficient_funds"}, 400)
        i = secrets.token_hex(8)
        n = db.execute("INSERT INTO transfers (id, request_id, created, name, account, ifsc, paise, reference, status) VALUES (?,?,?,?,?,?,?,?,'PROCESSING')",
                       (i, t.request_id, now(), b.account_name, b.account_number, b.account_routing_value1, paise, t.reference)).lastrowid
        db.execute("UPDATE transfers SET utr=? WHERE n=?", (f"SANDBOX{n:09d}", n))
        return shown(find(i))


@app.get("/api/v1/transfers")
def index(request_id: str):
    with lock:
        return {"items": [shown(r) for r in db.execute("SELECT * FROM transfers WHERE request_id=?", (request_id,))], "has_more": False}


@app.get("/api/v1/transfers/{i}")
def one(i: str):
    with lock:
        return shown(find(i))


@app.post("/api/v1/simulation/transfers/{i}/transition")
def step(i: str, s: Step):
    with lock, db:
        r = find(i)
        if s.next_status not in NEXT.get(r["status"], ()):
            return JSONResponse({"code": "invalid_status_transition"}, 400)
        gone = s.next_status == "PAID" and r["account"].endswith("0000")
        db.execute("UPDATE transfers SET status=?, failure=? WHERE id=?", ("FAILED" if gone else s.next_status, "This account does not exist" if gone else None, i))
        return shown(find(i))

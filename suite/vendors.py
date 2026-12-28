"""Vendors: whom the company buys from (goods) and who drives for it (transport). Part of the module "payments", because the bank account of a vendor is kept there.

A person enters the vendor before the first truck comes: name, GSTIN, email addresses, and a photo of the passbook or a cancelled cheque. Patram reads the photo twice;
a person compares and saves the account with a word on how it was checked. Only then a bill of this vendor finds an account to be compared with.
Contracts and price memos of a vendor go to the archive (module "library"), into the folder of this vendor; the page joins both.

A vendor is known by its GSTIN, as on its bills; a transport company by its name, because a lorry receipt does not always show a GSTIN.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from suite import haulage, payable
from suite.archive import GSTIN
from suite.common import MAX_BYTES, NotInDemo, now, patram, to_pages

KINDS = {"goods": "Supplier of goods", "transport": "Transport company"}
MAIL = re.compile(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+")
NOTHING = {"state": "doubt", "account": None, "ifsc": None, "holder": None}


class Vendor(BaseModel):
    kind: Literal["goods", "transport"] = "goods"
    name: str = Field(min_length=2, max_length=200, pattern=r"^[^\r\n]*$")
    gstin: str = Field("", max_length=20)
    contact: str = Field("", max_length=120)
    phone: str = Field("", max_length=40)
    emails: list[str] = Field([], max_length=10)
    note: str = Field("", max_length=500)


def clean(v: Vendor) -> dict:
    """-> the values as they are kept, with the key that bills are matched by"""
    gstin, mails = re.sub(r"\s", "", v.gstin).upper(), list(dict.fromkeys(m.strip().lower() for m in v.emails if m.strip()))
    if gstin and not GSTIN.fullmatch(gstin) or v.kind == "goods" and not gstin:
        raise HTTPException(422, "a GSTIN has 15 characters, for example 27ABCDE1234F1Z5. The bills of a supplier are recognised by it")
    if bad := next((m for m in mails if not MAIL.fullmatch(m)), None):
        raise HTTPException(422, f"this is not an email address: {bad[:80]}")
    name = " ".join(v.name.split())
    if v.kind == "transport" and not haulage.plain(name):
        raise HTTPException(422, "write the name as it stands on the lorry receipts")
    return {"kind": v.kind, "key": gstin if v.kind == "goods" else f"TRANSPORT {haulage.plain(name)}", "name": name, "gstin": gstin or None, "contact": v.contact.strip(), "phone": v.phone.strip(), "emails": json.dumps(mails), "note": v.note.strip()}


def fits(holder: str | None, name: str) -> bool:
    """Does the account belong to this company, as far as the names tell?"""
    a, b = payable.plain(holder), payable.plain(name)
    return bool(a) and a == b  # "Shree Traders" is not "Jai Shree Traders Pune"


def routes(app, db: sqlite3.Connection, lock: threading.RLock, folder: Path, supplier, save_account, account_model) -> None:
    """supplier(key) -> the saved account. save_account(key, name, Account) checks and saves it."""
    with lock:
        db.executescript("""CREATE TABLE IF NOT EXISTS vendors (id INTEGER PRIMARY KEY, kind TEXT, key TEXT UNIQUE, name TEXT, gstin TEXT, contact TEXT, phone TEXT, emails TEXT, note TEXT, created TEXT, changed TEXT,
          proof TEXT, proof_state TEXT, proof_at TEXT);
          UPDATE vendors SET proof_state='failed' WHERE proof_state='reading';""")
    reader = ThreadPoolExecutor(1, thread_name_prefix="passbook")

    def rows(sql: str, args=()) -> list[dict]:
        with lock:
            return [dict(r) for r in db.execute(sql, args)]

    def run(sql: str, args=()) -> sqlite3.Cursor:
        with lock, db:
            return db.execute(sql, args)

    def photo(i: int) -> Path:
        return folder / f"vendor_{i:06d}.jpg"

    def shown(v: dict) -> dict:
        paid = rows("SELECT state, bill FROM payments WHERE gstin=?", (v["key"],))
        done = [json.loads(p["bill"])["grand_total"] or 0 for p in paid if p["state"] == "paid"]
        proof = json.loads(v["proof"]) if v["proof"] else None
        return {**{k: x for k, x in v.items() if k != "key"}, "emails": json.loads(v["emails"] or "[]"), "proof": proof, "account": supplier(v["key"]), "bills": len(paid), "paid": len(done), "paid_sum": round(sum(done), 2),
                "other_name": bool(proof and proof["holder"] and not fits(proof["holder"], v["name"]))}

    def one(i: int) -> dict:
        r = rows("SELECT * FROM vendors WHERE id=?", (i,))
        if not r:
            raise HTTPException(404, "no such vendor")
        return r[0]

    def look(i: int, at: str) -> None:
        try:
            read, src = patram(), photo(i)
            two = (src, payable.larger(src, folder / f"vendor_{i:06d}_large.jpg"))
            got, state = payable.bank([read(p, q, 200) for p, q in zip(two, payable.PROOF_PROMPTS)]), "read"
        except NotInDemo:
            got, state = NOTHING, "demo"
        except Exception as exc:  # the text of an error may hold an address, so only its type is kept
            print("passbook failed:", type(exc).__name__, flush=True)
            got, state = NOTHING, "failed"
        run("UPDATE vendors SET proof=?, proof_state=? WHERE id=? AND proof_at=?", (json.dumps(got), state, i, at))  # a newer photo has its own reading

    @app.get("/v1/vendors")
    def vendors():
        """Those a person entered, and those whose account was saved while a bill was paid."""
        mine = rows("SELECT * FROM vendors ORDER BY name COLLATE NOCASE")
        have = {v["key"] for v in mine}
        met = [{"key": s["gstin"], "name": s["name"], "kind": "transport" if s["gstin"].startswith("TRANSPORT ") else "goods"} for s in rows("SELECT gstin, name FROM suppliers ORDER BY name") if s["gstin"] not in have and not s["gstin"].startswith("payment ")]
        return {"vendors": [shown(v) for v in mine], "met": [{"name": m["name"], "kind": m["kind"], "gstin": None if m["kind"] == "transport" else m["key"]} for m in met], "kinds": KINDS}

    @app.get("/v1/vendors/{i}")
    def vendor(i: int):
        return shown(one(i))

    @app.post("/v1/vendors", status_code=201)
    def add(v: Vendor):
        c = clean(v)
        if rows("SELECT 1 FROM vendors WHERE key=?", (c["key"],)):
            raise HTTPException(409, "this vendor is on the list already")
        i = run(f"INSERT INTO vendors ({', '.join(c)}, created, changed) VALUES ({', '.join('?' * (len(c) + 2))})", (*c.values(), now(), now())).lastrowid
        return shown(one(i))

    @app.post("/v1/vendors/{i}")
    def change(i: int, v: Vendor):
        """What identifies a vendor stays: its account and its paid bills hang on it."""
        old, c = one(i), clean(v)
        if (c["kind"], c["key"]) != (old["kind"], old["key"]):
            raise HTTPException(409, "the GSTIN of a supplier and the name of a transport company cannot be changed. Add a new vendor")
        run(f"UPDATE vendors SET {', '.join(f'{k}=?' for k in c)}, changed=? WHERE id=?", (*c.values(), now(), i))
        return shown(one(i))

    @app.post("/v1/vendors/{i}/remove")
    def remove(i: int):
        """From the list only. The saved account stays, because bills that were paid point to it."""
        one(i)
        run("DELETE FROM vendors WHERE id=?", (i,))
        for p in (photo(i), folder / f"vendor_{i:06d}_large.jpg"):
            p.unlink(missing_ok=True)
        return {"ok": True}

    @app.post("/v1/vendors/{i}/passbook", status_code=202)
    def passbook(i: int, files: list[UploadFile]):
        """A photo of the passbook or a cancelled cheque. It changes no account; it only fills the form that a person has to confirm."""
        one(i)
        data = files[0].file.read(MAX_BYTES + 1)
        if len(files) != 1 or len(data) > MAX_BYTES:
            raise HTTPException(413, "one picture of at most 20 MB")
        page, at = to_pages([(files[0].filename or "passbook", data)])[0], now()
        with lock:
            photo(i).write_bytes(page)
            run("UPDATE vendors SET proof=NULL, proof_state='reading', proof_at=? WHERE id=?", (at, i))
        reader.submit(look, i, at)
        return shown(one(i))

    @app.get("/v1/vendors/{i}/passbook")
    def passbook_page(i: int):
        if not one(i)["proof_at"]:
            raise HTTPException(404, "no passbook or cheque was added")
        return FileResponse(photo(i), media_type="image/jpeg")

    def account(i: int, a, by: Annotated[str, Header(alias="x-by")] = ""):
        """A person has compared the account and saves it. From now on every bill of this vendor is compared with it."""
        v = one(i)
        save_account(v["key"], v["name"], a, by)
        return shown(one(i))

    account.__annotations__["a"] = account_model
    app.post("/v1/vendors/{i}/account")(account)

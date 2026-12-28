"""Send every scenario through the running application, the way a company would: papers by email and from the phone app, a person who allows,
refuses or types a value, the bank, the reports. What must happen was written down in make.py before; the difference is reported.

  python suite/scenarios/play.py                 the demo with saved answers, without a key; afterwards the application stays open for a look or a video
  python suite/scenarios/play.py --close         the same, and close it at the end
  python suite/scenarios/play.py --hosted        the hosted Patram reads everything again; new answers are saved for the demo

Writes RESULTS.md and results.json. Everything is invented, the mailbox is a folder with .eml files, the bank is a sandbox. The person is played by
this program: it types what is really printed, and only where the application asks a person.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "track4")]
P, DAY, OWN = HERE / "papers", "2026-12-18", "24ZZZFJ9904E4ZQ"
PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
SOURCES = None
done = lambda r: r["state"] in ("ready", "failed")  # noqa: E731


class App:
    def __init__(self, url: str):
        self.url, self.http = url, httpx.Client(base_url=url, timeout=300, headers={"x-suite": "1", "x-bills": "1"})

    def get(self, path: str):
        for _ in range(20):  # a module that is busy for a moment is asked again
            r = self.http.get(path)
            if r.status_code != 503:
                break
            time.sleep(3)
        return r.raise_for_status().json()

    def post(self, path: str, ok: tuple = (), **kw):
        r = self.http.post(path, **kw)
        if r.status_code in ok:
            return {"refused": r.status_code, "why": r.json().get("detail")}
        if r.is_error:
            raise RuntimeError(f"{path}: {r.status_code} {r.text[:200]}")
        return r.json()

    def wait(self, path: str, until, seconds: int = 420):
        end = time.time() + seconds
        while True:
            r = self.get(path)
            if until(r):
                return r
            if time.time() > end:
                raise RuntimeError(f"{path}: no result, {str(r)[:200]}")
            time.sleep(0.4)

    def txn(self, module: str, i: int, title: str, txn: str = "") -> str:
        """Joins a record to its purchase; the page does the same."""
        r = self.http.post(f"/api/transactions/v1/transactions/{txn}/links" if txn else "/api/transactions/v1/transactions", json={"module": module, "record_id": i, "title": title})
        if r.status_code == 409:
            return next(t["txn_id"] for t in self.get("/api/transactions/v1/transactions") for y in t["links"] if (y["module"], y["record_id"]) == (module, i))
        return r.raise_for_status().json()[0]["txn_id"]

    def status(self, module: str, i: int, status: str, text: str = "") -> None:
        self.post("/api/transactions/v1/status", json={"module": module, "record_id": i, "status": status, "summary": text})


class Phone:
    """What the G2B app on a phone sends: the same addresses, with the key of a phone that joined with a code."""

    def __init__(self, app: App, role: str, name: str):
        code = app.post("/api/phones/code", json={"role": role})["code"]
        self.http = httpx.Client(base_url=app.url, timeout=300)
        self.http.headers["authorization"] = "Bearer " + self.http.post("/api/phone/join", json={"code": code, "name": name}).raise_for_status().json()["key"]

    def send(self, path: str, **kw):
        return self.http.post(f"/api/phone/{path}", **kw).raise_for_status().json()


def answer(first, last="", text: str = "", **more) -> dict:
    return {"first": first, "last": last or first, "text": text, **more}


# ---------------------------------------------------------------- Track 1
def item(app: App, key: str) -> dict:
    ready = lambda x: key in (x["subject"] or "") and (x["state"] == "unclear" or x["state"] == "ready" and (x["module"] != "trucks" or x["vehicles"] is not None))  # noqa: E731
    return next(x for x in app.wait("/api/inbox/v1/items?limit=500", lambda r: any(map(ready, r))) if ready(x))


def truck(app: App, phone: Phone, r: dict) -> dict:
    pdf, i, title = (P / r["file"]).read_bytes(), None, f"{r['id']} {r['title']}"
    if r["how"] == "upload":
        files = [("files", (r["file"], pdf))] + ([("files", (r["picture"], (P / r["picture"]).read_bytes()))] if r.get("picture") else [])
        i = app.post("/api/trucks/v1/records", files=files, data={"arrived": r["arrived"]})["id"]
        txn = app.txn("trucks", i, title)
    else:
        if r["how"] == "phone":
            phone.send("papers", files=[("files", (r["file"], pdf))], data={"note": r["id"], "key": r["id"]})
        x = item(app, r["id"])
        if x["state"] == "unclear":
            app.post(f"/api/inbox/v1/items/{x['id']}/aside")
            return answer("UNCLEAR", "put aside", x["why"])
        if r["id"] == "T15":  # nothing starts by itself for an address that nobody knows
            return answer("GO" if not x["known"] else "KNOWN", "waits for a person", f"From {x['sender']}, an address that is not known")
        early = r["id"] in ("T01", "T02")
        txn = app.post(f"/api/start/{x['id']}", json={"ahead": True} if early else {"arrived": r["arrived"]})["txn_id"]
        i = next(y["record_id"] for y in app.get(f"/api/transactions/v1/transactions/{txn}") if y["module"] == "trucks")
    path = f"/api/trucks/v1/records/{i}"
    x = app.wait(path, done)
    out = answer(x["outcome"], x["outcome"], " ".join(x["result"]["why"]) if x["result"] else x["error"], txn=txn, record=i)
    if r["then"] == "values":
        t = {"e1": r["true"]["invoice"], "e2": r["true"]["eway_bill"], "e3": r["true"]["lorry_receipt"]}
        x = app.post(path + "/values", json={"values": {f["key"]: str(t[f["key"][:2]][f["key"][3:]]) for f in x["result"]["fields"]}, "note": "read on the paper"})
        out["last"] = x["outcome"]
    elif r["then"]:
        x = app.post(path + "/decision", json={"decision": "GO" if r["then"] == "allow" else "HOLD", "note": "The carrier showed the extension of the e-way bill, checked on the portal" if r["then"] == "allow" else "Sent back: the papers must be corrected first"})
        out["last"] = {"GO": "allowed", "HOLD": "refused"}[x["decision"]]
    app.status("trucks", i, "ok" if out["last"] in ("GO", "allowed") else "stop", out["last"])
    if r["id"] == "T01":  # the truck of these papers comes to the gate
        phone.send("gate", files=[("files", (r["picture"], (P / r["picture"]).read_bytes()))], data={"key": "T01"})
        app.wait(path, lambda y: y["arrived"] != "ahead")
        out["last"] = "arrived, " + app.wait(path, done)["outcome"]
    if r["id"] == "T02":
        want = r["true"]["eway_bill"]["vehicle_number"]
        end = time.time() + 90
        while "GO" not in (say := phone.http.get("/api/phone/trucks", params={"vehicle": want}).json())["say"] and time.time() < end:
            time.sleep(0.5)
        out["last"] = "GO on the phone" if "GO" in say["say"] else "nothing on the phone"
    return out


# ---------------------------------------------------------------- Track 3
def printed(v: dict) -> dict:
    return {k: v.get(k) for k in ("document_title", "invoice_number", "invoice_date", "supplier_gstin", "buyer_gstin", "place_of_supply_state_code", "gst_rate_percent", "taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total")} | \
        {f"line{n}.{k}": x[k] for n, x in enumerate(v["line_items"], 1) for k in ("quantity", "rate", "amount")}


def invoice(app: App, r: dict) -> dict:
    title = f"{r['id']} {r['title']}"
    if r["how"] == "email":
        x = item(app, r["id"])
        if x["state"] == "unclear":  # a person says that it is an invoice all the same
            txn = app.post(f"/api/start/{x['id']}", json={"module": "invoices"})["txn_id"]
        else:
            txn = app.post(f"/api/start/{x['id']}", json={})["txn_id"]
        i = next(y["record_id"] for y in app.get(f"/api/transactions/v1/transactions/{txn}") if y["module"] == "invoices")
    else:
        i = app.post("/api/invoices/v1/records", files={"files": (r["file"], (P / r["file"]).read_bytes())})["id"]
        txn = app.txn("invoices", i, title)
    path = f"/api/invoices/v1/records/{i}"
    x = app.wait(path, done)
    out = answer(x["outcome"], x["outcome"], " ".join(x["result"]["why"]) if x["result"] else x["error"], txn=txn)
    if r["then"] == "values":
        t = printed(r["true"])
        x = app.post(path + "/values", json={"values": {f["key"]: None if t.get(f["key"]) is None else str(t[f["key"]]) for f in x["result"]["fields"]}, "note": "read on the paper"})
        out["last"] = x["outcome"]
    else:
        x = app.post(path + "/decision", json={"decision": r["then"], "note": "Compared with the paper" if r["then"] == "APPROVE" else "Sent back to the supplier: a correct invoice is needed"})
        out["last"] = {"APPROVE": "approved", "REJECT": "rejected"}[x["decision"]]
    app.status("invoices", i, "ok" if out["last"] in ("approved", "APPROVE") else "stop", out["last"])
    return out


# ---------------------------------------------------------------- Track 4
def bill(app: App, shop: Phone, r: dict) -> dict:
    data = (P / r["file"]).read_bytes()
    if r["how"] == "phone":
        txn = shop.send("bills", files=[("files", (r["file"], data))], data={"key": r["id"]})["ids"][0]
        i = next(y["record_id"] for y in app.get(f"/api/transactions/v1/transactions/{txn}") if y["module"] == "books")
    else:
        i = app.post("/books/api/bills", files={"files": (r["file"], data)})["ids"][0]
        txn = app.txn("books", i, f"{r['id']} {r['title']}")
    path = f"/books/api/bills/{i}"
    b = app.wait(path, lambda b: b["state"] in ("review", "done", "failed"))
    said = "failed" if b["state"] == "failed" else "duplicate" if b["duplicate"] else "to look at: " + " ".join(b["doubt"]) if b["doubt"] else " ".join(b["itc_why"]) if b["itc"] == "blocked" else b["itc"]
    out = answer(said, b["state"], f"Tax credit: {b.get('itc')}. " + (f"To look at: {', '.join(b['doubt'])}" if b.get("doubt") else ""), txn=txn, state=b["state"])
    if r["then"] == "remove":
        out["last"] = app.post(path + "/duplicate", json={"keep": False})["state"]
    elif r["then"] == "values":
        t = r["true"]
        for f in list(b["doubt"]):
            v = t["place_of_supply_state_code"] if f == "place_of_supply" else t.get(f)
            b = app.post(path + "/field", json={"field": f, "value": None if v is None else str(v)})
        out["last"] = b["state"]
    elif r["then"] == "note":
        for f in list(b["doubt"]):  # the person confirms what is printed: the error stands on the bill itself
            app.post(path + "/field", json={"field": f, "value": str(r["true"][f])})
        note = app.post(path + "/note")
        out["last"], out["note"] = "message to the supplier written", note.get("text") or str(note)
        if r["id"] == "B06":  # the goods are there: the bill goes into the books, its credit stays on hold
            app.post(path + "/done")
    elif r["then"] == "own":
        app.wait("/api/ledger/v1/state", lambda s: any(x["bill"] == i for x in s["bills"]))
        app.post("/api/ledger/v1/use", json={"bill": i, "use": "own"})
        out["last"] = "in the books without credit"
    app.status("books", i, "ok" if out["last"] in ("done", "in the books without credit") else "person", out["last"])
    return out


# ---------------------------------------------------------------- the payments
def payment(app: App, r: dict, seen: dict) -> dict:
    """The invoice goes the whole way: check, archive prices, books, payment."""
    data, what, title = (P / r["file"]).read_bytes(), r["what"], f"{r['id']} {r['title']}"
    if r["how"] == "email":
        txn = app.post(f"/api/start/{item(app, r['id'])['id']}", json={})["txn_id"]
        i = next(y["record_id"] for y in app.get(f"/api/transactions/v1/transactions/{txn}") if y["module"] == "invoices")
    else:
        i = app.post("/api/invoices/v1/records", files={"files": (r["file"], data)})["id"]
        txn = app.txn("invoices", i, title)
    x = app.wait(f"/api/invoices/v1/records/{i}", done)
    ok = x["outcome"] == "APPROVE"
    if x["outcome"] == "REVIEW" and what == "covered":  # the stamp covers a bank line; a person compares the values of the invoice with the paper
        ok = app.post(f"/api/invoices/v1/records/{i}/decision", json={"decision": "APPROVE", "note": "Compared with the paper"})["decision"] == "APPROVE"
    app.status("invoices", i, "ok" if ok else "stop", x["outcome"] or "")
    if not ok and what != "failed":
        return answer("invoice " + str(x["outcome"]), text=" ".join((x["result"] or {}).get("why", [])), txn=txn)
    steps = {"invoices": "ok" if ok else "stop"}
    if r.get("truck"):
        t = app.post("/api/trucks/v1/records", files={"files": (r["truck"], (P / r["truck"]).read_bytes())}, data={"arrived": r["accepted_on"]})["id"]
        app.txn("trucks", t, title, txn)
        g = app.wait(f"/api/trucks/v1/records/{t}", done)["outcome"]
        if g == "PERSON":  # the person compares the values with the papers, which agree
            app.post(f"/api/trucks/v1/records/{t}/decision", json={"decision": "GO", "note": "Compared with the papers"})
            g = "GO"
        steps["trucks"] = "ok" if g == "GO" else "stop"
        app.status("trucks", t, steps["trucks"], g)
    m = app.wait(f"/api/library/v1/matches?txn={txn}&record={i}", lambda m: m["ready"])
    if what != "failed":
        stops = [f for f in m["found"] if f["stop"] and not f["accepted"]]
        if stops:
            return answer("STOP", "not prepared", " ".join(f["text"] for f in stops), txn=txn)
        b = app.post("/books/api/bills", files={"files": (r["file"], data)})["ids"][0]
        app.txn("books", b, title, txn)
        y = app.wait(f"/books/api/bills/{b}", lambda y: y["state"] in ("review", "done", "failed"))
        steps["books"] = "ok" if y["state"] == "done" else "person"
        app.status("books", b, steps["books"], y["state"])
        if y["duplicate"]:
            app.post(f"/books/api/bills/{b}/duplicate", json={"keep": False})
    v = r["true"]["invoice"]
    body = {"supplier_name": r["supplier"]["name"] + " (SYNTHETIC)", "supplier_gstin": v["seller_gstin"], "invoice_number": v["invoice_number"], "invoice_date": v["invoice_date"], "grand_total": v["grand_total"],
            "accepted_on": r["accepted_on"], "accepted_from": "arrival", "steps": steps}
    if what == "failed":  # it never came into the books, so the server lets no payment be prepared
        x = app.post("/api/payments/v1/records", ok=(409,), files={"files": (r["file"], data)}, data={"bill": json.dumps(body), "txn": txn})
        return answer("refused" if "id" not in x else "prepared", text=str(x.get("why") or x.get("detail") or ""), txn=txn)
    i = app.post("/api/payments/v1/records", files={"files": (r["file"], data)}, data={"bill": json.dumps(body), "txn": txn})["id"]
    app.txn("payments", i, title, txn)
    path, open_ = f"/api/payments/v1/records/{i}", lambda p: p["state"] not in ("new", "queued", "running")
    p = app.wait(path, open_)
    if p["state"] == "failed":
        raise RuntimeError("the payment could not be prepared")
    out = answer(p["result"]["outcome"], "", " ".join(p["result"]["why"]), txn=txn, late=p["result"]["late"], automatic=bool(p["auto"]), why_not=p["result"].get("not_automatic"))
    w = {"holder": r["supplier"]["name"], "account": r["supplier"]["account"], "ifsc": r["supplier"]["ifsc"], "size": "small", "how": "Confirmed by telephone, on the number in the contract"}
    if r["end"] == "rejected":
        if r.get("proof"):
            app.post(path + "/proof", files={"files": (r["proof"], (P / r["proof"]).read_bytes())})
            p = app.wait(path, lambda p: open_(p) and p["proof"])
            out["text"] = " ".join(p["result"]["why"])
        if p["result"]["blocked"]:
            out["tried"] = app.post(path + "/approve", ok=(409,), json={"note": "tried on purpose", "pay": True})["why"]
        p = app.post(path + "/reject", json={"note": "Not to be paid: " + (p["result"]["why"] or ["refused"])[0]})
    elif not p["auto"]:
        for _ in range(2):  # an account that is not the one on the bill is held once, and then confirmed again
            if p["result"]["need"]:
                app.post(path + "/account", json={**w, "account": w["account"][:-4] + "0000"} if what == "returned" else w)
                p = app.wait(path, open_)
        app.post(path + "/approve", json={"note": "Compared with the papers", "pay": True, "bank": "local"})
    end = lambda p: p["state"] in ("paid", "returned", "rejected")  # noqa: E731
    p = app.wait(path, end)
    if p["state"] == "returned":
        out["returned"] = p["transfer"]["why"]
        app.post(path + "/account", json=w)
        app.wait(path, open_)
        app.post(path + "/approve", json={"note": "The supplier gave the right account by telephone", "pay": True, "bank": "local"})
        p = app.wait(path, end)
    out["last"] = p["state"]
    app.status("payments", i, "ok" if p["state"] == "paid" else "stop", "Paid (sandbox)" if p["state"] == "paid" else "Not to be paid")
    seen[r["id"]] = p
    return out


def freight(app: App, r: dict) -> dict:
    x = truck(app, None, {**r, "then": ""})
    if x["first"] != "GO":
        return answer("truck " + x["first"], text=x["text"])
    j = app.wait(f"/api/freight/v1/trips?txn={x['txn']}", lambda t: t and done(t[0]) and t[0]["truck"] == "GO" and t[0]["result"]["outcome"] != "WAIT")[0]
    path = f"/api/freight/v1/trips/{j['id']}"
    if r["what"] == "more":
        app.post(path + "/bill", json={"number": "SGC/991", "amount": "2600.00"})
        j = app.wait(path, done)
    out = answer(j["result"]["outcome"], "", " ".join(j["result"]["why"]) or j["result"]["how"], txn=x["txn"])
    pay = app.post(f"/api/freight-pay/{j['id']}", ok=(409,))
    if r["what"] == "no_rate":
        app.post("/api/freight/v1/rates", json={"transporter": "Tungabhadra Roadlines (SYNTHETIC)", "from_place": "Maharashtra", "to_place": "Gujarat", "per": "trip", "price": "7400.00", "valid_from": "2026-12-01"})
        app.wait(path, lambda j: done(j) and j["result"]["outcome"] == "READY")
        pay = app.post(f"/api/freight-pay/{j['id']}")
    if "refused" in pay:
        return {**out, "last": "not paid"}
    at, open_ = f"/api/payments/v1/records/{pay['payment']}", lambda p: p["state"] not in ("new", "queued", "running")
    p = app.wait(at, open_)
    if p["result"]["need"]:
        app.post(at + "/account", json={"holder": "Tungabhadra Roadlines", "account": "990200771134506", "ifsc": "SYNB0004208", "size": "small", "how": "Confirmed by telephone"})
        app.wait(at, open_)
    app.post(at + "/approve", json={"note": "Compared with the lorry receipt", "pay": True, "bank": "local"})
    return {**out, "last": app.wait(at, lambda p: p["state"] in ("paid", "returned"))["state"], "amount": p["bill"]["grand_total"]}


# ---------------------------------------------------------------- the reports
def rows_of(rep: dict, part: str, first: str) -> list:
    return next(r["c"] for p in rep["parts"] if p["title"].startswith(part) for r in p["rows"] if str(r["c"][0]).startswith(first))


def reports(app: App, shop: Phone) -> list[dict]:
    """Four months of one company, every month another case. The expected figures were worked out by hand."""
    out = []
    enter = lambda ok=(), **e: app.post("/api/ledger/v1/entries", ok=ok, json=e)  # noqa: E731
    rep = lambda key, period="": app.get(f"/api/ledger/v1/reports/{key}" + (f"?period={period}" if period else ""))  # noqa: E731
    month = lambda m: rows_of(rep("gsthistory"), "Month by month", m)  # noqa: E731  sales, GST on sales, new credit, credit used, to pay, paid, left

    def case(i: str, title: str, must: str, got, ok: bool) -> None:
        out.append({"id": i, "track": "Reports", "title": title, "must": must, "first": str(got), "ok": bool(ok)})
        print("ok  " if ok else "LOOK", i, title, "|", str(got)[:200], "| must be:", must, flush=True)

    enter(kind="opening", date="2026-08-31", opening={"cash": 50000, "bank": 2500000, "stock": 600000, "equipment": 200000, "limit": 700000})
    x = rep("balance", "2026-08")
    case("R01", "First day: the opening balances", "both sides agree", x["checks"][0], all(ok for _, ok in x["checks"]))
    enter(kind="sale", date="2026-09-05", rate=18, bank=94400, credit=23600, party="Rewa Stores")
    got = month("2026-09")
    case("R02", "September: tax must be paid in cash", "18,000.00 to pay", got[5], got[5] == 18000)
    enter(kind="gst", date="2026-10-19", amount=18000, way="bank")
    got = month("2026-10")
    case("R03", "The challan of September is paid on 19 October", "18,000.00 paid, in October", got[6], got[6] == 18000)
    case("R04", "October: a purchase, no sale: the credit is carried on", "11,929.10 left", got[7], got[4:6] == [0, 0] and got[7] == 11929.10)
    enter(kind="sale", date="2026-11-12", rate=18, credit=59000, party="Nashik Retail (SYNTHETIC)", gstin="27ZZZFX4208G6ZD", number="TW/88", place="27")
    got, b2b = month("2026-11"), json.dumps(rep("gstr1", "2026-11"))
    case("R05", "November: a sale to another state, paid with the credit of October", "9,000.00 used, no cash, 2,929.10 left", got[4:8], got[4:6] == [9000, 0] and got[7] == 2929.10)
    case("R06", "GSTR-1 shows the customer with a GSTIN by itself", "invoice TW/88", "TW/88" in b2b, "TW/88" in b2b and "27ZZZFX4208G6ZD" in b2b)
    x = rep("receivables")
    got = rows_of(x, "By age", "91 to 180")[1]
    case("R07", "A customer has not paid for 104 days", "23,600.00 in 91 to 180 days", got, got == 23600)
    enter(kind="sale", date="2026-12-10", rate=18, bank=23600)
    shop.send("entry", json={"kind": "sale", "date": "2026-12-17", "rate": 5, "cash": 2100, "once": "phone-sale"})
    shop.send("entry", json={"kind": "expense", "date": "2026-12-17", "account": "Transport", "amount": 450, "way": "cash", "once": "phone-expense"})
    shop.send("entry", json={"kind": "sale", "date": "2026-12-17", "rate": 5, "cash": 2100, "once": "phone-sale"})  # sent again after a lost answer
    enter(kind="expense", date="2026-12-01", account="Rent", amount=40000, way="bank")
    got = month("2026-12")
    case("R08", "December: a sale from the phone, sent twice, counts once", "22,000.00 sales, 3,700.00 GST", got[1:3], got[1:3] == [22000, 3700])
    case("R09", "December: more credit than tax", "no cash", got[5], got[5] == 0 and got[7] > 0)
    held = [b for b in app.get("/books/api/state")["bills"] if b["state"] in ("done", "review") and b.get("itc") == "blocked"]
    s = shop.http.get("/api/phone/shop").json()
    case("R10", "Credit on hold is shown and not claimed", "above 0", s["on_hold"], bool(held) and s["on_hold"] > 0)
    said = next((n for n in rep("profit")["notes"] if "last counted" in n), "")
    case("R11", "The stock was counted long ago", "the report asks for a new count", said, bool(said))
    enter(kind="stock", date=DAY, amount=100000)
    pl, st = rep("profit"), rep("stock")
    case("R12", "After the count: a loss", "profit below 0", rows_of(pl, "Statement", "Profit")[1], rows_of(pl, "Statement", "Profit")[1] < 0)
    power = [r["c"] for p in st["parts"] for r in p["rows"] if "rawing" in str(r["c"][0])]
    case("R13", "Drawing power is less than the bank has lent", "below 700,000.00", power, bool(power) and isinstance(power[0][2], (int, float)) and power[0][2] < 700000)
    no = [enter(ok=(422,), kind="sale", date="2026-12-25", rate=18, bank=100).get("why"), enter(ok=(422,), kind="sale", date=DAY, rate=18, bank=100, gstin="27ZZZFX4208G6ZA").get("why")]
    case("R14", "A day that has not come, a GSTIN that is not valid", "both refused", no, all(no))
    k = enter(kind="expense", date=DAY, account="Rent", amount=99999, way="bank")["key"]
    app.post(f"/api/ledger/v1/entries/{k}/withdraw", json={"why": "Entered twice"})
    case("R15", "A wrong entry is taken back; the reason stays", "not in the table", k, k not in json.dumps(rep("table")) and any(o["key"] == k and o["why"] for o in app.get("/api/ledger/v1/state")["own"]))
    every = [(key, period) for key in ("trial", "balance", "gsthistory", "gstr9", "itr4", "working", "loan", "cash", "payables") for period in ("2026-27",)] + [("gstr3b", f"2026-{m:02d}") for m in range(8, 13)] + [("gstr1", f"2026-{m:02d}") for m in range(8, 13)]
    checks = [(k, n) for k, p in every for n, ok in rep(k, p)["checks"] if not ok]
    case("R16", "Every check of every report", "all hold", checks or f"{len(every)} reports", not checks)
    return out


def second_look(folder: Path) -> list[dict]:
    import crosscheck
    import crosscheck_tax

    v, out = crosscheck.from_db(str(next(folder.rglob("ledger.db")))), []
    for i, name, f in (("R17", "Beancount", crosscheck.compare), ("R18", "a second calculation of the tax and bank forms", crosscheck_tax.compare)):
        try:
            n, wrong = f(v, date.fromisoformat(DAY))
        except ImportError:
            continue
        out.append({"id": i, "track": "Reports", "title": f"{len(v)} entries against {name}", "must": "no figure differs", "first": f"{n if isinstance(n, int) else sum(n.values())} figures, {len(wrong)} differ", "ok": not wrong})
    return out


# ---------------------------------------------------------------- Track 2
def question(app: App, q: dict) -> dict:
    r = app.post("/api/library/v1/records", ok=(404,), json={"question": q["question"]})
    if "refused" in r:
        return answer("NOT IN THE DEMO", ok=False)
    x, plain = r["result"], lambda s: str(s or "").replace(",", "").lower()
    ok = r["outcome"] == "NOT FOUND" if q["must"] is None else r["outcome"] == "ANSWER" and plain(q["must"]) in plain(x["answer"])
    return answer(r["outcome"], text=x["answer"] or "", ok=ok, source=[f"{s.get('file') or s['title']}, page {s['page']}" for s in x["sources"]][:2])


# ---------------------------------------------------------------- all of it
def good(r: dict, x: dict) -> bool:
    if "error" in x:
        return False
    if "ok" in x:
        return x["ok"]
    if r["track"] == 1:
        end = {"refuse": "refused", "allow": "allowed", "values": "GO", "aside": "put aside"}.get(r["then"]) or {"T01": "arrived, GO", "T02": "GO on the phone", "T15": "waits for a person"}[r["id"]]
        return (x["first"], x["last"]) == (r["first"], end)
    if r["track"] == 3:
        return x["first"] == r["first"] and x["last"] == {"APPROVE": "approved", "REJECT": "rejected", "values": "APPROVE"}[r["then"]]
    if r["track"] == 4:
        end = {"remove": "removed", "values": "done", "note": "message to the supplier written", "own": "in the books without credit"}.get(r["then"])
        return r["books"] in x["first"].split() and (not end or x["last"] == end)
    return (x["first"], x["last"]) == (r["first"], r["end"]) and (r.get("what") != "auto" or x["automatic"]) and (r.get("what") != "late" or x["late"])


def play(app: App, folder: Path, workers: int, only: str = "TQIBPFR") -> list[dict]:
    plan, results, seen = {r["id"]: r for r in PLAN["rows"]}, {}, {}
    app.post("/api/company", json={"name": "Tapti Wholesale", "gstin": OWN, "city": "Surat"})
    app.post("/books/api/settings", json={"own_gstin": OWN})
    app.http.post("/api/library/v1/documents/samples")
    for name in PLAN["documents"]:  # one after the other: the same numbers in every run
        app.post("/api/library/v1/documents", files={"files": (name, (P / "archive" / name).read_bytes())}, data={"folder": "General/Office"})
    app.wait("/api/library/v1/documents", lambda d: not d["busy"], 900)
    gate, shop = Phone(app, "transport", "Gate 2"), Phone(app, "shop", "Counter")
    for t in ("Maharashtra",):
        app.http.post("/api/freight/v1/rates", json={"transporter": "Sagar Goods Carriers", "from_place": t, "to_place": "Gujarat", "per": "tonne", "price": "1850.00", "valid_from": "2026-04-01", "valid_until": "2027-03-31"})
    for s in app.get("/api/inbox/v1/sources")["sources"]:
        app.http.post(f"/api/inbox/v1/sources/{s['id']}/check")

    def run(i: str, f, *a) -> None:
        t = time.time()
        try:
            x = f(*a)
        except (RuntimeError, httpx.HTTPError, StopIteration, KeyError, TypeError) as exc:
            x = {"error": f"{type(exc).__name__}: {str(exc)[:300]}"}
        r = plan.get(i) or next(q for q in PLAN["questions"] if q["id"] == i)
        results[i] = {"id": i, "track": r["track"], "title": r["title"], **x, "ok": good(r, x), "seconds": round(time.time() - t, 1)}
        print("ok  " if results[i]["ok"] else "LOOK", i, r["title"], "|", x.get("first"), "->", x.get("last"), "|", (x.get("error") or x.get("text") or "")[:150], flush=True)

    def group(ids: list, f) -> None:
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(f, ids))

    of = lambda *k: [i for i in plan if i[0] in k and k[0] in only]  # noqa: E731
    if "Q" in only:  # first and alone: the papers of the trips also go into the archive
        group([q["id"] for q in PLAN["questions"]], lambda i: run(i, question, app, next(q for q in PLAN["questions"] if q["id"] == i)))
    first = [lambda: group(of("T"), lambda i: run(i, truck, app, gate, plan[i])), lambda: group(of("I"), lambda i: run(i, invoice, app, plan[i])),
             lambda: (group([i for i in of("B") if i != "B09"], lambda i: run(i, bill, app, shop, plan[i])), of("B") and run("B09", bill, app, shop, plan["B09"]))]
    if workers > 1:  # with the hosted model these three parts wait for its answers side by side
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda f: f(), first))
    else:
        for f in first:
            f()
    if "P" in only:
        paid(app, plan, seen, run, group, of)
    if "F" in only:
        run("F01", freight, app, plan["F01"])
        group([i for i in of("F") if i != "F01"], lambda i: run(i, freight, app, plan[i]))
    if "R" in only:
        time.sleep(8)  # the server enters the last payments into the journal
        for x in reports(app, shop):
            results[x["id"]] = x
        time.sleep(3)
        for x in second_look(folder):
            results[x["id"]] = x
            print("ok  " if x["ok"] else "LOOK", x["id"], x["title"], "|", x["first"], flush=True)
    return [results[i] for i in [*plan, *(q["id"] for q in PLAN["questions"]), *sorted(k for k in results if k[0] == "R")] if i in results]


def paid(app: App, plan: dict, seen: dict, run, group, of) -> None:
    run("P01", payment, app, plan["P01"], seen)
    rule = lambda on, limit=500000: app.post("/api/payments/v1/auto", json={"on": on, "bank": "local", "limit": limit, "day_limit": 1000000})  # noqa: E731
    rule(True)
    run("P02", payment, app, plan["P02"], seen)
    rule(True, 50000)
    run("P08", payment, app, plan["P08"], seen)
    rule(False)
    group([i for i in of("P") if i not in ("P01", "P02", "P08")], lambda i: run(i, payment, app, plan[i], seen))


NAMES = {1: "Track 1: papers of a truck", 2: "Track 2: questions to the archive", 3: "Track 3: invoice check", 4: "Track 4: purchase bills", "Pay": "Payments: goods and transport", "Reports": "Books, tax returns and bank forms"}


def write(rows: list[dict]) -> None:
    from suite.scenarios.make import SOURCES

    plan = {r["id"]: r for r in PLAN["rows"] + PLAN["questions"]}
    cell = lambda s: str(s).replace("|", "/").replace("\n", " ")  # noqa: E731
    out = ["# Scenarios", "", "Every case that a receiving company is likely to meet, from the best to the worst, sent through the application. All papers, firms, numbers and accounts are invented; the mailbox is a folder "
           "with .eml files and the bank is a sandbox. The kind of case comes from the public sources below. What must happen was written down in `make.py` before the application saw the papers, and the person is "
           "played by the program. After the first runs we corrected some drawn papers and expectations that were wrong themselves; the short Hindi notice (Q05) was not found at first, and that fault of the application is repaired. What still goes another way is marked **no**: these cases ended safely, with a person or without an answer. These cases were drawn to show the application, so they are no measure of its accuracy: for that see the test sets of each track.", "",
           "```bash", "python suite/scenarios/play.py            # saved answers, no key; the application stays open afterwards", "python suite/scenarios/play.py --hosted   # Patram reads everything again", "```", "",
           f"**{sum(r['ok'] for r in rows)} of {len(rows)} ended as written down before.**", ""]
    for t, name in NAMES.items():
        mine = [r for r in rows if r["track"] == t]
        out += [f"## {name} ({sum(r['ok'] for r in mine)} of {len(mine)})", "", "| | Case | Comes by | First answer | End | As planned | In the application |", "|---|---|---|---|---|---|---|"]
        for r in mine:
            p = plan.get(r["id"], {})
            src = SOURCES.get(p.get("source") or "")
            title = cell(p.get("question") or r["title"]) + (f" ([public case]({src[1]}))" if src else "")
            out.append(f"| {r['id']} | {title} | {p.get('how') or ('question' if t == 2 else 'entry')} | {cell(r.get('first'))} | {cell(r.get('text') if t == 2 and r.get('text') else r.get('last') or r.get('must'))} | {'yes' if r['ok'] else '**no**'} | {r.get('txn') or ''} |")
        out.append("")
    (HERE / "RESULTS.md").write_text("\n".join(out), encoding="utf-8", newline="\n")
    (HERE / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hosted", action="store_true")
    ap.add_argument("--close", action="store_true")
    ap.add_argument("--only", default="TQIBPFR", help="only these groups, e.g. TI: T trucks, Q questions, I invoices, B bills, P payments, F transport, R reports; nothing is written then")
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--data", help="folder for the data; without it a new one for each run")
    a = ap.parse_args()
    folder = Path(a.data or tempfile.mkdtemp(prefix="g2b_scenarios_")).resolve()
    if folder.exists() and any(folder.iterdir()):
        sys.exit(f"{folder} is not empty: choose a new folder")
    p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted" if a.hosted else "demo", "--no-login", "--scenarios", "--data", str(folder), "--port", str(a.port), *(["--per-minute", "95"] if a.hosted else [])], cwd=ROOT, env=dict(os.environ), stdout=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{a.port}"
    try:
        for _ in range(240):
            try:
                if all(m["ok"] for m in httpx.get(url + "/api/health", timeout=2).json()["modules"].values()):
                    break
            except (httpx.HTTPError, ValueError):
                pass
            time.sleep(0.5)
        t = time.time()
        rows = play(App(url), folder, 4 if a.hosted else 1, a.only)
        if len(a.only) == 7:
            write(rows)
        bad = [r["id"] for r in rows if not r["ok"]]
        print(f"\n{len(rows) - len(bad)} of {len(rows)} as written down before, {time.time() - t:.0f} s" + (f"; look at {', '.join(bad)}" if bad else ""))
        if a.hosted:
            sys.path.insert(0, str(HERE))
            from keep import keep

            print(keep(folder), "answers saved for the demo")
        if not a.hosted and not a.close:
            print(f"The application is open: {url}   (stop with Ctrl+C)")
            p.wait()
    except KeyboardInterrupt:
        pass
    finally:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
        else:
            p.terminate()


if __name__ == "__main__":
    main()

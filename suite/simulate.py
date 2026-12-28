"""A company in full work: more than 100 purchases of ten suppliers, sent through the addresses of the application only. Nothing is written into its data directly.
Afterwards every page of the menu has something to show: trucks on the road, held and let go, invoices that are refused, payments that are paid, wait, are
approved, came back from the bank or were refused, orders, transport, bills to customers, the books and the tax returns.

  python suite/simulate.py                  starts the demo with its own data, fills it in a few minutes, compares, and stays open at http://127.0.0.1:8400. No key, no network
  python suite/simulate.py --check          the same, and stops after the comparison
  python suite/simulate.py --make           draws the 50 new purchases (suite/company/pages); what must happen to each is written down in cases.jsonl
  python suite/simulate.py --hosted         the hosted Patram reads them; its answers are kept in suite/company/answers.jsonl for the demo

The other 61 are the cases of suite/scenarios. All papers, firms and accounts are invented, the bank is a sandbox, and the person who decides is played by this program.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "suite"), str(ROOT / "suite" / "scenarios"), str(ROOT / "track1" / "dispatch"), str(ROOT / "track1"), str(ROOT / "track4")]
OUT, DATA, DAY, OWN = ROOT / "suite" / "company", ROOT / "suite" / "data" / "company", "2026-12-18", "24ZZZFJ9904E4ZQ"
ORDER = ("invoice", "eway_bill", "lorry_receipt")
# name, state, goods, HSN, GST, price of a package, carrier
FIRMS = [("Aravali Mills", "08", "Cotton yarn cones", "5205", 5, 3180.0, "Himgiri Roadlines"), ("Godavari Traders", "27", "PVC pipe fittings", "3917", 18, 1890.0, "Sagar Goods Carriers"),
         ("Nilgiri Components", "29", "Ball bearings", "8482", 18, 5240.0, "Vindhya Transport"), ("Satpura Industries", "27", "Ceramic floor tiles", "6907", 18, 1120.0, "Sagar Goods Carriers"),
         ("Yamuna Lighting", "07", "LED lamps", "8539", 18, 2760.0, "Himgiri Roadlines"), ("Kaveri Paper", "33", "Kraft paper reels", "4804", 18, 4350.0, "Vindhya Transport"),
         ("Awadh Rice House", "09", "Basmati rice bags", "1006", 5, 2050.0, "Himgiri Roadlines"), ("Hooghly Jute Works", "19", "Jute sacks", "6305", 5, 1475.0, "Vindhya Transport"),
         ("Malabar Soaps", "32", "Ayurvedic soap cartons", "3401", 5, 3620.0, "Vindhya Transport"), ("Charminar Tools", "36", "Hand tools", "8205", 18, 6480.0, "Himgiri Roadlines")]
# how the purchase ends, what is wrong with its papers, how many
PLAN = [("paid", "", 18), ("waits", "", 9), ("approved", "", 4), ("rejected", "account", 2), ("rejected", "", 2), ("returned", "", 2), ("held", "vehicle", 2), ("held", "packages", 1), ("held", "value", 1), ("held", "expired", 1),
        ("person", "altered_vehicle", 1), ("person", "stamp_on_value", 1), ("refused", "sum", 2), ("road", "", 4)]
SAY = {"GO": ("ok", "Go: goods may be received"), "HOLD": ("stop", "Hold: papers are not in order"), "PERSON": ("person", "A person must look")}  # the words of the page: other words would be noted a second time, later
WRONG = {"vehicle": "another truck number on the lorry receipt", "packages": "packages are missing", "value": "another value on the e-way bill", "expired": "e-way bill had ended", "altered_vehicle": "truck number changed by hand",
         "stamp_on_value": "a stamp covers the value", "sum": "the invoice does not add up", "account": "asks for another bank account"}


def make() -> None:
    import make as sc  # suite/scenarios/make.py
    import make_cases as m

    from suite import truck_photo

    shutil.rmtree(OUT / "pages", ignore_errors=True)
    (OUT / "pages").mkdir(parents=True)
    sc.OUT, cases, firms = OUT / "pages", [], []
    for n, (name, state, *_) in enumerate(FIRMS):
        rng = random.Random(6100 + n)
        firms.append({"name": name, "gstin": m.make_gstin(rng, state), "state": state, "account": str(rng.randint(10**11, 10**12 - 1))[:11] + "7", "ifsc": f"SYNB000{rng.randint(1000, 9999)}"})
    ends = [(end, fault) for end, fault, many in PLAN for _ in range(many)]
    random.Random(5).shuffle(ends)
    for k, (end, fault) in enumerate(ends):
        rng, who, (_, _, goods, hsn, gst, price, carrier) = random.Random(8200 + k), firms[k % 10], FIRMS[k % 10]
        came = date(2026, 12, 18) if end == "road" else date(2026, 11, 23) + timedelta(days=k // 2)
        c = sc.trip(2000 + k, who, packages=rng.randint(12, 60), price=price, goods=(goods, hsn, gst), carrier=carrier + " (SYNTHETIC)", generated=came - timedelta(days=1 if end == "road" else 6 if fault == "expired" else 2))
        c["info"]["weight"] = c["invoice"]["packages"] * rng.choice((60, 80, 110))
        inv, bill, lr = c["invoice"], c["eway_bill"], c["lorry_receipt"]
        veh = m.CODES.get(who["state"], "MH") + inv["invoice_number"][-2:] + bill["vehicle_number"][4:]
        bill["vehicle_number"] = lr["vehicle_number"] = veh
        gold = json.loads(json.dumps(c))
        if fault == "vehicle":
            lr["vehicle_number"] = m.other_digit(veh, rng, 4)
        elif fault == "packages":
            lr["packages"] -= 3
        elif fault == "value":
            bill["invoice_value"] = round(bill["invoice_value"] - 7000, 2)
        elif fault == "sum":
            inv["grand_total"] = bill["invoice_value"] = round(inv["grand_total"] + 1500, 2)  # the gate sees nothing wrong
        page, asked = m.draw_invoice(c, rng), {"account": who["account"], "ifsc": who["ifsc"]}
        if fault == "account":
            asked = {"account": str(rng.randint(10**14, 10**15 - 1)), "ifsc": "SYNB0009915"}
        sc.bank_lines(page.img, who, **asked)
        i = f"C{k + 1:02d}"
        scans = [rng.choice(("clean", "clean", "clean", "photocopy", "skew")) for _ in ORDER] if not fault and end != "road" else ("clean",) * 3
        pages = sc.papers(i, c, who, scans, fault if fault in ("altered_vehicle", "stamp_on_value") else "", 9900 + k, invoice=page)
        (OUT / "pages" / f"{i}.pdf").unlink()
        files = []
        for name, img in zip(ORDER, pages):
            files.append(f"pages/{i}_{name}.jpg")
            img.save(OUT / files[-1], quality=72)
        if end != "road":  # a truck that still drives has no picture at the gate
            files.append(f"pages/{i}_truck.jpg")
            truck_photo.draw(veh, ("day", "night", "tilt", "rain", "far")[k % 5], 700 + k).convert("RGB").save(OUT / files[-1], quality=72)
        cases.append({"id": i, "title": f"{who['name']}, {inv['packages']} packages" + (f": {WRONG[fault]}" if fault else ""), "end": end, "fault": fault, "files": files, "arrived": "ahead" if end == "road" else came.isoformat(), "supplier": who, "asked": asked, "true": gold})
    (OUT / "cases.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases), encoding="utf-8", newline="\n")
    print(len(cases), "purchases drawn")


PAGE_WORDS = {("trucks", "GO"): SAY["GO"][1], ("trucks", "HOLD"): SAY["HOLD"][1], ("trucks", "PERSON"): SAY["PERSON"][1], ("trucks", "allowed"): SAY["GO"][1] + " (decided by a person)",
              ("invoices", "APPROVE"): "Approve: invoice is in order", ("invoices", "approved"): "Approve: invoice is in order (decided by a person)", ("invoices", "FLAG"): "Flag: has an error", ("invoices", "REVIEW"): "A person must look", ("books", "done"): "In the books"}


def company_app(url: str):
    from play import App

    class Company(App):
        """The titles of the cases without their numbers; and whatever the module of transactions keeps, the same calls as the page makes."""

        def txn(self, module: str, i: int, title: str, txn: str = "") -> str:
            return super().txn(module, i, re.sub(r"^[A-Z]\d\d:? ", "", title), txn)

        def status(self, module: str, i: int, status: str, text: str = "") -> None:
            super().status(module, i, status, PAGE_WORDS.get((module, text), text))

    return Company(url)


done = lambda r: r["state"] in ("ready", "failed")  # noqa: E731
open_ = lambda p: p["state"] not in ("new", "queued", "running")  # noqa: E731


def buy(app, c: dict) -> dict:
    """One purchase as far as it goes. -> where it ended, and what the application said"""
    pic, title = (lambda f: (OUT / f).read_bytes()), c["title"]
    i = app.post("/api/trucks/v1/records", files=[("files", (Path(f).name, pic(f))) for f in c["files"]], data={"arrived": c["arrived"]})["id"]
    txn = app.txn("trucks", i, title)
    out = {"id": c["id"], "txn": txn, "truck": i}
    r = app.wait(f"/api/trucks/v1/records/{i}", done)
    if r["state"] == "failed":
        raise RuntimeError(f"truck: {r['error']}")
    out["gate"], out["why"] = r["outcome"], r["result"]["why"]
    app.status("trucks", i, *(("ok", "Go-ahead given: the truck may drive") if c["end"] == "road" and r["outcome"] == "GO" else SAY[r["outcome"]]))
    if c["end"] == "road":
        return {**out, "end": "road" if r["outcome"] == "GO" else "held"}
    if c["end"] in ("held", "person"):
        if r["outcome"] == "HOLD" and c["fault"] in ("packages", "value"):  # the person sends it back; the others still stand at the gate
            app.post(f"/api/trucks/v1/records/{i}/decision", json={"decision": "HOLD", "note": "Sent back: the papers must be corrected first"})
        return {**out, "end": {"HOLD": "held", "PERSON": "person", "GO": "let go"}[r["outcome"]]}
    if r["outcome"] == "PERSON" and not r["result"]["fields"]:
        raise RuntimeError("the papers were not read")
    if r["outcome"] != "GO":  # a value was not read for certain: the person types what is printed
        t = {"e1": c["true"]["invoice"], "e2": c["true"]["eway_bill"], "e3": c["true"]["lorry_receipt"]}
        if c["fault"] == "sum":
            t = {**t, "e1": {**t["e1"], "grand_total": t["e1"]["grand_total"] + 1500}, "e2": {**t["e2"], "invoice_value": t["e2"]["invoice_value"] + 1500}}
        r = app.post(f"/api/trucks/v1/records/{i}/values", json={"values": {f["key"]: c["true"]["eway_bill"]["vehicle_number"] if f["key"] == "plate" else str(t[f["key"][:2]][f["key"][3:]]) for f in r["result"]["fields"]}, "note": "Compared with the papers"})
        out["typed"] = r["outcome"]
        app.status("trucks", i, *SAY[r["outcome"]])
        if r["outcome"] != "GO":
            return {**out, "end": "held", "why": r["result"]["why"]}
    # the invoice
    page = app.http.get(f"/api/trucks/v1/records/{i}/pages/1").content
    k = app.post("/api/invoices/v1/records", files={"files": (f"{txn}.jpg", page)})["id"]
    app.txn("invoices", k, title, txn)
    r = app.wait(f"/api/invoices/v1/records/{k}", done)
    if r["state"] == "failed":
        raise RuntimeError(f"invoice: {r['error']}")
    out["check"] = r["outcome"]
    if c["fault"] == "sum" and r["outcome"] != "APPROVE":
        app.post(f"/api/invoices/v1/records/{k}/decision", json={"decision": "REJECT", "note": "Sent back to the supplier: a correct invoice is needed"})
        app.status("invoices", k, "stop", "Rejected (decided by a person)")
        return {**out, "end": "refused", "why": r["result"]["why"]}
    if r["outcome"] != "APPROVE":  # not read for certain: the person compares it with the paper
        app.post(f"/api/invoices/v1/records/{k}/decision", json={"decision": "APPROVE", "note": "Compared with the paper"})
    app.status("invoices", k, "ok", "Approve: invoice is in order" + ("" if r["outcome"] == "APPROVE" else " (decided by a person)"))
    # the books
    b = app.post("/books/api/bills", files={"files": (f"{txn}.jpg", page)})["ids"][0]
    app.txn("books", b, title, txn)
    y = app.wait(f"/books/api/bills/{b}", lambda y: y["state"] in ("review", "done", "failed"))
    if y["state"] == "review":
        v, n = c["true"]["invoice"], c["true"]["info"]
        true = {**v, "supplier_name": c["supplier"]["name"] + " (SYNTHETIC)", "supplier_gstin": v["seller_gstin"], "place_of_supply": "24", "taxable_value": n["taxable"], "igst": n["tax"] if n["inter"] else 0, "cgst": 0, "sgst": 0, "round_off": 0}
        for f in list(y["doubt"]):
            y = app.post(f"/books/api/bills/{b}/field", json={"field": f, "value": str(true[f])})
        if y["state"] == "review":
            y = app.post(f"/books/api/bills/{b}/done", json={})
    app.status("books", b, "ok" if y["state"] == "done" else "person", "In the books" if y["state"] == "done" else y["state"])
    out["books"] = y["state"]
    m = app.wait(f"/api/library/v1/matches?txn={txn}&record={k}", lambda m: m["ready"])
    if any(f["stop"] and not f["accepted"] for f in m["found"]):
        return {**out, "end": "price", "why": [f["text"] for f in m["found"]]}
    # the payment
    v = c["true"]["invoice"]
    bill = {"supplier_name": c["supplier"]["name"] + " (SYNTHETIC)", "supplier_gstin": v["seller_gstin"], "invoice_number": v["invoice_number"], "invoice_date": v["invoice_date"], "grand_total": v["grand_total"], "accepted_on": c["arrived"], "accepted_from": "arrival",
            "steps": {"trucks": "ok", "invoices": "ok", "books": "ok"}}
    p = app.post("/api/payments/v1/records", files={"files": (f"{txn}.jpg", page)}, data={"bill": json.dumps(bill), "txn": txn})["id"]
    app.txn("payments", p, title, txn)
    path = f"/api/payments/v1/records/{p}"
    r = app.wait(path, open_)
    if r["state"] == "failed":
        raise RuntimeError("the payment could not be prepared")
    out |= {"payment": p, "pay": r["result"]["outcome"], "why": r["result"]["why"]}
    end = c["end"]
    if end == "rejected":
        app.post(path + "/reject", json={"note": "The supplier does not know this account: asked by telephone" if c["fault"] else "Not to be paid: part of the goods arrived damaged, a credit note is awaited"})
        app.status("payments", p, "stop", "Not to be paid")
        return {**out, "end": end}
    if r["result"]["need"]:
        w = c["supplier"]
        with app.first:  # two bills of one new supplier must not both confirm the account
            for _ in range(2):  # an account that is not the one on the bill is held once, and then confirmed again
                if not app.wait(path, open_)["result"]["need"]:
                    break
                app.http.post(path + "/account", json={"holder": w["name"], "account": w["account"][:-4] + "0000" if end == "returned" else w["account"], "ifsc": w["ifsc"], "size": "small", "how": "Confirmed by telephone, on the number in the contract"}).raise_for_status()
            app.wait(path, open_)
    if end == "waits":
        app.status("payments", p, "person", "Waits for your approval")
        return {**out, "end": end}
    app.post(path + "/approve", json={"note": "Compared with the papers", "pay": end != "approved", "bank": "local"})
    if end == "approved":
        app.status("payments", p, "person", "Approved, not sent to the bank yet")
        return {**out, "end": end}
    r = app.wait(path, lambda r: r["state"] in ("paid", "returned"))
    app.status("payments", p, *(("ok", "Paid (sandbox)") if r["state"] == "paid" else ("stop", "The bank sent the money back")))
    return {**out, "end": r["state"]}


STAFF = [  # invented people below the superadmin
    ("gate1", "Ramesh Solanki", "gate"), ("gate2", "Lata Vasava", "gate"), ("godown", "Imran Shaikh", "store"), ("purchase1", "Meena Desai", "purchase"),
    ("accounts1", "Kiran Joshi", "accounts"), ("finance1", "Anil Mehta", "finance"), ("fleet", "Harpreet Gill", "fleet"), ("audit", "Sunita Rao", "audit")]


def basics(app) -> None:
    """What a company sets up once: its name, the sample archive, who gets mails, the agreed prices of transport, and three months of its books."""
    app.post("/api/company", json={"name": "Tapti Wholesale", "gstin": OWN, "city": "Surat"})
    app.post("/books/api/settings", json={"own_gstin": OWN})
    for role, name in (("owner", "Owner"), ("guard", "Gate 2"), ("purchase", "Purchase desk"), ("driver", "Driver of the day")):
        app.http.post("/api/passes/v1/people", json={"role": role, "name": name, "email": f"{role}@tapti-wholesale.example", "vehicle": ""})
    for who, states in (("Sagar Goods Carriers", ("Maharashtra",)), ("Himgiri Roadlines", ("Rajasthan", "Delhi", "Uttar Pradesh", "Telangana")), ("Vindhya Transport", ("Karnataka", "Tamil Nadu", "West Bengal", "Kerala"))):
        for n, s in enumerate(states):
            app.http.post("/api/freight/v1/rates", json={"transporter": f"{who} (SYNTHETIC)" if n or who[0] != "S" else who, "from_place": s, "to_place": "Gujarat", "per": "tonne", "price": f"{1850 + 640 * n + 90 * len(who)}.00", "valid_from": "2026-04-01", "valid_until": "2027-03-31"})
    app.http.post("/api/ledger/v1/samples", json={})  # the demo only
    for who, name, job in STAFF:  # by the same address as another program would use; the page Users & Roles does the same
        made = app.http.post("/api/people", json={"email": f"{who}@tapti-wholesale.example", "name": name, "job": job}).raise_for_status().json()
        if who != "audit" and made.get("code"):  # each of them logs in once, with a password that nobody keeps; the auditor has not come yet
            httpx.post(str(app.http.base_url).rstrip("/") + "/api/join", json={"email": f"{who}@tapti-wholesale.example", "code": made["code"], "password": secrets.token_urlsafe(24)}, headers={"x-suite": "1"}, timeout=30).raise_for_status()
    app.http.post("/api/people", json={"email": "director@tapti-wholesale.example", "name": "Farida Contractor", "root": True}).raise_for_status()
    if os.environ.get("G2B_CAMERA_CLOUD"):  # the example of a cloud where a gate camera puts its pictures (suite/camera_cloud.py)
        r = app.http.post("/api/camera/v1/links", json={"name": "Camera cloud, Gate 1", "address": os.environ["G2B_CAMERA_CLOUD"]})
        print("camera cloud:", r.status_code, flush=True)
    # the sample figures are those of a small shop; a company that buys for this much began with more money
    app.post("/api/ledger/v1/entries", json={"kind": "capital", "date": "2026-10-01", "amount": 4500000, "way": "bank", "unit": "goods", "note": "Simulation: money of the owner", "once": "simulation-capital"})
    for s in app.get("/api/inbox/v1/sources")["sources"]:
        app.http.post(f"/api/inbox/v1/sources/{s['id']}/check")


def customers(app) -> None:
    """What the company sells: agreed prices, bills to its customers, and what they have paid of them."""
    price = lambda **k: {"unit": "goods", "per": "piece", "rate": "18", "valid_from": "2026-10-01", **k}  # noqa: E731
    app.http.post("/api/billing/v1/prices", json={"rows": [price(item="Ball bearings", price="6150.00", hsn="8482"), price(item="LED lamps", price="3290.00", hsn="8539"), price(item="Basmati rice bags", price="2390.00", rate="5", hsn="1006"), price(item="Hand tools", price="7560.00", hsn="8205"),
                                                                    {"unit": "transport", "from_place": "Surat", "to_place": "Vadodara", "per": "trip", "price": "8400.00", "rate": "5", "valid_from": "2026-10-01"},
                                                                    {"unit": "transport", "from_place": "Surat", "to_place": "Nashik", "per": "tonne", "price": "2150.00", "rate": "5", "valid_from": "2026-10-01"}]})
    sold = [("goods", "Rewa Stores", "Ball bearings", 12, "2026-11-04", 1), ("goods", "Nashik Retail", "LED lamps", 30, "2026-11-12", 1), ("goods", "Chambal Hardware", "Hand tools", 9, "2026-11-19", 0.5), ("goods", "Meghna Stores", "Basmati rice bags", 40, "2026-11-26", 0),
            ("goods", "Vaigai Distributors", "LED lamps", 22, "2026-12-03", 1), ("goods", "Rewa Stores", "Hand tools", 6, "2026-12-08", 0), ("goods", "Kaveri Agencies", "Ball bearings", 15, "2026-12-14", 0.4), ("goods", "Nashik Retail", "Basmati rice bags", 25, "2026-12-17", 0),
            ("transport", "Meghna Stores", ("Surat", "Vadodara"), 0, "2026-11-21", 1), ("transport", "Chambal Hardware", ("Surat", "Nashik"), 6400, "2026-12-05", 0), ("transport", "Rewa Stores", ("Surat", "Nashik"), 8250, "2026-12-15", 0)]
    if app.wait("/api/billing/v1/state", lambda s: s["company"].get("gstin"), 120)["bills"]:  # the name of the company comes to every module by itself
        return
    for n, (unit, who, what, much, day, part) in enumerate(sold, 1):
        b = {"unit": unit, "customer": who, "date": day, "days": 15 if n % 3 else 30, "receipt": f"TW-{700 + n}", "place": "24", **({"item": what, "pieces": str(much)} if unit == "goods" else {"from_place": what[0], "to_place": what[1], **({"weight_kg": str(much)} if much else {})})}
        q = app.post("/api/billing/v1/quote", json=b)
        made = app.post("/api/billing/v1/bills", json={**b, "total": q["total"]})
        if part:
            app.post(f"/api/billing/v1/bills/{made['id']}/received", json={"date": min(DAY, (date.fromisoformat(day) + timedelta(days=9)).isoformat()), "way": "bank", "amount": f"{float(q['total']) * part:.2f}", "reference": f"NEFT-{88000 + n}"})


def orders(app, cases: list[dict], got: dict) -> None:
    """Orders and contracts for five suppliers; their purchases are held against them. One order is still open without a delivery, one is closed."""
    if app.get("/api/orders/v1/orders")["orders"]:
        return
    for n, (name, _, goods, hsn, gst, price, _) in enumerate(FIRMS[:7]):
        mine = [c for c in cases if c["supplier"]["name"] == name and got.get(c["id"], {}).get("payment")]
        kind, who = "contract" if n in (1, 4) else "po", next(c["supplier"] for c in cases if c["supplier"]["name"] == name)
        many = sum(c["true"]["invoice"]["packages"] for c in mine) + 40
        o = app.post("/api/orders/v1/written", json={"kind": kind, "required": ["invoice", "eway", "lorry"], "auto": False, "values": {
            "order_number": f"TW/{'CT' if kind == 'contract' else 'PO'}/26-27/{201 + n}", "order_date": "2026-11-02", "vendor_name": f"{name} (SYNTHETIC)", "vendor_gstin": who["gstin"], "buyer_name": "Tapti Wholesale", "buyer_gstin": OWN,
            "valid_until": "2027-03-31", "delivery_date": "2027-01-31", "payment_terms": "30 days after the goods were accepted"}, "lines": [{"description": goods, "hsn": hsn, "quantity": str(many), "unit": "package", "rate": f"{price:.2f}", "gst": str(gst)}]})
        if n == 6:
            app.post(f"/api/orders/v1/orders/{o['id']}/close", json={"state": "closed", "why": "Everything was delivered"})
            continue
        for c in mine if n < 5 else []:
            txn = got[c["id"]]["txn"]
            app.wait("/api/orders/v1/deliveries", lambda d: any(x["txn"] == txn for x in d), 120)  # noqa: B023
            app.http.post(f"/api/orders/v1/deliveries/{txn}/order", json={"order": o["id"], "why": "The supplier named this order on the telephone"})


def transport(app) -> None:
    """The second payment of a trip: some are paid, some wait."""
    app.wait("/api/freight/v1/trips?limit=0", lambda t: t and all(done(j) for j in t), 900)
    ready = [j for j in app.get("/api/freight/v1/trips?limit=0") if (j["result"] or {}).get("outcome") == "READY" and not j["payment"]]
    ready.sort(key=lambda j: j["txn"])
    for n, j in enumerate(ready[:18]):
        pay = app.post(f"/api/freight-pay/{j['id']}", ok=(409,))
        if "refused" in pay:
            continue
        path = f"/api/payments/v1/records/{pay['payment']}"
        p = app.wait(path, open_)
        if p["result"]["need"]:
            who = p["bill"]["supplier_name"].replace(" (SYNTHETIC)", "")
            app.post(path + "/account", json={"holder": who, "account": f"9902{len(who):02d}77113450", "ifsc": "SYNB0004208", "size": "small", "how": "Confirmed by telephone"})
            app.wait(path, open_)
        if n % 3 != 2:  # every third one waits for its approval
            app.http.post(path + "/approve", json={"note": "Compared with the lorry receipt", "pay": True, "bank": "local"})


def scenario_rows(app) -> dict:
    """The 61 cases of suite/scenarios, uploaded; each ends as it was written down there."""
    import play

    plan, seen, out = {r["id"]: r for r in play.PLAN["rows"]}, {}, {}
    shop = play.Phone(app, "shop", "Counter")
    price = {"T": lambda r: play.truck(app, None, {**r, "how": "upload"}), "I": lambda r: play.invoice(app, {**r, "how": "upload"}), "B": lambda r: play.bill(app, shop, r), "P": lambda r: play.payment(app, {**r, "how": "upload"}, seen), "F": lambda r: play.freight(app, {**r, "how": "upload"})}

    def one(i: str) -> None:
        r = {**plan[i], "then": "" if i in ("T06", "T14") else plan[i]["then"]} if "then" in plan[i] else plan[i]  # two of them still stand at the gate
        try:
            out[i] = price[i[0]](r)
        except Exception as exc:  # noqa: BLE001  one case must not stop the others
            out[i] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        print("  ", i, out[i].get("first"), "->", out[i].get("last"), out[i].get("error", ""), flush=True)

    skip = ("T01", "T02", "T12", "T13", "B09")  # they need the mailbox or the phone
    first = [i for i in plan if i[0] in "TIB" and i not in skip]
    with ThreadPoolExecutor(app.workers) as ex:
        list(ex.map(one, first))
    for i in [i for i in plan if i[0] in "PF"]:
        one(i)
    return out


def directory(app) -> None:
    """The companies that a bill was paid to go on the list of vendors, as with the button Add. The last three stay under "Known from their bills"."""
    for m in app.get("/api/payments/v1/vendors")["met"][:-3]:
        name = m["name"].replace(" (SYNTHETIC)", "")
        app.http.post("/api/payments/v1/vendors", json={"name": name, "kind": m["kind"], "gstin": m["gstin"] or "", "emails": [f"accounts@{name.lower().replace(' ', '-')}.example"]}).raise_for_status()


def stock(app) -> None:
    """The goods of these trucks came this week. What was not sold yet lies in the store and is counted, otherwise the accounts would show it as a loss."""
    came = sum(float(b["values"].get("taxable_value") or 0) for b in app.get("/books/api/state")["bills"] if b["state"] == "done" and b.get("values"))
    app.http.post("/api/ledger/v1/entries", json={"kind": "stock", "date": DAY, "amount": round(548000 + 0.9 * came), "unit": "goods", "note": "Simulation: goods counted in the store", "once": "simulation-stock"}).raise_for_status()


def fill(app, workers: int = 3) -> dict:
    import record_scenes

    app.workers, app.first = workers, threading.Lock()
    began, cases = time.time(), [json.loads(x) for x in (OUT / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    record_scenes.fill(app)  # the scenes of the video come first
    basics(app)
    customers(app)
    got: dict = {}

    def one(c: dict) -> None:
        try:
            got[c["id"]] = buy(app, c)
        except Exception as exc:  # noqa: BLE001
            got[c["id"]] = {"id": c["id"], "end": "ERROR", "why": [f"{type(exc).__name__}: {str(exc)[:300]}"]}
        r = got[c["id"]]
        fits = right(c, r)
        print("  " if fits else "! ", c["id"], c["title"], "|", c["end"], "->", r["end"], "" if fits else r.get("why"), f"{time.time() - began:.0f} s", flush=True)

    # the returned ones first: their false account is the first one that is confirmed for that supplier
    for part in ([c for c in cases if c["end"] == "returned"], sorted((c for c in cases if c["end"] != "returned"), key=lambda c: c["end"] != "paid")):
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(one, part))
    scenes = scenario_rows(app)
    transport(app)
    orders(app, cases, got)
    directory(app)
    stock(app)
    app.wait("/api/library/v1/documents", lambda x: not x["busy"], 1800)
    print(f"filled in {time.time() - began:.0f} s", flush=True)
    return {"cases": cases, "got": got, "scenes": scenes}


def right(c: dict, r: dict) -> bool:
    """As written down before. A truck that a person was to look at may also be held: it did not drive on either way."""
    return r["end"] == c["end"] or (c["end"], r["end"]) == ("person", "held")


def tell(app, x: dict) -> int:
    bad = [c["id"] for c in x["cases"] if not right(c, x["got"][c["id"]])]
    t, p = app.get("/api/transactions/v1/transactions"), app.get("/api/payments/v1/records?limit=0")
    print(f"{len(t)} purchases; payments:", dict(Counter(q["state"] for q in p)), "| trucks:", dict(Counter(r["decision"] or r["outcome"] for r in app.get("/api/trucks/v1/records?limit=0"))))
    print(f"{len(x['cases']) - len(bad)} of {len(x['cases'])} new purchases ended as written down before" + (f"; look at {', '.join(bad)}" if bad else ""), "|", sum("error" not in r for r in x["scenes"].values()), "of", len(x["scenes"]), "cases of the scenarios ran")
    return len(bad)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("make", "hosted", "check"):
        ap.add_argument(f"--{flag}", action="store_true")
    ap.add_argument("--port", type=int, default=8400)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    if a.make:
        make()
        return 0
    shutil.rmtree(DATA, ignore_errors=True)
    env = {**os.environ, "PYTHONUTF8": "1"}
    p = subprocess.Popen([sys.executable, "suite/run.py", "--mode", "hosted" if a.hosted else "demo", "--samples", "--day", DAY, "--no-login", "--data", str(DATA), "--port", str(a.port), *(["--per-minute", "78"] if a.hosted else [])], cwd=ROOT, env=env, stdout=subprocess.DEVNULL)
    try:
        app = company_app(f"http://127.0.0.1:{a.port}")
        for _ in range(120):
            try:
                if all(m["ok"] for m in app.http.get("/api/health").json()["modules"].values()):
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(1)
        try:
            bad = tell(app, fill(app, a.workers))
        finally:
            if a.hosted:  # what was read is not read a second time
                keep()
        if a.check or a.hosted:
            import record_scenes

            return int(bool(bad + record_scenes.check(app)))  # the scenes of the video still work among all these papers
        print(f"Open http://127.0.0.1:{a.port}   Ctrl+C stops it.", flush=True)
        p.wait()
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
        else:
            p.terminate()


def keep() -> None:
    """The new answers of the hosted Patram, for the demo."""
    save = OUT / "answers.jsonl"
    rows = {json.loads(x)["key"]: x for f in (save, DATA / "patram" / "answers.jsonl") if f.exists() for x in f.read_text(encoding="utf-8").splitlines()}
    save.write_text("".join(x + "\n" for x in rows.values()), encoding="utf-8", newline="\n")
    print(len(rows), "answers kept")


if __name__ == "__main__":
    sys.exit(main())

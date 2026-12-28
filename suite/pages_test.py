"""Fills every page of a running G2B through its own endpoints, then tries to change what may be changed and what may not.

  python suite/run.py --mode demo --no-login --scenarios --data FOLDER --port 8680     a copy, never your own data; FOLDER from suite/scenarios/play.py
  python suite/pages_test.py --url http://127.0.0.1:8680 --folders FOLDER/examples --fill --check

--fill: five entries for each kind of account, phone, vendor, price, bill, rate, program, folder and so on. The passwords of the accounts are made at random and written
to FOLDER/examples/accounts.txt only. All names, numbers and addresses are invented (.example), so no mail can reach anybody.
--check: every value that is printed on a paper or in the books must be refused, every setting must be saved. Results in suite/pages/LOG.md.
"""
from __future__ import annotations

import argparse
import json
import secrets
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT / "track1"), str(HERE / "scenarios")]
from play import PLAN, App, Phone  # noqa: E402
from rules import gstin_check_char  # noqa: E402

PAPERS = HERE / "scenarios" / "papers"
PLACES = ["Pune", "Nashik", "Surat", "Indore", "Jaipur"]
ROLES = {"root": {"root": True}, "transport": {"parts": ["transport"]}, "goods": {"parts": ["goods"]}, "release": {"parts": ["goods"], "pays": True}, "office": {"parts": ["office"]}}
TITLE = {"root": "Root", "transport": "Truck company", "goods": "Warehouse", "release": "Warehouse, may release payments", "office": "Operations"}


def gstin(state: str, n: int) -> str:
    first = f"{state}ZZZFK{4300 + n:04d}M1Z"
    return first + gstin_check_char(first)


def once(app: App, path: str, **kw) -> dict:
    """The script may run again: what is there already is no fault."""
    return app.post(path, ok=(409,), **kw)


def fill(app: App, folders: Path) -> None:
    folders.mkdir(parents=True, exist_ok=True)
    have = {p["email"] for p in app.get("/api/people")["people"]}
    lines = []
    for role, may in ROLES.items():
        for k in range(1, 6):
            email = f"{role}{k}@tapti-wholesale.example"
            if email in have:
                continue
            code, password = app.post("/api/people", json={"email": email, "name": f"{TITLE[role]} {k}"[:80], **may})["code"], secrets.token_urlsafe(12)
            app.http.post("/api/join", json={"email": email, "code": code, "password": password}).raise_for_status()
            app.http.cookies.clear()
            lines.append(f"{email}\t{password}\t{TITLE[role]}")
    if lines:
        with (folders / "accounts.txt").open("a", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    joined = [p["role"] for p in app.get("/api/phones")["phones"]]
    for role, name in (("transport", "Driver"), ("staff", "Gate guard"), ("shop", "Shop counter")):
        for k in range(joined.count(role) + 1, 6):
            Phone(app, role, f"{name} {k}")
    for name in ["Scanner at reception", "Weighbridge", "TallyPrime export", "Mail robot", "Transport portal"][len(app.get("/api/programs")["programs"]):]:
        app.post("/api/programs", json={"name": name})

    goods = [("Konkan Supplies", "27ZZZFX4208G6ZD"), *((n, gstin(s, k)) for k, (n, s) in enumerate([("Malwa Steel Traders", "23"), ("Aravali Fasteners", "08"), ("Narmada Tools", "24"), ("Deccan Packaging", "29")]))]
    for k, (name, number) in enumerate(goods):
        once(app, "/api/payments/v1/vendors", json={"kind": "goods", "name": f"{name} (SYNTHETIC)", "gstin": number, "contact": f"Accounts desk {k + 1}", "phone": f"00000 0000{k}", "emails": [f"accounts@{name.split()[0].lower()}.example"], "note": "Invented for the demo"})
    for k, name in enumerate(["Sagar Goods Carriers", "Tungabhadra Roadlines", "Narmada Roadlines", "Sahyadri Roadlines", "Vindhya Cargo Movers"]):
        once(app, "/api/payments/v1/vendors", json={"kind": "transport", "name": f"{name} (SYNTHETIC)", "contact": "Booking office", "phone": f"00000 0010{k}", "emails": [f"billing@{name.split()[0].lower()}.example"]})
        once(app, "/api/freight/v1/rates", json={"transporter": f"{name} (SYNTHETIC)", "from_place": PLACES[k], "to_place": "Surat" if PLACES[k] != "Surat" else "Pune", "per": "trip" if k % 2 else "tonne", "price": f"{7400 + 300 * k if k % 2 else 1850 + 50 * k}.00", "valid_from": "2026-04-01", "source": "Contract of April 2026"})

    if len(app.get("/api/billing/v1/state")["bills"]) < 10:
        for unit in ("transport", "goods"):
            for k, place in enumerate(PLACES):
                line = {"unit": unit, "customer": "", "from_place": "Surat" if place != "Surat" else "Pune", "to_place": place, "per": "tonne", "price": f"{1900 + 75 * k}.00", "rate": "5", "hsn": "9965"} if unit == "transport" else \
                    {"unit": unit, "item": ["Hex bolts M10", "Wood screws", "Steel hinges", "Door handles", "Wire nails"][k], "per": "piece", "price": f"{12 + 9 * k}.50", "rate": "18", "hsn": ["7318", "7318", "8302", "8302", "7317"][k]}
                once(app, "/api/billing/v1/prices", json={"rows": [{**line, "valid_from": "2026-11-01"}]})
                bill = {"unit": unit, "customer": f"{['Godavari', 'Kaveri', 'Tapi', 'Chambal', 'Luni'][k]} Hardware (SYNTHETIC)", "gstin": gstin("24", 50 + k), "date": f"2026-12-{8 + k:02d}", "days": 15,
                        **({"from_place": line["from_place"], "to_place": place, "receipt": f"TW-{510 + k}", "weight_kg": str(4000 + 850 * k)} if unit == "transport" else {"item": line["item"], "pieces": str(120 + 60 * k)})}
                total = app.post("/api/billing/v1/quote", json=bill)["total"]
                made = app.post("/api/billing/v1/bills", json={**bill, "total": total})
                app.post(f"/api/billing/v1/bills/{made['id']}/received", json={"date": f"2026-12-{12 + k:02d}", "way": "bank" if k % 2 else "cash", "amount": total if k < 3 else "500.00", "reference": f"R-{unit[0].upper()}{k + 1}"})

    entry = lambda once_, **x: app.post("/api/ledger/v1/entries", ok=(409,), json={"once": once_, "by": "pages_test", **x})  # noqa: E731
    entry("p-loan", kind="loan", date="2026-12-01", amount=200000, way="bank", party="District Bank (SYNTHETIC)")
    entry("p-loan2", kind="loan_repaid", date="2026-12-15", amount=8000, way="bank", party="District Bank (SYNTHETIC)")
    entry("p-equip", kind="equipment", date="2026-12-02", amount=45000, way="bank", note="Pallet truck")
    entry("p-stock", kind="stock", date="2026-12-17", amount=310000)
    entry("p-draw", kind="drawings", date="2026-12-10", amount=5000)
    for k, (account, unit) in enumerate([("Rent", "office"), ("Electricity", "office"), ("Salaries and wages", "office"), ("Fuel", "transport"), ("Tolls and permits", "transport")]):
        entry(f"p-exp{k}", kind="expense", date=f"2026-12-{3 + k:02d}", amount=1200 + 350 * k, way="bank" if k % 2 else "cash", account=account, unit=unit)

    if len(app.get("/api/passes/v1/people")["people"]) < 5:
        app.post("/api/passes/v1/people", json={"role": "owner", "name": "Owner of one truck", "email": "owner@vindhya.example", "vehicle": "MH19CB4071"})
    rule = app.get("/api/inbox/v1/rule")
    app.post("/api/inbox/v1/rule", json={**rule, "known": sorted({*rule["known"], *(f"@{n}.example" for n in ("konkan", "malwa", "aravali", "narmada", "deccan"))})})
    docs = sorted((HERE / "samples" / "archive").glob("*.pdf")) or sorted((HERE / "scenarios" / "papers" / "archive").glob("*"))
    for k, name in enumerate(["Contracts", "Price memos", "Transport", "Circulars", "Old invoices"]):
        place = folders / "Office" / name
        place.mkdir(parents=True, exist_ok=True)
        if docs:
            shutil.copy(docs[k % len(docs)], place)
        once(app, "/api/inbox/v1/sources", json={"kind": "disk", "address": str(place), "minutes": 60})
        gate = folders / "Gate pictures" / f"Gate {k + 1}"
        gate.mkdir(parents=True, exist_ok=True)
        once(app, "/api/camera/v1/folders", json={"path": str(gate)})
    if len(app.get("/api/camera/v1/sightings")) < 5:
        app.post("/api/camera/v1/sample")
        for name in ("gate_1.jpg", "gate_2.jpg"):
            app.post("/api/camera/v1/photos", files=[("files", (name, (HERE / "samples" / name).read_bytes()))], data={"source": "Phone at the gate"})
        for k, r in enumerate([r for r in PLAN["rows"] if r.get("picture")][:4]):
            app.post("/api/camera/v1/photos", files=[("files", (r["picture"], (PAPERS / r["picture"]).read_bytes()))], data={"source": f"Gate {k + 1}"})
    have = {r["id"] for r in app.get("/api/trucks/v1/records")}
    for name in ["T01", "T02", "T03", "T04", "T05", "T15"] if len(app.get("/api/passes/v1/passes")) < 5 else []:  # papers sent before the drive
        i = once(app, "/api/trucks/v1/records", files=[("files", (f"{name}.pdf", (PAPERS / f"{name}.pdf").read_bytes()))], data={"arrived": "ahead"})["id"]
        app.txn("trucks", i, f"Papers before the drive, {name}")
        have.add(i)
    if len(app.get("/api/arrivals?since=2026-12-01&until=2026-12-31")["rows"]) < 5:  # their trucks come to the gate
        app.wait("/api/trucks/v1/records", lambda rs: all(r["state"] in ("ready", "failed") for r in rs))
        for name in ("T01_truck.jpg", "gate_1.jpg"):
            file = PAPERS / name if (PAPERS / name).exists() else HERE / "samples" / name
            app.post("/api/camera/v1/photos", files=[("files", (name, file.read_bytes()))], data={"source": "Gate 1"})


def counts(app: App) -> list[tuple[str, int]]:
    g, size = app.get, len
    people, state, led = g("/api/people")["people"], g("/api/billing/v1/state"), g("/api/ledger/v1/state")
    docs, src, out = g("/api/library/v1/documents"), g("/api/inbox/v1/sources")["sources"], []
    out += [("Purchases", size(g("/api/transactions/v1/transactions"))), ("Document Inbox", size(g("/api/inbox/v1/items?limit=500"))), ("Gate Clearance", size(g("/api/trucks/v1/records"))),
            ("Dispatch Approval", size(g("/api/passes/v1/passes"))), ("Arrival Log", size(g("/api/arrivals?since=2026-12-01&until=2026-12-31")["rows"])), ("Gate Camera", size(g("/api/camera/v1/sightings"))),
            ("Document Library", size(docs["documents"]) + sum(f["count"] for f in docs["folders"])), ("Ask Patram", size(g("/api/library/v1/records"))), ("Invoice Verification", size(g("/api/invoices/v1/records"))),
            ("Vendor Directory", size(g("/api/payments/v1/vendors")["vendors"])), ("Supplier Payments", size(g("/api/payments/v1/records"))), ("Freight & Rates: trips", size(g("/api/freight/v1/trips"))),
            ("Freight & Rates: agreed prices", size(g("/api/freight/v1/rates")["rates"])), ("Purchase Register", size(g("/books/api/register")["rows"])), ("Customer Billing: prices", size(state["prices"])),
            ("Customer Billing: bills", size(state["bills"])), ("Customer Billing: money received", sum(size(b["money"]) for b in state["bills"])), ("General Ledger, Journal Entry: own entries", size(led["own"])),
            ("Purchase Report", size(g("/api/report")["rows"]))]
    out += [(f"Users & Roles: {TITLE[k]}", sum(p["root"] == bool(v.get("root")) and (p["root"] or (p["parts"], p["pays"]) == (v["parts"], bool(v.get("pays")))) for p in people)) for k, v in ROLES.items()]
    phones = [p["role"] for p in g("/api/phones")["phones"]]
    out += [(f"Mobile Devices: {r}", phones.count(r)) for r in ("transport", "staff", "shop")]
    out += [("Email Integration: people who get the go-ahead", size(g("/api/passes/v1/people")["people"])), ("Email Integration: known senders", size(g("/api/inbox/v1/rule")["known"])), ("Folders & Drives", size(src)),
            ("Camera Setup: folders", size(g("/api/camera/v1/folders"))), ("Document Upload: programs with a key", size(g("/api/programs")["programs"]))]
    for key in led["reports"]:
        r = g(f"/api/ledger/v1/reports/{key}")
        out.append((f"Report: {r.get('title', key)}", sum(size(s["rows"]) for s in r["parts"])))
    return out


def check(app: App) -> list[dict]:
    out: list[dict] = []

    def say(page: str, what: str, must: str, r) -> None:
        got = "refused" if r.is_error else "saved"
        why = r.json().get("detail", "") if r.is_error and "json" in r.headers.get("content-type", "") else ""
        out.append({"page": page, "what": what, "must": must, "got": got, "ok": got == must and r.status_code < 500 and (must == "saved" or r.status_code in (403, 404, 405, 409, 422)), "status": r.status_code, "why": why if isinstance(why, str) else str(why)[:120]})
        print("ok  " if out[-1]["ok"] else "LOOK", page, "|", what, "|", r.status_code, str(why)[:140], flush=True)

    post = lambda path, **j: app.http.post(path, json=j)  # noqa: E731
    lock = lambda page, what, path, **j: say(page, what, "refused", post(path, **j))  # noqa: E731
    save = lambda page, what, path, **j: say(page, what, "saved", post(path, **j))  # noqa: E731
    full = lambda m, pick: next((x for r in app.get(f"/api/{m}/v1/records") if r["state"] == "ready" and pick(x := app.get(f"/api/{m}/v1/records/{r['id']}"))), None)  # noqa: E731
    same = lambda r: {f["key"]: None if f["value"] is None else str(f["value"]) for f in r["result"]["fields"]}  # noqa: E731

    for m, page, good, bad, key in (("trucks", "Gate Clearance", "GO", "HOLD", "e1.invoice_number"), ("invoices", "Invoice Verification", "APPROVE", "REJECT", "invoice_number")):
        r = full(m, lambda r: r["outcome"] == good and not r["decision"])
        lock(page, "Another invoice number on papers that passed", f"/api/{m}/v1/records/{r['id']}/values", values={**same(r), key: "CHANGED-1"}, note="test")
        r = full(m, lambda r: r["outcome"] not in (good, None) and not r["decision"] and any(f["key"] == key and not f["doubt"] for f in r["result"]["fields"]))
        if not r:  # none is open: held papers once more
            for name in ("T03.pdf", "T04.pdf", "T05.pdf") if m == "trucks" else ("I03.png", "I04.png", "I06.png"):
                i = app.post(f"/api/{m}/v1/records", files=[("files", (name, (PAPERS / name).read_bytes()))], data={"arrived": "2026-12-16"} if m == "trucks" else {})["id"]
                app.txn(m, i, "Held papers once more")
                r = app.wait(f"/api/{m}/v1/records/{i}", lambda r: r["state"] in ("ready", "failed"))
                if r["state"] == "ready" and r["outcome"] not in (good, None) and any(f["key"] == key and not f["doubt"] for f in r["result"]["fields"]):
                    break
        path = f"/api/{m}/v1/records/{r['id']}"
        lock(page, "A value that was read for certain, on papers that are held", path + "/values", values={**same(r), key: "CHANGED-1"}, note="test")
        lock(page, "The step marked as passed although it is held", "/api/transactions/v1/status", module=m, record_id=r["id"], status="ok", summary="passed")
        lock(page, "A decision without a reason", path + "/decision", decision=bad, note="")
        save(page, "A decision with a reason", path + "/decision", decision=bad, note="Sent back: checked with the supplier")
        lock(page, "The decision changed afterwards", path + "/decision", decision=good, note="changed my mind")

    bills = app.get("/books/api/state")["bills"]
    done = next(b for b in bills if b["state"] == "done")
    for f, v in (("grand_total", "1.00"), ("invoice_number", "CHANGED-1"), ("supplier_gstin", gstin("27", 99)), ("invoice_date", "2026-01-01")):
        lock("Purchase Register", f"{f.replace('_', ' ')} of a bill in the books", f"/books/api/bills/{done['id']}/field", field=f, value=v)
    lock("Purchase Register", "GST lines of a bill in the books", f"/books/api/bills/{done['id']}/items", items=[[100, 5]])
    open_ = next((b for b in bills if b["state"] == "review" and "grand_total" not in b["doubt"]), None)
    if open_:
        lock("Purchase Register", "A printed total that was read for certain, before booking", f"/books/api/bills/{open_['id']}/field", field="grand_total", value="1.00")
    asked = next((b for b in bills if b["state"] == "review" and b["doubt"]), None)
    if asked:
        f = asked["doubt"][0]
        save("Purchase Register", "A value in doubt, completed by a person", f"/books/api/bills/{asked['id']}/field", field=f, value="" if asked["values"][f] is None else str(asked["values"][f]))

    trips, pays = app.get("/api/transactions/v1/transactions"), {p["id"]: p for p in app.get("/api/payments/v1/records")}
    of = {(y["module"], y["record_id"]): t for t in trips for y in t["links"]}
    paid = next(p for p in pays.values() if p["state"] == "paid" and p["bill"].get("kind", "goods") == "goods" and any(y["module"] == "books" for y in of[("payments", p["id"])]["links"]))
    t = of[("payments", paid["id"])]
    booked = next(y["record_id"] for y in t["links"] if y["module"] == "books")
    lock("Purchase Register", "A bill removed after its payment", f"/books/api/bills/{booked}/remove")
    page1 = app.http.get(f"/api/payments/v1/records/{paid['id']}/pages/1").content
    for what, change in (("A payment with another amount", {"grand_total": 1.0}), ("A payment for another GSTIN", {"supplier_gstin": gstin("27", 98)}), ("A payment for another invoice", {"invoice_number": "CHANGED-1"})):
        say("Supplier Payments", what, "refused", app.http.post("/api/payments/v1/records", files={"files": ("a.jpg", page1)}, data={"bill": json.dumps({**paid["bill"], "steps": {}, **change}), "txn": t["txn_id"]}))
    held = next(t for t in trips if any(y["module"] == "invoices" and y["status"] == "stop" for y in t["links"]) and not any(y["module"] == "books" for y in t["links"]))
    say("Supplier Payments", "A payment that names a step which did not pass", "refused", app.http.post("/api/payments/v1/records", files={"files": ("a.jpg", page1)}, data={"bill": json.dumps({**paid["bill"], "steps": {"invoices": "ok"}}), "txn": held["txn_id"]}))
    path = f"/api/payments/v1/records/{paid['id']}"
    lock("Supplier Payments", "Another account on a paid bill", path + "/account", holder="Somebody", account="123456789012", ifsc="SYNB0004208", how="test")
    lock("Supplier Payments", "A paid bill approved again", path + "/approve", note="again", pay=True)
    lock("Supplier Payments", "A paid bill refused", path + "/reject", note="too late")
    rule = app.get("/api/payments/v1/auto")
    save("Payment Automation", "The limits", "/api/payments/v1/auto", on=False, bank=rule["bank"], limit=rule["limit"], day_limit=rule["day_limit"])
    lock("Payment Automation", "A limit of zero", "/api/payments/v1/auto", on=True, bank=rule["bank"], limit=0, day_limit=1)

    j = next(j for j in (app.get(f"/api/freight/v1/trips/{x['id']}") for x in app.get("/api/freight/v1/trips") if x["state"] == "ready" and x["pay_state"] is None) if j["read"] and j["read"]["receipt_number"] and j["read"]["weight_kg"] and not j["read"]["doubt"] and not j["edits"])
    v = {k: j["read"][k] or "" for k in ("transporter", "receipt_number", "from_place", "to_place")}
    lock("Freight & Rates", "Another weight than on the lorry receipt", f"/api/freight/v1/trips/{j['id']}/values", **v, weight_kg="99000")
    lock("Freight & Rates", "The transport marked as paid by hand", f"/api/freight/v1/trips/{j['id']}/payment", payment=1, state="paid", amount="1.00")
    rate = app.post("/api/freight/v1/rates", json={"transporter": "Test Carrier (SYNTHETIC)", "from_place": "Pune", "to_place": "Surat", "per": "trip", "price": f"{time.time() % 9000 + 100:.2f}", "valid_from": "2026-12-01"})["rates"]
    rate = max(r["id"] for r in rate)
    save("Freight & Rates", "An agreed price ended, with a reason", f"/api/freight/v1/rates/{rate}/end", why="Test price")
    lock("Freight & Rates", "An ended price ended again", f"/api/freight/v1/rates/{rate}/end", why="again")

    vendor = next(v for v in app.get("/api/payments/v1/vendors")["vendors"] if v["kind"] == "goods")
    keep = {k: vendor[k] for k in ("kind", "name", "gstin", "contact", "phone", "emails", "note")}
    save("Vendor Directory", "Contact and telephone", f"/api/payments/v1/vendors/{vendor['id']}", **{**keep, "contact": "New accounts desk"})
    lock("Vendor Directory", "Another GSTIN for the same vendor", f"/api/payments/v1/vendors/{vendor['id']}", **{**keep, "gstin": gstin("27", 97)})
    save("Vendor Directory", "The first contact again", f"/api/payments/v1/vendors/{vendor['id']}", **keep)

    state = app.get("/api/billing/v1/state")
    b = next(b for b in state["bills"] if b["state"] == "paid")
    lock("Customer Billing", "The amount of a bill that was sent", f"/api/billing/v1/bills/{b['id']}", total="1.00")
    lock("Customer Billing", "A paid bill cancelled", f"/api/billing/v1/bills/{b['id']}/cancel", why="test")
    lock("Customer Billing", "A bill with another total than the program worked out", "/api/billing/v1/bills", unit=b["unit"], customer="Somebody", gstin=gstin("24", 90), date="2026-12-15", total="1.00", item=b.get("item") or "", from_place=b.get("from_place") or "", to_place=b.get("to_place") or "", weight_kg=b.get("weight_kg"), pieces=b.get("pieces"))
    own = app.post("/api/ledger/v1/entries", json={"kind": "expense", "date": "2026-12-16", "amount": 10, "account": "Rent", "unit": "office", "note": "Test entry"})["key"]
    lock("Journal Entry", "The amount of an entry", f"/api/ledger/v1/entries/{own}", amount=99)
    save("Journal Entry", "An entry taken back, with a reason", f"/api/ledger/v1/entries/{own}/withdraw", why="Test entry")
    lock("Journal Entry", "The same entry taken back again", f"/api/ledger/v1/entries/{own}/withdraw", why="again")
    lock("Journal Entry", "An entry that came from a paid bill, taken back", f"/api/ledger/v1/entries/{t['txn_id']}/withdraw", why="test")
    for what, path in (("An event written into the diary of a purchase", f"/api/transactions/v1/transactions/{t['txn_id']}/events"), ("A go-ahead made without papers", "/api/passes/v1/passes"), ("An inbox item marked as started", "/api/inbox/v1/items/1/started")):
        lock("Records of G2B itself", what, path, kind="papers", text="x", txn=t["txn_id"])

    c = app.get("/api/front")["company"]
    save("Company Profile", "Name, place and contact", "/api/company", **c)
    lock("Company Profile", "A GSTIN that is too short", "/api/company", **{**c, "gstin": "24ABC"})
    r = app.get("/api/inbox/v1/rule")
    save("Email Integration", "Known senders and waiting room", "/api/inbox/v1/rule", **r)
    lock("Email Integration", "A sender that is no address", "/api/inbox/v1/rule", **{**r, "known": ["nobody"]})
    p = app.get("/api/passes/v1/people")["people"][-1]
    keep = {k: p[k] for k in ("role", "name", "email", "vehicle")}
    save("Email Integration", "Name of a person who gets the go-ahead", f"/api/passes/v1/people/{p['id']}", **{**keep, "name": p["name"] + "."})
    save("Email Integration", "The first name again", f"/api/passes/v1/people/{p['id']}", **keep)
    u = next(p for p in app.get("/api/people")["people"] if not p["root"])
    save("Users & Roles", "Name and rights of an account", "/api/people", **{k: u[k] for k in ("email", "name", "parts", "pays")})
    lock("Users & Roles", "An account without any part of the company", "/api/people", email=u["email"], name=u["name"], parts=[])
    s = next(s for s in app.get("/api/inbox/v1/sources")["sources"] if s["kind"] in ("sample", "email", "folder"))
    save("Folders & Drives", "How often a source is read", f"/api/inbox/v1/sources/{s['id']}/every", minutes=s["minutes"])
    lock("Connections & Keys", "Keys that the sandbox bank does not know", "/api/payments/v1/bank", client_id="wrong-client", api_key="wrong-key-1234567890")
    lock("Connections & Keys", "The address for real money", "/api/payments/v1/bank", client_id="a", api_key="b", address="https://api.airwallex.com")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True)
    ap.add_argument("--folders", default="")
    ap.add_argument("--fill", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    app, result = App(a.url), HERE / "pages"
    result.mkdir(exist_ok=True)
    before = counts(app)
    if a.fill:
        fill(app, Path(a.folders).resolve())
        time.sleep(12)  # the server files, joins and enters what is new
    after = counts(app)
    was = dict(before)
    for name, n in after:
        print(f"{'ok  ' if n >= 5 else 'FEW '} {name}: {was.get(name, 0)} -> {n}")
    if a.check:
        rows = check(app)
        good = sum(r["ok"] for r in rows)
        text = ["# Every page: filled, and tried", "", "Made by `python suite/pages_test.py`, on the data of [the scenarios](../scenarios/RESULTS.md), all invented. Every call goes to the address that the page itself uses.", "",
                f"**{good} of {len(rows)} attempts ended as they must.** {sum(r['must'] == 'refused' for r in rows)} try to change something that must stay; {sum(r['must'] == 'saved' for r in rows)} change something that a person may change.", "",
                "| Page | What was tried | Must be | Was | Answer |", "|---|---|---|---|---|",
                *(f"| {r['page']} | {r['what']} | {r['must']} | {r['got'] if r['ok'] else '**' + r['got'] + '**'} | {str(r['why']).replace('|', '/')} |" for r in rows), "",
                "## Entries on each page", "", "| Page | Entries |", "|---|---|", *(f"| {n} | {k} |" for n, k in after), ""]
        (result / "LOG.md").write_text("\n".join(text), encoding="utf-8", newline="\n")
        (result / "results.json").write_text(json.dumps({"tried": rows, "entries": after}, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        print(f"{good} of {len(rows)} as they must")


if __name__ == "__main__":
    main()

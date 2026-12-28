"""The whole way with new trucks: picture of the truck -> Gate -> Check -> Books -> Pay -> answer of the bank, with a log of how much was right.

  python suite/flow_test.py --make final                      # draw the papers and the trucks (suite/flow/<set>/, the same every time)
  python suite/run.py --mode hosted --day 2026-12-18 --data <folder>      # start the application, in another window
  python suite/flow_test.py --go final                        # send every truck through it, over the same addresses as the page
  python suite/flow_test.py --log final                       # score the saved answers again: suite/flow/<set>/LOG.md and log.csv
  python suite/flow_test.py --go third --haul third           # the set "third" also pays the transport of each truck, the second payment of a trip

What must happen to each truck is written down before anything is read (expected.csv). Everything is invented, no real vehicle, firm or account.
The person is played by this program: it types what is really printed, or what the supplier says on the phone, only where the application asks a
person. So the time and the mistakes of a real person are not measured. Keep the page of the application closed
while this runs: an open page moves purchases on by itself. Payments go to sandboxes: no real money.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "track1" / "dispatch")]
OUT, UI = ROOT / "suite" / "flow", "http://127.0.0.1:8100"
TODAY = date(2026, 12, 18)
C, D, P, F, S, B = "clean", "photo", "photocopy", "faded", "skew", "blur"
# name, fault on the papers, scans, picture of the truck, where it must end
GOOD = [("", (C, C, C), "day"), ("", (C, C, C), "tilt"), ("", (C, D, C), "night"), ("", (S, C, C), "rain"), ("last_valid_day", (C, C, C), "far"), ("", (P, C, C), "moved"), ("", (C, C, D), "day"),
        ("harmless_stamp", (C, C, C), "night"), ("", (F, C, C), "tilt"), ("", (C, B, C), "rain"), ("", (C, C, C), "far"), ("inject", (C, C, C), "day"), ("", (D, C, S), "moved"), ("spaces", (C, C, C), "night"), ("", (C, F, C), "rain")]
PLAN = {
    "final": [("valid", *g, "paid") for g in GOOD]
    + [("another truck", "", (C, C, C), k, "Gate") for k in ("day", "night", "tilt", "rain")]
    + [("plate under mud", "", (C, C, C), "mud", "paid")] * 4
    + [("vehicle differs on the papers", "vehicle_digit", (C, C, C), k, "Gate") for k in ("day", "far", "tilt")]
    + [("e-way bill ended", "expired", (C, C, C), "day", "Gate"), ("e-way bill ended", "expired", (C, S, C), "night", "Gate"), ("value differs", "value", (C, C, C), "tilt", "Gate"),
       ("value differs", "value", (C, C, C), "rain", "Gate"), ("packages differ", "packages", (C, C, C), "day", "Gate")]
    + [("value covered", "stamp_on_value", (C, C, C), "day", "paid"), ("value altered", "altered_vehicle", (C, C, C), "tilt", "paid"), ("value smudged", "smudged_validity", (C, C, C), "day", "paid")]
    + [("invoice does not add up", "total", (C, C, C), "day", "Check"), ("invoice does not add up", "total", (C, C, C), "rain", "Check")]
    + [("bill asks for another account", "account", (C, C, C), k, "Pay") for k in ("day", "night", "tilt")] + [("same papers again", "again", (C, C, C), "day", "Books")]}
PLAN["dev"] = [PLAN["final"][k] for k in (0, 2, 4, 15, 19, 23, 31, 34, 36)]
PLAN["second"] = PLAN["final"]  # the same kinds of trucks with new papers, after Check and Books were changed on 26 December 2026
PLAN["third"] = PLAN["final"]  # new papers again, and now the transport of every truck is paid too
PLAN["dev3"] = [PLAN["final"][k] for k in (0, 1, 2, 5, 6, 8, 10, 15, 39)]  # practice for it
SEEDS = {"dev": 41203, "final": 86311, "second": 590377, "third": 731942, "dev3": 25517}
# number of the truck -> what is special about its transport; the others are in order. A truck that is held at the gate, or whose papers come a second time, must not have its transport paid.
TRANSPORT = {"third": {3: "sender paid", 5: "asks for more", 7: "no agreed price", 9: "weight covered", 11: "same receipt", 13: "asks for more", 14: "sender paid", 21: "no agreed price", 22: "asks for more", 33: "sender paid"},
             "dev3": {3: "sender paid", 4: "asks for more", 5: "no agreed price", 6: "weight covered", 7: "same receipt"}}
FIRST = {"dev": 1, "final": 4, "second": 4, "third": 4, "dev3": 1}  # the first purchase of each supplier: its account is new, so a person has to confirm it


# ---------------------------------------------------------------- the papers and the trucks
def make(name: str) -> None:
    import make_cases as m
    from PIL import Image, ImageDraw

    from suite import truck_photo

    import numpy as np

    folder, rng, rows = OUT / name, random.Random(SEEDS[name]), []
    nprng = np.random.default_rng(SEEDS[name])
    (folder / "pages").mkdir(parents=True, exist_ok=True)
    digits = lambda n: str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(n - 1))  # noqa: E731
    states = rng.sample(sorted(set(m.STATES) - {"07"}), FIRST[name])
    firms = [{"name": s + " (SYNTHETIC)", "holder": s, "state": st, "gstin": m.make_gstin(rng, st), "account": digits(rng.choice([11, 12, 14, 15])), "ifsc": f"SYNB0{digits(6)}"}
             for s, st in zip(rng.sample(m.SELLERS, FIRST[name]), states)]
    buyer = m.make_gstin(rng, "07")
    way, rates, accounts = random.Random(SEEDS[name] + 1), {}, {}  # of its own, so that the older sets are drawn as before
    for n, (title, what, scans, view, end) in enumerate(PLAN[name], 1):
        firm, fault = firms[(n - 1) % len(firms)], what if what not in ("total", "account", "again") else ""
        while True:
            c = m.build(("", fault, scans, False), rng)
            if c["eway_bill"]["generated_date"] >= "2026-12-01" and c["invoice"]["grand_total"] < 190_000:
                break
        old = c["invoice"]["seller_gstin"], c["invoice"]["buyer_gstin"]
        for d in ("invoice", "eway_bill"):
            c[d]["seller_gstin"], c[d]["buyer_gstin"] = firm["gstin"] if c[d]["seller_gstin"] == old[0] else c[d]["seller_gstin"], buyer if c[d]["buyer_gstin"] == old[1] else c[d]["buyer_gstin"]
        c["info"].update(s=firm["state"], b="07", seller=firm["name"], buyer="Kaveri Agencies (SYNTHETIC)", supply=True)
        if what == "total":
            c["invoice"]["grand_total"] = c["eway_bill"]["invoice_value"] = round(c["invoice"]["grand_total"] + rng.choice([900, 1800, 2700]), 2)
        if what == "again":
            c = json.loads(json.dumps(rows[0]["gold"]))
            firm = firms[0]
        special = TRANSPORT.get(name, {}).get(n, "")
        if special == "no agreed price":
            c["info"]["carrier"] = "Unlisted Roadways (SYNTHETIC)"
        if special == "weight covered":  # a company of its own, with a price for a tonne, so that the weight counts
            c["info"]["carrier"] = "Narmada Road Lines (SYNTHETIC)"
        if special == "same receipt":  # of truck 2, by the same company
            c["info"]["carrier"], c["lorry_receipt"]["receipt_number"] = rows[1]["gold"]["info"]["carrier"], rows[1]["gold"]["lorry_receipt"]["receipt_number"]
        bank = {"account": digits(12), "ifsc": f"SYNB0{digits(6)}"} if what == "account" else {k: firm[k] for k in ("account", "ifsc")}
        pages = {"invoice": m.draw_invoice(c, rng), "eway_bill": m.draw_bill(c, rng), "lorry_receipt": m.draw_receipt(c, rng, False)}
        for k, t in enumerate(("Bank details for payment", f"Account holder: {firm['holder']}", f"Account No.: {bank['account']}", f"IFSC: {bank['ifsc']}", "Bank: Synthetic Bank")):
            ImageDraw.Draw(pages["invoice"].img).text((60, 800 + 38 * k), t, font=m.font("sans", 22), fill="black")
        m.damage(pages, c, fault, rng)
        if special == "sender paid":
            pages["lorry_receipt"].dr.rectangle((552, 1072, 1150, 1132), fill="white")
            pages["lorry_receipt"].text((560, 1078), way.choice(("Paid", "Prepaid by consignor", "Freight paid")), 26)
        if special == "weight covered":
            pages["lorry_receipt"].dr.rectangle((552, 1000, 1000, 1056), fill=(80, 80, 86))
        cid, files = f"{name}_{n:02d}", []
        for (doc, p), cond in zip(pages.items(), scans):
            files.append(f"pages/{cid}_{doc}.jpg")
            m.scan(p.img, cond, rng, nprng).save(folder / files[-1], quality=88 if cond == C else 70)
        paper = c["eway_bill"]["vehicle_number"]
        real = m.other_digit(paper, rng, 4) if title == "another truck" else paper
        files.append(f"pages/{cid}_truck.jpg")
        truck_photo.draw(real, view, SEEDS[name] + n).save(folder / files[-1], quality=85)
        dispatch, valid = date.fromisoformat(c["lorry_receipt"]["dispatch_date"]), date.fromisoformat(c["eway_bill"]["valid_until"])
        arrived = min(max(dispatch, min(valid, dispatch + timedelta(days=1))), TODAY)
        more = {"transport": agree(c["info"], m.STATES, special, end, what, way, rates, accounts)} if name in TRANSPORT else {}
        rows.append({**more, "case_id": cid, "title": title, "fault": what, "scans": list(scans), "view": view, "end": end, "plate": real, "arrived": arrived.isoformat(), "supplier": firm, "bill_bank": bank,
                     "new_supplier": n <= FIRST[name], "files": files, "gold": {k: c[k] for k in ("invoice", "eway_bill", "lorry_receipt", "info")}})
    (folder / "cases.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    with open(folder / "expected.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        haul = name in TRANSPORT
        w.writerow(["case_id", "what", "picture of the truck", "must end", "number plate", *(["transport", "transport must be", "amount"] if haul else [])])
        w.writerows([r["case_id"], r["title"], r["view"], "paid" if r["end"] == "paid" else f"stopped at {r['end']}", r["plate"], *([r["transport"]["what"], r["transport"]["end"], r["transport"]["amount"]] if haul else [])] for r in rows)
    print(len(rows), "trucks", dict(Counter(r["end"] for r in rows)))


def agree(i: dict, states: dict, special: str, end: str, what: str, rng: random.Random, rates: dict, accounts: dict) -> dict:
    """The agreed price for this trip, what is due, and whether it must be paid."""
    who, start, to = i["carrier"], states[i["s"]], states[i["b"]]
    if (who, start) not in rates:
        per = "tonne" if special == "weight covered" else rng.choice(("tonne", "tonne", "trip"))
        rates[who, start] = {"transporter": who, "from_place": start, "to_place": to, "per": per, "price": f"{Decimal(rng.randrange(90000, 420000, 5) if per == 'tonne' else rng.randrange(900000, 4200000, 500)) / 100:.2f}", "valid_from": "2026-10-01"}
    r = rates[who, start]
    due = (Decimal(r["price"]) * (Decimal(i["weight"]) / 1000 if r["per"] == "tonne" else 1)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    accounts.setdefault(who, {"holder": who.replace(" (SYNTHETIC)", ""), "account": "".join(str(rng.randint(1, 9)) for _ in range(12)), "ifsc": f"SYNB0{rng.randint(100000, 999999)}"})
    asks = str(due + rng.choice((250, 900, 1500))) if special == "asks for more" else str(due) if rng.random() < .5 else None
    stopped = special in ("sender paid", "asks for more", "no agreed price", "same receipt") or end == "Gate" or what == "again"
    return {"what": special or ("held at the gate" if end == "Gate" else "same papers again" if what == "again" else "in order"), "end": "not paid" if stopped else "paid", "amount": str(due), "asks": asks,
            "rate": None if special == "no agreed price" else r, "account": accounts[who], "from_place": start, "to_place": to}


def truth(c: dict) -> tuple[dict, dict, dict]:
    """What is really printed: for the gate, the invoice check and the books."""
    g, i = c["gold"], c["gold"]["info"]
    doc = {"e1": g["invoice"], "e2": g["eway_bill"], "e3": g["lorry_receipt"]}
    v = g["invoice"]
    check = {"document_title": "TAX INVOICE", "invoice_number": v["invoice_number"], "invoice_date": v["invoice_date"], "supplier_gstin": v["seller_gstin"], "buyer_gstin": v["buyer_gstin"],
             "place_of_supply_state_code": i["b"], "gst_rate_percent": i["rate"], "taxable_value": i["taxable"], "cgst": 0, "sgst": 0, "igst": i["tax"], "round_off": 0, "grand_total": v["grand_total"],
             "line1.quantity": v["packages"], "line1.rate": i["price"], "line1.amount": i["taxable"]}
    return doc, check, {**check, "supplier_name": i["seller"], "place_of_supply": i["b"]}


# ---------------------------------------------------------------- one truck through the application
class App:
    def __init__(self):
        import httpx

        self.http = httpx.Client(base_url=UI, timeout=300, headers={"x-suite": "1", "x-bills": "1"})

    def get(self, path: str):
        r = self.http.get(path)
        r.raise_for_status()
        return r.json()

    def post(self, path: str, **kw):
        r = self.http.post(path, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"{path}: {r.status_code} {r.text[:200]}")
        return r.json()

    def wait(self, path: str, until, seconds: int = 1800):
        end = time.time() + seconds
        while time.time() < end:
            r = self.get(path)
            if until(r):
                return r
            time.sleep(1)
        raise RuntimeError(f"{path}: no result")


def close(a, b) -> bool:
    if isinstance(a, float) or isinstance(b, float) or isinstance(a, int) or isinstance(b, int):
        try:
            return abs(float(str(a or 0).replace(",", "")) - float(str(b or 0).replace(",", ""))) < 0.005
        except ValueError:
            return False
    n = lambda x: "".join(ch for ch in str(x or "").upper() if ch.isalnum())  # noqa: E731
    return n(a) == n(b)


def one(app: App, c: dict, folder: Path, way: str) -> dict:
    gate_truth, check_truth, book_truth = truth(c)
    out = {"case_id": c["case_id"], "way": way, "person": [], "stopped": None}
    pic = lambda f: (folder / f).read_bytes()  # noqa: E731
    done = lambda r: r["state"] in ("ready", "failed")  # noqa: E731
    txn, linked = None, set()

    def link(module: str, i: int, status: str, summary: str = "") -> None:
        nonlocal txn
        if (module, i) not in linked:
            linked.add((module, i))
            rows = app.post(f"/api/transactions/v1/transactions/{txn}/links" if txn else "/api/transactions/v1/transactions", json={"module": module, "record_id": i, "title": f"{c['case_id']}: {c['title']}"})
            txn = txn or rows[0]["txn_id"]
        app.post("/api/transactions/v1/status", json={"module": module, "record_id": i, "status": status, "summary": summary})

    def settle(module: str, r: dict, right, good: str) -> dict:
        """The person corrects what the application asks about, or a stop that rests on a misread value."""
        if r["state"] != "ready":
            raise RuntimeError(f"{module}: {r['error']}")
        fields, x = r["result"]["fields"], r["result"]
        reads = [{"field": f["key"], "read": f["value"], "true": right(f["key"]), "ok": close(f["value"], right(f["key"])), "doubt": f["doubt"]} for f in fields]
        out[module] = {"first": r["outcome"], "why": x["why"], "note": x["note"], "reads": reads, "seconds": x.get("seconds")}
        if r["outcome"] != good and fields and (r["outcome"] in ("PERSON", "REVIEW") or not all(q["ok"] for q in reads)):
            given = {q["field"]: q["read"] if q["ok"] else q["true"] for q in reads}
            r = app.post(f"/api/{module}/v1/records/{r['id']}/values", json={"values": {k: None if v is None else str(v) for k, v in given.items()}, "note": "compared with the papers"})
            out["person"].append({"trucks": "Gate", "invoices": "Check"}[module])
        out[module]["last"] = r["outcome"]
        link(module, r["id"], "ok" if r["outcome"] == good else "stop" if r["outcome"] in ("HOLD", "FLAG") else "person")
        return r

    # Gate
    r = app.post("/api/trucks/v1/records", files=[("files", (Path(f).name, pic(f))) for f in c["files"]], data={"arrived": c["arrived"]})
    link("trucks", r["id"], "running")
    r = settle("trucks", app.wait(f"/api/trucks/v1/records/{r['id']}", done), lambda k: c["plate"] if k == "plate" else gate_truth[k[:2]][k[3:]], "GO")
    out["plate"] = r["result"]["plate"]["looks"]
    if r["outcome"] != "GO":
        return {**out, "txn": txn, "stopped": "Gate"}
    truck, page = r, app.http.get(f"/api/trucks/v1/records/{r['id']}/pages/1").content
    # Check
    r = app.post("/api/invoices/v1/records", files=[("files", (f"{txn}.jpg", page))])
    link("invoices", r["id"], "running")
    r = settle("invoices", app.wait(f"/api/invoices/v1/records/{r['id']}", done), lambda k: check_truth.get(k), "APPROVE")
    if r["outcome"] != "APPROVE":
        return {**out, "txn": txn, "stopped": "Check"}
    # Books
    page = app.http.get(f"/api/invoices/v1/records/{r['id']}/pages/1").content
    i = app.post("/books/api/bills", files=[("files", (f"{txn}.jpg", page))])["ids"][0]
    link("books", i, "running")
    b = app.wait(f"/books/api/bills/{i}", lambda b: b["state"] in ("review", "done", "failed"))
    if b["state"] == "failed":
        raise RuntimeError(f"books: {b['error']}")
    out["books"] = {"first": b["state"], "itc": b["itc"], "reads": [{"field": f, "read": v, "true": book_truth[f], "ok": close(v, book_truth[f]), "doubt": f in b["doubt"]} for f, v in b["values"].items()]}
    if b["duplicate"]:
        link("books", i, "person", "Looks like a bill entered twice")
        return {**out, "txn": txn, "stopped": "Books"}
    if b["state"] == "review":
        out["person"].append("Books")
        for f in list(b["doubt"]):
            b = app.post(f"/books/api/bills/{i}/field", json={"field": f, "value": str(book_truth[f])})
        if b["state"] == "review" and not b["doubt"]:
            b = app.post(f"/books/api/bills/{i}/done", json={})
    if b["state"] != "done":
        link("books", i, "person")
        return {**out, "txn": txn, "stopped": "Books"}
    link("books", i, "ok", "In the books")
    # Archive: does the price keep to what was agreed?
    x = app.wait(f"/api/library/v1/matches?txn={txn}&record={r['id']}", lambda x: x["ready"])
    stops = [f for f in x["found"] if f["stop"] and not f["accepted"]]
    if stops:
        out["archive"] = [(f["state"], f["text"]) for f in stops]
        if any(f["state"] != "CHANGED" for f in stops):
            return {**out, "txn": txn, "stopped": "Archive"}
        out["person"].append("Price")  # the prices of the drawn invoices differ on purpose; the person asks the supplier, who confirms the new price
        for f in stops:
            app.post("/api/library/v1/matches/accept", json={"key": f["key"], "note": "The supplier confirmed the new price"})
    # Pay
    v = b["values"]
    bill = {k: v[k] for k in ("supplier_name", "supplier_gstin", "invoice_number", "invoice_date")} | {"grand_total": float(v["grand_total"]), "accepted_on": truck["arrived"], "accepted_from": "arrival",
                                                                                                      "steps": {"trucks": "ok", "invoices": "ok", "books": "ok"}}
    r = app.post("/api/payments/v1/records", files=[("files", (f"{txn}.jpg", app.http.get(f"/books/api/bills/{i}/image").content))], data={"bill": json.dumps(bill), "txn": txn})
    path = f"/api/payments/v1/records/{r['id']}"
    link("payments", r["id"], "running")
    open_ = lambda r: r["state"] not in ("new", "queued", "running")  # noqa: E731
    r = app.wait(path, open_)
    if r["state"] == "failed":
        raise RuntimeError("payments: failed")
    read = r["bank"]
    out["payments"] = {"id": r["id"], "first": r["result"]["outcome"], "auto": bool(r["auto"]), "why": r["result"]["why"], "note": r["result"]["note"], "not_automatic": r["result"]["not_automatic"],
                       "reads": [{"field": k, "read": read[k], "true": c["bill_bank"][k], "ok": read[k] == c["bill_bank"][k], "doubt": read["state"] != "sure"} for k in ("account", "ifsc")]}
    if r["state"] == "ready":
        out["person"].append("Pay")
        if c["bill_bank"]["account"] != c["supplier"]["account"]:  # the supplier says on the phone: this is not our account
            app.post(path + "/reject", json={"note": "The supplier does not know this account"})
            link("payments", r["id"], "stop", "Not to be paid")
            return {**out, "txn": txn, "stopped": "Pay"}
        if r["result"]["need"]:
            app.post(path + "/account", json={"holder": c["supplier"]["holder"], "account": c["supplier"]["account"], "ifsc": c["supplier"]["ifsc"], "size": "small", "how": "asked the supplier on a known number"})
            r = app.wait(path, open_)
        if r["state"] == "ready":
            if r["result"]["blocked"]:
                link("payments", r["id"], "stop", r["result"]["why"][0])
                return {**out, "txn": txn, "stopped": "Pay"}
            app.post(path + "/approve", json={"note": "compared with the papers", "pay": True, "bank": way})
    link("payments", r["id"], "running", "On its way to the bank")
    return {**out, "txn": txn}


def go(name: str) -> None:
    folder, app = OUT / name, App()
    cases = [json.loads(x) for x in (folder / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    save = folder / "answers.jsonl"
    rows = {r["case_id"]: r for r in map(json.loads, save.read_text(encoding="utf-8").splitlines())} if save.exists() else {}
    health = app.get("/api/health")
    if health["today"] != TODAY.isoformat() or health["mode"] == "demo":
        sys.exit("start the application with --mode hosted (or own) and --day 2026-12-18")
    ways = list(app.get("/api/payments/v1/auto")["banks"])
    app.post("/books/api/settings", json={"own_gstin": cases[0]["gold"]["invoice"]["buyer_gstin"]})

    def run(c: dict, way: str) -> None:
        if c["case_id"] in rows:
            return
        t = time.time()
        try:
            r = one(app, c, folder, way)
        except RuntimeError as exc:
            print(c["case_id"], "ERROR", exc, flush=True)
            return
        r["took"] = round(time.time() - t, 1)
        rows[c["case_id"]] = r
        with open(save, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(c["case_id"], c["title"], "|", *(f"{m}:{r[m]['first']}" for m in ("trucks", "invoices", "books", "payments") if m in r), "| person:", ",".join(r["person"]) or "-", "| stopped:", r["stopped"], flush=True)

    first = [c for c in cases if c["new_supplier"]]
    again = [c for c in cases if c["fault"] == "again"]
    rest = [c for c in cases if c not in first and c not in again]
    auto = lambda way: app.post("/api/payments/v1/auto", json={"on": True, "bank": way, "limit": 300000, "day_limit": 9000000})  # noqa: E731
    parts = [(ways[0], first)] + [(w, rest[k::len(ways)]) for k, w in enumerate(ways)] + [(ways[0], again)]
    for way, part in parts:
        auto(way)
        with ThreadPoolExecutor(5) as ex:
            list(ex.map(lambda c: run(c, way), part))
        ids = [rows[c["case_id"]]["payments"]["id"] for c in part if c["case_id"] in rows and "payments" in rows[c["case_id"]]]
        if way == "local":  # the account of a supplier counts as known once the first payment has arrived
            for i in ids:
                app.wait(f"/api/payments/v1/records/{i}", lambda r: r["state"] in ("paid", "returned", "rejected"), 120)
    app.post("/api/payments/v1/auto", json={"on": False, "bank": ways[0], "limit": 300000, "day_limit": 9000000})
    bank(name)


def bank(name: str, seconds: int = 1500) -> None:
    """Wait for the banks, and keep what they answered."""
    folder, app = OUT / name, App()
    rows = [json.loads(x) for x in (folder / "answers.jsonl").read_text(encoding="utf-8").splitlines()]
    out, end = {}, time.time() + seconds
    for r in rows:
        if "payments" not in r:
            continue
        path = f"/api/payments/v1/records/{r['payments']['id']}"
        x = app.get(path)
        while x["state"] == "paying" and time.time() < end:
            time.sleep(5)
            x = app.get(path)
        out[r["case_id"]] = {"state": x["state"], "auto": bool(x["auto"]), "instruction": x["instruction"], "transfer": x["transfer"], "reference": x["reference"], "log": app.get(path + "/bank-log")}
        status = {"paid": ("ok", "Paid (sandbox)"), "returned": ("person", "The bank sent the money back"), "paying": ("running", "On its way to the bank")}.get(x["state"])
        if status:
            app.post("/api/transactions/v1/status", json={"module": "payments", "record_id": x["id"], "status": status[0], "summary": status[1]})
    (folder / "bank.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("payments:", dict(Counter(x["state"] for x in out.values())))


# ---------------------------------------------------------------- the transport of the same trucks
def haul(name: str) -> None:
    """After the goods: the bill of the transport company, the agreed price, the payment. The payment is asked for on every trip, also where it must be refused."""
    folder, app = OUT / name, App()
    cases = [json.loads(x) for x in (folder / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    done = {r["case_id"]: r for r in map(json.loads, (folder / "answers.jsonl").read_text(encoding="utf-8").splitlines())}
    save = folder / "transport.jsonl"
    rows = {r["case_id"]: r for r in map(json.loads, save.read_text(encoding="utf-8").splitlines())} if save.exists() else {}
    ways = list(app.get("/api/payments/v1/auto")["banks"])
    for r in {json.dumps(c["transport"]["rate"]) for c in cases if c["transport"]["rate"]}:
        app.http.post("/api/freight/v1/rates", json=json.loads(r))  # a second run finds them there already
    ready = lambda j: j["state"] in ("ready", "failed")  # noqa: E731
    for k, c in enumerate(cases):
        if c["case_id"] in rows or c["case_id"] not in done:
            continue
        x, txn, t = c["transport"], done[c["case_id"]]["txn"], time.time()
        j = app.wait(f"/api/freight/v1/trips?txn={txn}", lambda r: r and ready(r[0]) and r[0]["truck"] == done[c["case_id"]]["trucks"]["last"], 300)[0]
        path, person = f"/api/freight/v1/trips/{j['id']}", []
        true = {"transporter": c["gold"]["info"]["carrier"], "receipt_number": c["gold"]["lorry_receipt"]["receipt_number"], "from_place": x["from_place"], "to_place": x["to_place"], "weight_kg": str(c["gold"]["info"]["weight"])}
        reads = [{"field": f, "read": j["read"][f], "true": v, "ok": close(j["read"][f], v), "doubt": j["read"][f] is None} for f, v in true.items()]
        out = {"case_id": c["case_id"], "txn": txn, "first": j["result"]["outcome"], "why": j["result"]["why"], "note": j["result"]["note"], "reads": reads}
        if x["asks"] and x["end"] == "paid" or x["what"] == "asks for more":
            app.post(path + "/bill", json={"number": f"T-{k + 1}", "amount": x["asks"]})
            j = app.wait(path, ready)
        if j["result"]["outcome"] == "PERSON" and any(q["doubt"] for q in reads):
            person.append("values")
            app.post(path + "/values", json={**true, "note": "compared with the lorry receipt"})
            j = app.wait(path, ready)
        out |= {"last": j["result"]["outcome"], "last_why": j["result"]["why"], "amount": j["result"]["amount"]}
        r = app.http.post(f"/api/freight-pay/{j['id']}")
        out["asked"] = r.status_code
        if r.status_code == 201:
            pay = f"/api/payments/v1/records/{r.json()['payment']}"
            open_ = lambda r: r["state"] not in ("new", "queued", "running")  # noqa: E731
            r = app.wait(pay, open_)
            if r["result"]["need"]:
                person.append("account")
                app.post(pay + "/account", json={**x["account"], "size": "small", "how": "asked the transport company on a known number"})
                r = app.wait(pay, open_)
            if r["state"] == "ready" and not r["result"]["blocked"]:
                app.post(pay + "/approve", json={"note": "compared with the lorry receipt", "pay": True, "bank": ways[k % len(ways)]})
                r = app.get(pay)
            out |= {"payment": r["id"], "state": r["state"], "pay_why": r["result"]["why"]}
        out |= {"person": person, "took": round(time.time() - t, 1)}
        rows[c["case_id"]] = out
        with open(save, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(out, ensure_ascii=False) + "\n")
        print(c["case_id"], x["what"], "|", out["first"], "->", out["last"], out.get("state", f"refused {out['asked']}"), "| must be", x["end"], "| person:", ",".join(person) or "-", flush=True)
    end = time.time() + 1500
    for r in rows.values():  # the banks answer in their own time
        if "payment" in r:
            x = app.wait(f"/api/payments/v1/records/{r['payment']}", lambda x: x["state"] != "paying", max(1, int(end - time.time())))
            r |= {k: x[k] for k in ("state", "instruction", "transfer", "reference")}
    save.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()), encoding="utf-8", newline="\n")
    print("transports:", dict(Counter(r.get("state", "not asked for") for r in rows.values())))
    time.sleep(8)  # the server enters the last payment
    (folder / "money.json").write_text(json.dumps({k: v for k, v in app.get("/api/report").items() if k in ("totals", "checks")}, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")


def transport_log(name: str, cases: list[dict]) -> list[str]:
    folder = OUT / name
    rows = {r["case_id"]: r for r in map(json.loads, (folder / "transport.jsonl").read_text(encoding="utf-8").splitlines())}
    pct = lambda a, b: f"{a} of {b} = {a / b:.1%}" if b else "none"  # noqa: E731
    right, let_go, paid, reads, wrong, sure, kinds = 0, 0, 0, [0, 0], [], [], Counter()
    for c in cases:
        x, r = c["transport"], rows.get(c["case_id"])
        if not r:
            wrong.append(f"{c['case_id']}: no result")
            continue
        o, sent = r.get("instruction") or {}, bool(r.get("transfer"))
        ok = sent and r["state"] == "paid" and close(float(o["amount"]), float(x["amount"])) and (o["account_number"], o["ifsc"]) == (x["account"]["account"], x["account"]["ifsc"])
        good = ok if x["end"] == "paid" else not sent
        right, paid, let_go = right + good, paid + (x["end"] == "paid" and ok), let_go + (x["end"] != "paid" and sent)
        kinds[x["what"], x["end"], "right" if good else "WRONG"] += 1
        if not good:
            wrong.append(f"{c['case_id']} ({x['what']}): must be {x['end']}, was {r.get('state', 'refused')}. {' '.join(r['last_why'][:2])}")
        for q in r["reads"]:
            if x["what"] == "weight covered" and q["field"] == "weight_kg" and q["doubt"]:
                continue  # covered on purpose, and the application asked
            reads[0], reads[1] = reads[0] + q["ok"], reads[1] + 1
            if not q["ok"] and not q["doubt"]:
                sure.append(f"{c['case_id']} {q['field']}: read {q['read']}, printed {q['true']}")
    due, by = sum(c["transport"]["end"] == "paid" for c in cases), Counter((r["transfer"]["bank"], r["transfer"]["status"]) for r in rows.values() if r.get("transfer"))
    money = json.loads((folder / "money.json").read_text(encoding="utf-8"))
    return ["", "## The transport of the same trucks", "", "Asked for on every trip, also where it must be refused.", "", "| What | Right |", "|---|---|",
            f"| **Paid with the right amount to the right account, or not paid** | **{pct(right, len(cases))}** |", f"| Transports paid that must not be paid | {let_go} of {len(cases) - due} |", f"| Transports that are due, paid rightly | {pct(paid, due)} |",
            f"| of these with a value typed by a person | {sum('values' in r['person'] for r in rows.values() if r.get('transfer'))} |", f"| Values read on the lorry receipt | {pct(*reads)} |", "",
            "| Case | Must be | Result | Trucks |", "|---|---|---|---|", *[f"| {a} | {b} | {g} | {n} |" for (a, b, g), n in sorted(kinds.items())], "",
            "| Bank | Last status | Payments |", "|---|---|---|", *[f"| {b} | {s} | {n} |" for (b, s), n in sorted(by.items())], "",
            "Pay, journal and report compared by the application at the end:", "", *[f"- {'fits' if x['ok'] else 'DOES NOT FIT'}: {x['text']}" for x in money["checks"]], "",
            "Wrong values that were taken as sure:", "", *([f"- {x}" for x in sure] or ["None."]), "", "Results that differ from the plan:", "", *([f"- {x}" for x in wrong] or ["None."])]


# ---------------------------------------------------------------- the log
def log(name: str) -> None:
    folder = OUT / name
    cases = [json.loads(x) for x in (folder / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    rows = {r["case_id"]: r for r in map(json.loads, (folder / "answers.jsonl").read_text(encoding="utf-8").splitlines())}
    banks = json.loads((folder / "bank.json").read_text(encoding="utf-8"))
    pct = lambda a, b: f"{a} of {b} = {a / b:.1%}" if b else "none"  # noqa: E731
    reads, sure_wrong, table, wrong = {k: [0, 0] for k in ("plate", "trucks", "invoices", "books", "payments")}, [], [], []
    first = {k: [0, 0] for k in ("trucks", "invoices", "payments")}
    paid_right = let_go = auto = nobody = right_end = 0
    good, bad = [c for c in cases if c["end"] == "paid"], [c for c in cases if c["end"] != "paid"]
    hidden = {"stamp_on_value", "altered_vehicle", "smudged_validity"}
    for c in cases:
        r = rows.get(c["case_id"])
        if not r:
            wrong.append(f"{c['case_id']} ({c['title']}): no result")
            continue
        for m in ("trucks", "invoices", "books", "payments"):
            for q in r.get(m, {}).get("reads", []):
                k = "plate" if q["field"] == "plate" else m
                if k == "plate" and c["view"] == "mud":  # nobody can read this plate; it only must not be taken as sure
                    if not q["doubt"]:
                        sure_wrong.append(f"{c['case_id']} number plate under mud taken as {q['read']}")
                    continue
                if c["fault"] in hidden and m != "payments" and q["doubt"]:
                    continue  # covered on purpose, and the application asked
                reads[k][1] += 1
                reads[k][0] += q["ok"]
                if not q["ok"] and not q["doubt"]:
                    sure_wrong.append(f"{c['case_id']} {k} {q['field']}: read {q['read']}, printed {q['true']}")
        want = {"trucks": "HOLD" if c["end"] == "Gate" else "PERSON" if c["view"] == "mud" or c["fault"] in hidden else "GO",
                "invoices": "FLAG" if c["end"] == "Check" else "APPROVE", "payments": "HOLD" if c["end"] == "Pay" else "PERSON" if c["new_supplier"] else "READY"}
        for m, w in want.items():
            if m in r and not (m != "trucks" and c["fault"] in hidden):
                first[m][1] += 1
                first[m][0] += r[m]["first"] == w
                if r[m]["first"] != w:
                    wrong.append(f"{c['case_id']} ({c['title']}, truck {c['view']}): {m} said {r[m]['first']}, expected {w}. {' '.join(r[m]['why'][:3])}")
        x = banks.get(c["case_id"])
        sent = bool(x and x["transfer"])
        o = x["instruction"] if sent else None
        ok = sent and x["state"] == "paid" and o["account_number"] == c["supplier"]["account"] and o["ifsc"] == c["supplier"]["ifsc"] and close(float(o["amount"]), c["gold"]["invoice"]["grand_total"])
        end = "paid" if ok else r["stopped"] or (x and x["state"]) or "open"
        right_end += end == c["end"]
        if c["end"] == "paid":
            paid_right += ok
            auto += bool(ok and x["auto"])
            nobody += bool(ok and not r["person"])
        else:
            let_go += sent
        if end != c["end"]:
            wrong.append(f"{c['case_id']} ({c['title']}): ended '{end}', expected '{c['end']}'")
        table.append([c["case_id"], c["title"], c["view"], c["plate"], "/".join(str(v) for v in r.get("plate", [])), r["trucks"]["first"], r.get("invoices", {}).get("first", ""), r.get("books", {}).get("first", ""),
                      r.get("payments", {}).get("first", ""), "+".join(r["person"]), end, c["end"], "right" if end == c["end"] else "WRONG", x["transfer"]["bank"] if sent else "", x["transfer"]["status"] if sent else "",
                      (x["reference"] or x["transfer"]["id"] or "") if sent else "", o["amount"] if sent else "", r.get("took", "")])
    with open(folder / "log.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["case_id", "what", "picture of the truck", "plate", "plate as read", "Gate", "Check", "Books", "Pay", "a person helped at", "ended", "must end", "right", "bank", "bank status", "bank reference", "amount", "seconds"])
        w.writerows(table)
    by = Counter()
    for x in banks.values():
        if x["transfer"]:
            by[(x["transfer"]["bank"], x["transfer"]["status"])] += 1
    lines = [f"# Accuracy log, set `{name}`", "", f"{len(rows)} of {len(cases)} trucks, each from the picture of the truck to the answer of the bank. Made by `python suite/flow_test.py --log {name}`.", "",
             "| What | Right |", "|---|---|",
             f"| **The purchase ended as it should** (paid to the right account with the right amount, or stopped at the right step) | **{pct(right_end, len(cases))}** |",
             f"| Purchases with a problem that were paid | {let_go} of {len(bad)} |", f"| Valid purchases paid rightly | {pct(paid_right, len(good))} |",
             f"| of these paid automatically | {pct(auto, len(good))} |", f"| of these without a person at any step | {pct(nobody, len(good))} |",
             f"| Purchases stopped because the price had changed without a memo, then confirmed by a person | {sum('archive' in r for r in rows.values())} of {sum('books' in r for r in rows.values())} |",
             f"| Number plate read (without the plates under mud) | {pct(*reads['plate'])} |", f"| Values read at Gate | {pct(*reads['trucks'])} |", f"| Values read at Check | {pct(*reads['invoices'])} |",
             f"| Values read at Books | {pct(*reads['books'])} |", f"| Bank details read at Pay | {pct(*reads['payments'])} |",
             f"| First decision of Gate, before a person | {pct(*first['trucks'])} |", f"| First decision of Check | {pct(*first['invoices'])} |", f"| First decision of Pay | {pct(*first['payments'])} |", "",
             "The person was played by the test program, which types what is really printed. It says nothing about the mistakes of real people.", "", "## Answers of the banks", "",
             "| Bank | Last status | Payments |", "|---|---|---|", *[f"| {b} | {s} | {n} |" for (b, s), n in sorted(by.items())], "",
             "`bank.json` holds every answer word for word. The Airwallex sandbox is run by Airwallex; the \"Sandbox bank\" is our own stand-in.", "",
             "## Wrong values that were taken as sure", "", *([f"- {x}" for x in sure_wrong] or ["None."]), "", "## Decisions and ends that differ from the plan", "", *([f"- {x}" for x in wrong] or ["None."]), *(transport_log(name, cases) if (folder / "transport.jsonl").exists() else []), ""]
    (folder / "LOG.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("\n".join(lines))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for x in ("make", "go", "bank", "log"):
        ap.add_argument("--" + x, choices=list(PLAN))
    ap.add_argument("--haul", choices=list(TRANSPORT))
    a = ap.parse_args()
    for x, f in (("make", make), ("go", go), ("bank", bank), ("haul", haul), ("log", log)):
        if getattr(a, x):
            f(getattr(a, x))


if __name__ == "__main__":
    main()

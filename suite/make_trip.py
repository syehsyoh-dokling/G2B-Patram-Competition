"""One whole trip for the demo: the papers a phone sends, and two pictures of the gate. Everything is drawn; names, numbers and the bank are invented.

  python suite/make_trip.py            (after make_samples.py) draws suite/samples/trip_papers.pdf, gate_1.jpg (the truck of these papers) and gate_2.jpg (a truck without papers)
  python suite/make_trip.py --answers  runs the trip once through the real application with the hosted Patram and saves the new answers for the demo
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track1" / "dispatch"), str(ROOT)]
OUT, DAY = ROOT / "suite" / "samples", "2026-12-18"
TRUCK, STRANGER = "MH19CB4071", "GJ05HK7723"
CASE = {"invoice": {"document_title": "TAX INVOICE", "invoice_number": "SYN/26-27/3017", "invoice_date": "2026-12-16", "seller_gstin": "27ZZZFX4208G6ZD", "buyer_gstin": "24ZZZFJ9904E4ZQ", "packages": 64, "grand_total": 189732.67},
        "eway_bill": {"document_title": "E-WAY BILL", "bill_number": "418827305164", "generated_date": "2026-12-17", "valid_until": "2026-12-19", "distance_km": 380, "invoice_number": "SYN/26-27/3017", "invoice_date": "2026-12-16",
                      "seller_gstin": "27ZZZFX4208G6ZD", "buyer_gstin": "24ZZZFJ9904E4ZQ", "invoice_value": 189732.67, "vehicle_number": TRUCK},
        "lorry_receipt": {"document_title": "LORRY RECEIPT", "receipt_number": "LR-41776", "dispatch_date": "2026-12-17", "vehicle_number": TRUCK, "invoice_number": "SYN/26-27/3017", "bill_number": "418827305164", "packages": 64},
        "info": {"goods": "Steel fasteners", "hsn": "7318", "rate": 18, "price": 2512.35, "taxable": 160790.40, "tax": 28942.27, "km": 380, "s": "27", "b": "24", "seller": "Konkan Supplies (SYNTHETIC)", "buyer": "Tapti Wholesale (SYNTHETIC)",
                 "carrier": "Sahyadri Roadlines (SYNTHETIC)", "weight": 1152, "spaces": True, "supply": True}}
ROWS = [{"module": "trip", "file": "trip_papers.pdf", "title": "Papers from a phone"}, {"module": "gate", "file": "gate_1.jpg", "title": "The truck of these papers"}, {"module": "gate", "file": "gate_2.jpg", "title": "A truck without papers"}]


def draw() -> None:
    import make_cases as m

    from suite import truck_photo

    def bank_details(img, account: str, ifsc: str):  # as in make_samples.py
        d = ImageDraw.Draw(img)
        for k, line in enumerate(("Bank details for payment", "Account holder: Konkan Supplies", f"Account No.: {account}", f"IFSC: {ifsc}", "Bank: Synthetic Bank")):
            d.text((60, 800 + 38 * k), line, font=m.font("sans", 22), fill="black")
        return img

    rng = random.Random(11)
    pages = [bank_details(m.draw_invoice(CASE, rng).img, "990200117284821", "SYNB0004208"), m.draw_bill(CASE, rng).img, m.draw_receipt(CASE, rng, False).img]
    pages[0].save(OUT / ROWS[0]["file"], save_all=True, append_images=pages[1:], resolution=150, quality=90)
    for name, number, view, seed, at in (("gate_1.jpg", TRUCK, "day", 21, "2026:12:18 09:12:33"), ("gate_2.jpg", STRANGER, "tilt", 34, "2026:12:18 10:40:05")):
        im = truck_photo.draw(number, view, seed).convert("RGB")
        exif = Image.Exif()
        exif.get_ifd(0x8769)[0x9003] = at  # as a phone writes it
        im.save(OUT / name, quality=90, exif=exif)
    index = json.loads((OUT / "index.json").read_text(encoding="utf-8"))
    (OUT / "index.json").write_text(json.dumps([x for x in index if x["module"] not in ("trip", "gate")] + ROWS, indent=1), encoding="utf-8", newline="\n")
    print("drawn")


def walk(url: str) -> dict:
    """The trip, with the same calls as the page and the app. -> what came out at each step"""
    c, out = httpx.Client(base_url=url, headers={"x-suite": "1", "x-bills": "1"}, timeout=300), {}

    def get(path: str):
        return c.get(path).raise_for_status().json()

    def post(path: str, **kw):
        return c.post(path, **kw).raise_for_status().json()

    def until(path: str, ok, seconds: int = 240):
        end = time.time() + seconds
        while not ok(got := get(path)):
            if time.time() > end:
                raise TimeoutError(f"{path}: {str(got)[:400]}")
            time.sleep(0.5)
        return got

    done = lambda r: r["state"] not in ("new", "queued", "running", "reading")  # noqa: E731
    post("/api/inbox/v1/phone", files=[("files", ("trip_papers.pdf", (OUT / "trip_papers.pdf").read_bytes()))], data={"who": "Gate 1", "note": TRUCK, "key": "trip"})
    item = next(x for x in until("/api/inbox/v1/items", lambda r: any(x["channel"] == "phone" and x["state"] in ("ready", "unclear") and x["vehicles"] is not None for x in r)) if x["channel"] == "phone")
    out["kinds"], out["vehicles"] = item["kinds"], item["vehicles"]
    txn = out["txn"] = post(f"/api/start/{item['id']}", json={"ahead": True})["txn_id"]
    links = lambda: {x["module"]: x["record_id"] for x in get(f"/api/transactions/v1/transactions/{txn}")}  # noqa: E731
    truck = f"/api/trucks/v1/records/{links()['trucks']}"
    r = until(truck, done)
    out["before"] = (r["outcome"], r["arrived"], r["result"]["note"])
    p = next(x for x in until("/api/passes/v1/passes", lambda r: any(x["txn"] == txn and x["mails"] and all(m["state"] not in ("queued", "sending") for m in x["mails"]) for x in r)) if x["txn"] == txn)
    out["mail"] = (p["text"], p["written"], sorted(m["state"] for m in p["mails"]))
    post("/api/camera/v1/photos", files=[("files", (n, (OUT / n).read_bytes())) for n in ("gate_1.jpg", "gate_2.jpg")], data={"source": "Phone Gate 1"})
    r = until(truck, lambda r: r["arrived"] != "ahead")
    out["after"] = (r["outcome"], r["arrived"], r["result"]["plate"]["value"], r["result"]["note"])
    until("/api/camera/v1/sightings", lambda r: all(x["state"] not in ("asking", "reading") for x in r))
    log = until(f"/api/arrivals?since={DAY}&until={DAY}", lambda x: all(r["state"] != "running" for r in x["rows"]) and any(r["trips"] for r in x["rows"]))
    out["log"] = [(x["at"], x["plate"], x["state"], [t["txn_id"] for t in x["trips"]]) for x in log["rows"]]
    out["report"] = post(f"/api/arrivals/report?since={DAY}&until={DAY}")
    # the page carries the bill on: invoice check, books, payment
    join = lambda module, i: post(f"/api/transactions/v1/transactions/{txn}/links", json={"module": module, "record_id": i})  # noqa: E731
    i = post("/api/invoices/v1/records", files={"files": (f"{txn}.jpg", c.get(truck + "/pages/1").content)})["id"]
    join("invoices", i)
    out["invoice"] = until(f"/api/invoices/v1/records/{i}", done)["outcome"]
    b = post("/books/api/bills", files={"files": (f"{txn}.jpg", c.get(f"/api/invoices/v1/records/{i}/pages/1").content)})["ids"][0]
    join("books", b)
    bill = until(f"/books/api/bills/{b}", done)
    out["books"], v = (bill["state"], bill["doubt"]), bill["values"]
    body = {k: v[k] for k in ("supplier_name", "supplier_gstin", "invoice_number", "invoice_date")} | {"grand_total": v["grand_total"] and float(v["grand_total"]), "accepted_on": r["arrived"], "accepted_from": "arrival", "steps": {"trucks": "ok", "invoices": "ok", "books": "ok"}}
    until(f"/api/library/v1/matches?txn={txn}&record={i}", lambda r: r["ready"])
    y = post("/api/payments/v1/records", files={"files": (f"{txn}.jpg", c.get(f"/books/api/bills/{b}/image").content)}, data={"bill": json.dumps(body), "txn": txn})["id"]
    join("payments", y)
    pay = until(f"/api/payments/v1/records/{y}", done)
    out["payment"] = (pay["state"], pay["result"] and pay["result"]["outcome"], pay["result"] and pay["result"]["note"])
    out["diary"] = [(e["kind"], e["text"]) for e in get(f"/api/transactions/v1/transactions/{txn}/events")]
    return out


def answers() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data:
        p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted", "--no-login", "--samples", "--day", DAY, "--data", data, "--port", "8300"], cwd=ROOT, env=dict(os.environ))
        try:
            for _ in range(240):
                try:
                    h = httpx.get("http://127.0.0.1:8300/api/health", timeout=2).json()
                    if all(m["ok"] for m in h["modules"].values()):
                        break
                except (httpx.HTTPError, ValueError):
                    pass
                time.sleep(0.5)
            httpx.post("http://127.0.0.1:8300/api/company", json={"name": "Tapti Wholesale"}, headers={"x-suite": "1"}).raise_for_status()  # its name stands in the mail, as in the demo
            for k, v in walk("http://127.0.0.1:8300").items():
                print(k, v, flush=True)
        finally:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
            else:
                p.terminate()
                p.wait(20)
        new, demo = Path(data) / "patram" / "answers.jsonl", ROOT / "suite" / "demo_answers.jsonl"
        have = {json.loads(x)["key"] for x in demo.read_text(encoding="utf-8").splitlines()}
        rows = [x for x in new.read_text(encoding="utf-8").splitlines() if json.loads(x)["key"] not in have] if new.exists() else []
        with open(demo, "a", encoding="utf-8", newline="\n") as fh:
            fh.writelines(x + "\n" for x in rows)
        print(len(rows), "answers added")


if __name__ == "__main__":
    answers() if "--answers" in sys.argv else draw()

"""A purchase order from its upload to the payment, once through the real application with the hosted Patram; the answers are saved for the demo. Synthetic papers only.

  python suite/make_orders_answers.py --draw     # draws suite/samples/purchase_order.pdf and purchase_order_format.pdf
  python suite/make_orders_answers.py            # about 40 calls; adds new answers to suite/demo_answers.jsonl
  python suite/make_orders_answers.py --mail     # the same order as the copy of a mail to the vendor, about 10 calls

The order for Konkan Supplies is read and confirmed, a sample of a form is read, truck 1 brings exactly what was ordered, and a second truck of the same order is stopped because the order is for one delivery.
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
SAMPLES, PORT = ROOT / "suite" / "samples", 8340
ORDER = {"id": "sample", "kind": "po", "layout": 0, "scan": "clean", "days": 2, "town": ["Nashik, Maharashtra (27)", "Surat, Gujarat (24)"], "lines": [{"description": "Steel fasteners", "hsn": "7318", "quantity": "80", "unit": "PKG", "rate": "3313.64", "gst": "18", "amount": "265091.20"}],
         "values": {"order_number": "PO/26-27/0418", "order_date": "2026-12-01", "vendor_name": "Konkan Supplies (SYNTHETIC)", "vendor_gstin": "27ZZZFX4208G6ZD", "buyer_name": "Tapti Wholesale (SYNTHETIC)", "buyer_gstin": "24ZZZFJ9904E4ZQ", "delivery_date": "2026-12-15", "payment_terms": "30 days from receipt of material", "grand_total": "312807.62"}}


def draw() -> None:
    from suite.measure_orders import picture

    picture(ORDER, random.Random(3)).save(SAMPLES / "purchase_order.pdf", resolution=150, quality=90)
    form = {**ORDER, "layout": 2, "values": {**ORDER["values"], "order_number": "TW/PUR/____", "vendor_name": "Name of supplier"}}
    picture(form, random.Random(4)).save(SAMPLES / "purchase_order_format.pdf", resolution=150, quality=90)


def mail(c: httpx.Client) -> None:
    import time

    x = []
    for _ in range(300):
        time.sleep(0.5)
        try:
            if not x and c.get("/api/health").json()["modules"]["orders"]["ok"]:
                x = [c.post("/api/inbox/v1/sample-order").raise_for_status().json()]
            got = c.get("/api/orders/v1/orders").json()["orders"]
            if got and got[0]["state"] in ("check", "failed"):
                break
        except (httpx.HTTPError, ValueError, KeyError):
            pass
    print(json.dumps(c.get("/api/inbox/v1/items").json(), ensure_ascii=False), flush=True)
    print(got[0]["state"], got[0]["kind"], got[0]["came"], c.get(f"/api/orders/v1/orders/{got[0]['id']}").json()["read"], flush=True)


def walk(c: httpx.Client) -> None:
    import time

    def until(path: str, ok, tries: int = 300):
        x = None
        for _ in range(tries):
            try:
                if ok(x := c.get(path).raise_for_status().json()):
                    return x
            except (httpx.HTTPError, ValueError, KeyError, IndexError):
                pass
            time.sleep(0.5)
        raise TimeoutError(f"{path}: {str(x)[:600]}")

    def put(path: str, name: str, **data):
        return c.post(path, files={"files": (name, (SAMPLES / name).read_bytes())}, data=data).raise_for_status().json()

    until("/api/health", lambda h: all(m["ok"] for m in h["modules"].values()))
    i, fmt = put("/api/orders/v1/orders", "purchase_order.pdf", kind="po")["id"], put("/api/orders/v1/formats", "purchase_order_format.pdf")["id"]
    o = until(f"/api/orders/v1/orders/{i}", lambda x: x["state"] in ("check", "failed"))
    print(o["state"], json.dumps(o["read"], ensure_ascii=False), flush=True)
    print(json.dumps(until("/api/orders/v1/formats", lambda x: x[0]["id"] == fmt and x[0]["state"] in ("ready", "unread", "failed"))[0], ensure_ascii=False), flush=True)
    terms = {"required": ["invoice", "eway", "lorry"], "auto": False, "once": True}
    lines = [{k: v for k, v in ln.items() if k != "doubt"} for ln in o["read"]["lines"]]
    c.post(f"/api/orders/v1/orders/{i}/confirm", json={"values": o["read"]["values"], "lines": lines, **terms}).raise_for_status()
    for n in (1, 2):
        r = put("/api/trucks/v1/records", "truck_1.pdf", arrived="2026-12-11")["id"]
        txn = c.post("/api/transactions/v1/transactions", json={"module": "trucks", "record_id": r, "title": f"truck {n}"}).raise_for_status().json()[0]["txn_id"]
        until(f"/api/trucks/v1/records/{r}", lambda x: x["state"] in ("ready", "failed"))
        page = c.get(f"/api/trucks/v1/records/{r}/pages/1").content
        v = c.post("/api/invoices/v1/records", files={"files": (f"{txn}.jpg", page)}).raise_for_status().json()["id"]
        c.post(f"/api/transactions/v1/transactions/{txn}/links", json={"module": "invoices", "record_id": v, "title": "from the gate"}).raise_for_status()
        until(f"/api/invoices/v1/records/{v}", lambda x: x["state"] in ("ready", "failed"))
        x = until(f"/api/po/{txn}", lambda x: x["ready"])
        print(txn, x["order"] and x["order"]["number"], x["how"], "printed:", x["number"], "stop:", x["stop"], x["why"], x["facts"]["lines"], flush=True)
    print([e["text"] for e in c.get(f"/api/transactions/v1/transactions/{txn}/events").json()], flush=True)


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data:
        p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted", "--no-login", "--day", "2026-12-18", "--data", data, "--port", str(PORT), *(["--samples"] if "--mail" in sys.argv else [])], cwd=ROOT)
        try:
            (mail if "--mail" in sys.argv else walk)(httpx.Client(base_url=f"http://127.0.0.1:{PORT}", headers={"x-suite": "1"}, timeout=120))
        finally:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
            else:
                p.terminate()
                p.wait(20)
        have = {json.loads(line)["key"] for line in (ROOT / "suite" / "demo_answers.jsonl").read_text(encoding="utf-8").splitlines()}
        new = {}
        for f in Path(data).rglob("answers*.jsonl"):
            for line in f.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                if r["key"] not in have:
                    new[r["key"]] = r
        with open(ROOT / "suite" / "demo_answers.jsonl", "a", encoding="utf-8", newline="\n") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in new.values())
        print(len(new), "new answers saved")


if __name__ == "__main__":
    draw() if "--draw" in sys.argv else main()

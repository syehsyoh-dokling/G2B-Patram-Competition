"""Does Patram read a purchase order or a contract right, and does an invoice that breaks it get stopped? Drawn papers, invented names.

  python suite/measure_orders.py --draw <folder> [set]   draw the papers (set: dev = 8 papers, test = 40 papers)
  python suite/measure_orders.py --ask <folder> [set]    ask the hosted Patram; can be stopped and started again
  python suite/measure_orders.py [set]                   score the saved answers, no key

The papers have four layouts that the form of the application does not use. Each one is clean, blurred, skewed, photocopied or a phone photo.
For each paper, invoices are compared with what was read: one that keeps to the order, and one for each way to break it (suite/orders.py compare).
"""
from __future__ import annotations

import json
import random
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track1" / "dispatch"), str(ROOT / "track1"), str(ROOT / "suite"), str(ROOT)]
from suite import orders as O  # noqa: E402
from suite.payable import rupees  # noqa: E402

HOME, SETS, PER_MINUTE = ROOT / "suite" / "order_cases", {"dev": (8, 41207), "test": (40, 77310)}, 60
SCANS = ("clean", "blur", "skew", "photocopy", "photo")
GOODS = [("Hex bolts M8 x 40", "7318", "KGS", 18), ("GI wire 2.5 mm", "7217", "KGS", 18), ("Ball bearings 6204", "8482", "NOS", 18), ("Cotton yarn 30s", "5205", "KGS", 5), ("Plywood 12 mm", "4412", "SQM", 18), ("Brass valves 25 mm", "8481", "NOS", 18),
         ("Cement OPC 53 grade", "2523", "BAGS", 18), ("PVC pipe 110 mm", "3917", "MTR", 18), ("Basmati rice 25 kg bags", "1006", "BAGS", 5), ("Corrugated boxes 5 ply", "4819", "NOS", 5), ("Enamel paint white 20 L", "3208", "NOS", 18), ("Copper lugs 35 sq mm", "8536", "NOS", 18)]
FIRMS = ["Narmada Traders", "Sahyadri Metals Pvt Ltd", "Kaveri Industries", "Godavari Agencies", "Vindhya Hardware Stores", "Aravalli Polymers LLP", "Chambal Textiles", "Betwa Electricals Private Limited", "Tapti Wholesale", "Mahi Builders", "Tungabhadra Foods Pvt Ltd", "Sabarmati Retail"]
TOWNS = {"24": "Surat, Gujarat", "27": "Nashik, Maharashtra", "29": "Hubballi, Karnataka", "33": "Salem, Tamil Nadu", "08": "Kota, Rajasthan", "09": "Kanpur, Uttar Pradesh"}


def build(n: int, rng: random.Random) -> dict:
    from make_invoices import make_gstin

    kind = "contract" if n % 4 == 3 else "po"
    vendor, buyer = rng.sample(FIRMS, 2)
    s, b = rng.choice(list(TOWNS)), rng.choice(list(TOWNS))
    when = date(2026, 10, 1) + timedelta(days=rng.randrange(60))
    v = {"order_number": rng.choice((f"PO/26-27/{rng.randrange(100, 9999):04d}", f"{buyer[:3].upper()}-PO-{rng.randrange(10000, 99999)}", f"45{rng.randrange(10**7, 10**8)}", f"PUR/{rng.randrange(100, 999)}/{when:%m}/2026")) if kind == "po" else f"RC/{rng.randrange(100, 999)}/2026",
         "order_date": when.isoformat(), "vendor_name": vendor, "vendor_gstin": make_gstin(rng, s), "buyer_name": buyer, "buyer_gstin": make_gstin(rng, b), "payment_terms": rng.choice(("30 days from receipt of material", "45 days credit", "15 days after inspection", "50% advance, balance on delivery"))}
    if kind == "po":
        v["delivery_date"] = (when + timedelta(days=rng.randrange(10, 45))).isoformat()
    else:
        v["valid_until"] = (when + timedelta(days=365)).isoformat()
    disc, lines = rng.random() < 0.35 and kind == "po", []
    for d, h, u, g in rng.sample(GOODS, rng.randint(1, 5)):
        ln = {"description": d, "hsn": h, "quantity": str(rng.choice((25, 40, 60, 120, 250, 500, 800, 1200))), "unit": u, "rate": f"{rng.randrange(1200, 98000, 5) / 100:.2f}", "gst": str(g)}
        if disc:
            ln["discount"] = rng.choice(("2", "5", "7.5"))
        if kind == "contract":
            del ln["quantity"]
        lines.append(ln)
    if kind == "po":
        t = O.total(v, lines)
        lines = [{**ln, "amount": a} for ln, a in zip(lines, t["lines"])]
        v["grand_total"] = t["grand_total"]
    return {"id": f"{kind}_{n:02d}", "kind": kind, "values": v, "lines": lines, "town": [TOWNS[s], TOWNS[b]], "layout": rng.randrange(4), "scan": SCANS[n % 5], "days": rng.randrange(3)}


def picture(c: dict, rng: random.Random):
    """Four layouts: two boxes, letter, wide table with a grey head, and one with the vendor first."""
    from make_cases import font
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (1240, 1754), "white")
    d, v, form, face = ImageDraw.Draw(img), c["values"], c["layout"], ("sans", "serif", "sans", "serif")[c["layout"]]
    f = lambda size: font(face, size)  # noqa: E731
    say = lambda x, y, t, size=23, **kw: d.text((x, y), t, font=f(size), fill="black", **kw)  # noqa: E731
    days = lambda s: (f"{date.fromisoformat(s):%d/%m/%Y}", f"{date.fromisoformat(s):%d-%b-%Y}", f"{date.fromisoformat(s).day} {date.fromisoformat(s):%B %Y}")[c["days"]]  # noqa: E731
    money = lambda x: rupees(float(x))[3:]  # noqa: E731
    po = c["kind"] == "po"
    say(620, 18, "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT", 18, anchor="mt")
    number = ("PO No.", "Order No.", "Purchase Order Number", "P.O. #")[form] if po else ("Contract No.", "Agreement No.", "Rate Contract No.", "Ref. No.")[form]
    title = ("PURCHASE ORDER", "Purchase Order", "PURCHASE ORDER", "ORDER FOR SUPPLY OF GOODS")[form] if po else ("RATE CONTRACT", "Annual Rate Contract", "SUPPLY AGREEMENT", "RATE CONTRACT")[form]
    buyer, vendor = [v["buyer_name"], f"Plot {rng.randrange(2, 90)}, Industrial Area", c["town"][1], "GSTIN: " + v["buyer_gstin"]], [v["vendor_name"], f"{rng.randrange(2, 200)}, Market Road", c["town"][0], "GSTIN: " + v["vendor_gstin"]]
    last = ("Delivery by", days(v["delivery_date"])) if po else ("Valid up to", days(v["valid_until"]))
    if form in (0, 2):
        say(620, 60, title, 38, anchor="mt")
        for k, (head, who) in enumerate((("Buyer (Bill To)", buyer), ("Vendor / Supplier", vendor)) if form == 0 else (("ISSUED BY", buyer), ("TO SUPPLIER", vendor))):
            x = 70 + 560 * k
            d.rectangle((x, 130, x + 540, 330), outline="black", width=2)
            say(x + 14, 140, head, 20)
            for n, t in enumerate(who):
                say(x + 14, 172 + 36 * n, t, 26 if n == 0 else 22)
        facts = [(number, v["order_number"]), ("Date", days(v["order_date"])), last, ("Terms of payment", v["payment_terms"])]
        for n, (a, b) in enumerate(facts):
            say(70, 352 + 34 * n, a + ":")
            say(400, 352 + 34 * n, b)
        y = 510
    elif form == 1:
        say(70, 60, v["buyer_name"], 40)
        say(70, 112, ", ".join(buyer[1:3]) + "   " + buyer[3], 20)
        d.line((70, 146, 1170, 146), fill="black", width=3)
        say(70, 166, title, 32)
        say(1170, 166, f"{number} {v['order_number']}", 23, anchor="ra")
        say(1170, 200, f"Dated {days(v['order_date'])}", 23, anchor="ra")
        for n, t in enumerate(["To,", *vendor]):
            say(70, 240 + 34 * n, t)
        say(70, 424, "Dear Sir, please supply the following goods on the terms below." if po else "We agree on the following rates for the period of this contract.")
        y = 480
    else:
        say(70, 56, title, 34)
        for n, (a, b) in enumerate([("Supplier", v["vendor_name"]), ("Supplier GSTIN", v["vendor_gstin"]), ("Supplier address", ", ".join(vendor[1:3])), (number, v["order_number"]), ("Order date" if po else "Contract date", days(v["order_date"])), ("Purchaser", v["buyer_name"]), ("Purchaser GSTIN", v["buyer_gstin"]), last, ("Payment", v["payment_terms"])]):
            d.rectangle((70, 110 + 42 * n, 1170, 152 + 42 * n), outline=(90, 90, 90))
            say(82, 118 + 42 * n, a, 21)
            say(400, 118 + 42 * n, b)
        y = 520
    names = {"description": ("Description of Goods", "Item", "Material Description", "Particulars")[form], "hsn": "HSN/SAC", "quantity": ("Qty", "Quantity", "Ord. Qty", "Qty.")[form], "unit": ("Unit", "UOM", "UoM", "Per")[form], "rate": ("Rate (Rs)", "Unit Price", "Rate/Unit", "Price")[form],
             "discount": "Disc %", "gst": ("GST %", "Tax %", "GST Rate", "GST %")[form], "amount": ("Amount (Rs)", "Total", "Taxable Value", "Amount")[form]}
    cols = [k for k in names if any(k in ln for ln in c["lines"])]
    wide = {"description": 0, "hsn": 120, "quantity": 110, "unit": 90, "rate": 140, "discount": 95, "gst": 110, "amount": 175}
    wide["description"] = 1100 - 60 - sum(wide[k] for k in cols)
    for n, ln in enumerate([None, *c["lines"]]):
        x = 130
        if n == 0 and form == 2:
            d.rectangle((70, y, 1170, y + 46), fill=(215, 215, 215))
        say(82, y + 10, "Sr" if n == 0 else str(n), 21)
        for k in cols:
            t = names[k] if ln is None else money(ln[k]) if k in ("rate", "amount") else ln.get(k, "")
            if form != 1:
                d.line((x - 6, y, x - 6, y + 46), fill="black")
            if k in ("description", "hsn", "unit"):
                say(x, y + 10, t, 21)
            else:
                say(x + wide[k] - 14, y + 10, t, 20 if ln is None else 21, anchor="ra")
            x += wide[k]
        d.line((70, y + 46, 1170, y + 46), fill="black", width=2 if n == 0 else 1)
        y += 46
    if po:
        t = O.total(v, c["lines"])
        for a, b in [("Total before tax", t["taxable"]), *((k.upper(), t[k]) for k in ("cgst", "sgst", "igst") if k in t), (("Grand Total", "Order Value", "TOTAL ORDER VALUE", "Total payable")[form], t["grand_total"])]:
            y += 34
            say(950, y, a, anchor="ra")
            say(1160, y, money(b), anchor="ra")
    y += 80
    notes = [f"{last[0]}: {last[1]}. Payment: {v['payment_terms']}."] if form == 1 else []
    for n, t in enumerate([*notes, "Terms and conditions", "1. Mention our order number on your invoice, e-way bill and delivery challan.", "2. Goods that do not match the sample will be returned at your cost.", f"3. Prices are {'firm until delivery' if po else 'fixed for the whole period and before GST'}.", f"4. Subject to the courts of {c['town'][1].split(',')[0]}."]):
        say(70, y + 34 * n, t, 21)
    say(1170, y + 260, f"For {v['buyer_name']}", 23, anchor="ra")
    say(1170, y + 340, "Authorised Signatory", 21, anchor="ra")
    return img


def cases(name: str) -> list[dict]:
    n, seed = SETS[name]
    rng = random.Random(seed)
    return [build(k, rng) for k in range(n)]


def draw(folder: Path, name: str) -> None:
    import numpy as np
    from make_cases import scan

    folder.mkdir(parents=True, exist_ok=True)
    rng, nprng = random.Random(5), np.random.default_rng(5)
    for c in cases(name):
        scan(picture(c, rng), c["scan"], rng, nprng).convert("RGB").save(folder / f"{name}_{c['id']}.jpg", quality=88 if c["scan"] == "clean" else 62)


def saved(name: str) -> dict:
    path = HOME / f"answers_{name}.jsonl"
    return {(r["id"], r["ask"]): r["raw"] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())} if path.exists() else {}


def asker(name: str, folder: Path | None):
    """-> ask for one paper: saved answers first, the hosted Patram for the rest"""
    import hashlib

    have, lock, turn, model = saved(name), Lock(), [0.0], None
    if folder:
        from patram_orch.reader import PatramOpenAI

        model = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto")

    def of(c: dict):
        def ask(_page, prompt: str, size: int) -> str:
            k = (c["id"], hashlib.sha256(prompt.encode()).hexdigest()[:16])
            if k in have:
                return have[k]
            if model is None:
                raise SystemExit(f"no saved answer for {c['id']}; run --ask first")
            with lock:
                at = max(time.time(), turn[0])
                turn[0] = at + 60 / PER_MINUTE
            time.sleep(max(0.0, at - time.time()))
            raw = model._chat(str(folder / f"{name}_{c['id']}.jpg"), prompt, False, max_tokens=size)
            with lock, open(HOME / f"answers_{name}.jsonl", "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"id": k[0], "ask": k[1], "raw": raw}, ensure_ascii=False) + "\n")
            have[k] = raw
            return raw

        return ask

    return of


def invoices(c: dict) -> dict[str, dict]:
    """One invoice that keeps to the order, and one for each way to break it. Made from the true values, not from what was read."""
    v, ln = c["values"], c["lines"][0]
    price = float(ln["rate"]) * (1 - float(ln.get("discount") or 0) / 100)
    qty = float(ln.get("quantity") or 40)
    day = date.fromisoformat(v["order_date"]) + timedelta(days=5)
    good = {"supplier_gstin": v["vendor_gstin"], "supplier_name": v["vendor_name"], "buyer_gstin": v["buyer_gstin"], "invoice_date": day.isoformat(), "grand_total": round(price * qty, 2), "lines": [{"description": ln["description"], "hsn": ln["hsn"], "quantity": qty, "rate": round(price, 2), "amount": round(price * qty, 2)}]}
    line = lambda **kw: {**good, "lines": [{**good["lines"][0], **kw}]}  # noqa: E731
    other = next(g for g in GOODS if all(g[0] != x["description"] for x in c["lines"]))
    out = {"good": good, "price up 3%": line(rate=round(price * 1.03, 2), amount=round(price * 1.03 * qty, 2)), "other article": line(description=other[0], hsn=other[1]), "other vendor": {**good, "supplier_gstin": "24ZZZFJ9904E4ZQ"}, "older than the order": {**good, "invoice_date": (day - timedelta(days=30)).isoformat()}}
    if c["kind"] == "po":
        out |= {"too many": line(quantity=qty * 1.2, amount=round(price * qty * 1.2, 2)), "too much money": {**good, "grand_total": float(v["grand_total"]) * 1.1 + 5}}
    else:
        out["after its end"] = {**good, "invoice_date": (date.fromisoformat(v["valid_until"]) + timedelta(days=3)).isoformat()}
    return out


def score(name: str, folder: Path | None = None) -> None:
    of, tally, bad, let_go, stopped = asker(name, folder), Counter(), [], [], []
    todo = cases(name)
    with ThreadPoolExecutor(6 if folder else 1) as ex:
        reads = list(ex.map(lambda c: O.read(of(c), [c["id"]], c["kind"], {"name": c["values"]["buyer_name"], "gstin": c["values"]["buyer_gstin"]}), todo))
    for c, r in zip(todo, reads):
        whole = True
        for k, want in c["values"].items():
            got, sure = r["values"].get(k), k not in r["doubt"]
            right = O.same(got, want) if k not in ("grand_total",) else got is not None and float(got) == float(want)
            tally["values"] += 1
            tally["right" if right else "left open" if got is None or not sure else "wrong"] += 1
            whole &= right
            if not right:
                bad.append((c["id"], c["scan"], c["layout"], k, want, got, "sure" if sure else "marked"))
        got = r["lines"]
        for n, want in enumerate(c["lines"]):
            x = got[n] if n < len(got) else {}
            for k, w in want.items():
                g, sure = x.get(k), k not in x.get("doubt", []) and "line" not in x.get("doubt", [])
                right = O.same(g, w) if k in ("description", "hsn", "unit") else g is not None and float(g) == float(w)
                tally["cells"] += 1
                tally["cells right" if right else "cells left open" if g is None or not sure else "cells wrong"] += 1
                whole &= right
                if not right:
                    bad.append((c["id"], c["scan"], c["layout"], f"line {n + 1} {k}", w, g, "sure" if sure else "marked"))
        extra = len(got) - len(c["lines"])
        if extra > 0:
            bad.append((c["id"], c["scan"], c["layout"], "too many lines", len(c["lines"]), len(got), ""))
            whole = False
        tally["whole paper right"] += whole
        order = {"id": 1, "kind": c["kind"], "state": "open", "once": False, "auto": False, "required": [], "values": r["values"], "lines": [{k: v for k, v in x.items() if v is not None and k != "doubt"} for x in got]}
        if why := O.needed(c["kind"], order["values"], order["lines"]):
            tally["could not be confirmed as read"] += 1
            print("  ", c["id"], why)
            continue
        for what, inv in invoices(c).items():
            held = [f["text"] for f in O.compare(order, inv, [], None) if f["stop"]]
            tally["good invoices" if what == "good" else "bad invoices"] += 1
            if what == "good" and held:
                stopped.append((c["id"], held))
            if what != "good" and not held:
                let_go.append((c["id"], what))
    print(f"{name}: {len(todo)} papers. " + ", ".join(f"{k}: {n}" for k, n in tally.items()))
    print(f"good invoices stopped: {len(stopped)}; invoices that break the order and were let go: {len(let_go)}")
    for x in [*bad, *stopped, *let_go]:
        print("  ", *x)


if __name__ == "__main__":
    pick = next((a for a in sys.argv[1:] if a in SETS), "test")
    where = next((Path(a) for a in sys.argv[2:] if a not in SETS), None)
    HOME.mkdir(exist_ok=True)
    if "--draw" in sys.argv:
        draw(where, pick)
    else:
        score(pick, where)

"""Invoices with several GST rates on one page: 24 correct and 24 with an error.

The public set has many such invoices, but all of them are correct. After the steps of 25 Dec 2026 fewer of them are stopped, so this set asks
the other question: is an error on such a page still caught?

  8 x one item taxed at another rate than the one printed next to it (the tax is wrong, everything else adds up)
  4 x the whole tax wrong      4 x quantity x price wrong      2 x taxable value wrong      3 x total wrong      3 x wrong check digit in a GSTIN
Layout: serif, ruled table, a GST column, tax lines without a percentage. Damage as in make_stress.py.

Usage: python track3/make_rates.py --out track3/rates --seed 2512
       python track3/make_rates.py --out track3/rates3 --seed 251229 --one-rate 8
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_stress as ms  # noqa: E402

mi = ms.mi
r2 = mi.r2
PLAN = [None] * 24 + ["item_rate"] * 8 + ["R6"] * 4 + ["R3"] * 4 + ["R4"] * 2 + ["R8"] * 3 + ["R1"] * 3
RULE = {"one_rate": ["R6_TAX_AMOUNT"], None: [], "item_rate": ["R6_TAX_AMOUNT"], "R6": ["R6_TAX_AMOUNT"], "R3": ["R3_LINE_MATH"], "R4": ["R4_TAXABLE_SUM"], "R8": ["R8_GRAND_TOTAL"], "R1": ["R1_SUPPLIER_GSTIN"]}


def build(fault: str | None, rng: random.Random) -> dict:
    who = rng.choice([p for p, v in mi.PERSONAS.items() if len(v["items"]) > 1])
    f = mi.build(dict(persona=who, faults=["R1"] if fault == "R1" else []), rng)["gold"]
    items = mi.PERSONAS[who]["items"]
    lines = []
    for k in range(rng.randint(2, 6)):
        rate = list(items)[k % len(items)] if k < 2 else rng.choice(list(items))
        name, hsn, base = rng.choice(items[rate])
        qty, price = float(rng.choice([1, 2, 3, 4, 5, 6, 8, 10, 12])), r2(base * rng.uniform(0.9, 1.15))
        lines.append({"description": name + " (synthetic)", "hsn": hsn, "quantity": qty, "rate": price, "amount": r2(qty * price), "gst_rate_percent": float(rate)})
    rng.shuffle(lines)
    if fault == "R3":
        x = rng.choice(lines)
        x["amount"] = r2(x["amount"] + rng.choice([90.0, 450.0, 1000.0]))
    taxable = r2(sum(x["amount"] for x in lines))
    used = [x["gst_rate_percent"] for x in lines]
    if fault == "item_rate":
        k = max(range(len(lines)), key=lambda i: lines[i]["amount"])
        used[k] = rng.choice([float(r) for r in items if float(r) != used[k]])
    if fault == "one_rate":
        used = [max(used, key=used.count)] * len(used)
    tax = r2(sum(x["amount"] * r for x, r in zip(lines, used)) / 100)
    if fault == "R6":
        tax = r2(tax * rng.choice([0.5, 1.5]))
    if fault == "R4":
        taxable = r2(taxable + rng.choice([100.0, 900.0]))
    inter = f["supplier_gstin"][:2] != f["place_of_supply_state_code"]
    cgst = 0.0 if inter else r2(tax / 2)
    sgst, igst = cgst, tax if inter else 0.0
    before = taxable + cgst + sgst + igst
    total = float(round(before))
    f.update(line_items=lines, taxable_value=taxable, cgst=cgst, sgst=sgst, igst=igst, round_off=r2(total - before),
             grand_total=total + (rng.choice([100.0, 1000.0, 10.0]) if fault == "R8" else 0))
    f.pop("gst_rate_percent")
    return f


def draw(case: dict, spec: dict, path: Path, rng: random.Random) -> Path:
    p, W, H = case["printed"], 1240, 1754
    font = (lambda size: ImageFont.load_default(size=size)) if spec.get("hand") else (lambda size: ImageFont.truetype("C:/Windows/Fonts/times.ttf", size))
    img = Image.new("RGB", (W, H), "white")
    dr, f, small = ImageDraw.Draw(img), font(26), font(22)
    text = lambda x, y, s, ft=f, **kw: dr.text((x, y), s, font=ft, fill="black", **kw)
    dr.rectangle([40, 40, W - 40, H - 90], outline="black", width=2)
    text(60, 58, p["document_title"], font(40))
    text(W - 60, 60, f"Invoice No. {p['invoice_number']}", anchor="ra")
    text(W - 60, 96, f"Date {date.fromisoformat(p['invoice_date']).strftime('%d/%m/%Y')}", anchor="ra")
    for y, head, name, gstin in ((150, "Seller", p["supplier_name"], p["supplier_gstin"]), (270, "Buyer", p["buyer_name"], p["buyer_gstin"])):
        text(60, y, f"{head}: {name}", small)
        text(60, y + 34, f"GSTIN: {gstin or 'Unregistered'}")
    st = p["place_of_supply_state_code"]
    text(60, 350, f"Place of supply: {mi.STATES[st]} ({st})")
    cols, y = [40, 90, 560, 660, 730, 890, 990, W - 40], 400
    rows = [["Sl", "Item", "HSN", "Qty", "Price", "GST %", "Amount"]]
    rows += [[str(i), x["description"], x["hsn"], f"{x['quantity']:g}", mi.money(x["rate"]), f"{x['gst_rate_percent']:g}%", mi.money(x["amount"])] for i, x in enumerate(p["line_items"], 1)]
    dr.line([40, y, W - 40, y], fill="black", width=2)
    for row in rows:
        for i, v in enumerate(row):
            text(cols[i + 1] - 8 if i > 2 else cols[i] + 6, y + 10, v, small, anchor="ra" if i > 2 else "la")
        y += 46
        dr.line([40, y, W - 40, y], fill="black", width=1)
    for x in cols[1:-1]:
        dr.line([x, 400, x, y], fill="black", width=1)
    tax = [("IGST", p["igst"])] if p["igst"] else [("CGST", p["cgst"]), ("SGST", p["sgst"])]
    y += 24
    for label, v in [("Taxable value", p["taxable_value"]), *tax, ("Round off", p["round_off"]), ("Grand total (Rs.)", p["grand_total"])]:
        text(640, y, label)
        text(W - 60, y, mi.money(v), anchor="ra")
        y += 46
    dr.text((W // 2, H - 50), "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT - FOR TESTING ONLY", font=small, fill=(150, 60, 0), anchor="mm")
    img.save(path)
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "rates"))
    ap.add_argument("--seed", type=int, default=2512)
    ap.add_argument("--one-rate", type=int, default=0, help="this many more pages on which the whole tax follows one rate, although the items print several")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "pages").mkdir(parents=True, exist_ok=True)
    rng, rows = random.Random(a.seed), []
    plan = PLAN + ["one_rate"] * a.one_rate
    plan = rng.sample(plan, len(plan))
    for i, fault in enumerate(plan, 1):
        for _ in range(500):
            gold = build(fault, rng)
            res = mi.rules.check(gold, today=mi.CHECK_DATE)
            if (res["decision"], res["failed_rules"]) == ("FLAG" if fault else "APPROVE", RULE[fault]):
                break
        else:
            raise SystemExit(f"could not build {fault}")
        cid, cond = f"rates_{i:03d}", ms.CONDITIONS[i % 6]
        dst, src = out / "pages" / f"{cid}.jpg", out / "pages" / f"{cid}_src.png"
        draw({"printed": gold}, {}, src, rng)
        note = ms.make_page(cond, {"gold_fields": gold}, src, dst, i, rng, np.random.default_rng([a.seed, i]), lambda c, s, p, r: draw(c, {"hand": True}, p, r))
        src.unlink()
        rows.append({"case_id": cid, "condition": cond, "image": f"pages/{cid}.jpg", **note, "plan": fault or "clean",
                     "expected_decision": res["decision"], "expected_failed_rules": RULE[fault], "gold_fields": gold})
    with open(out / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print(f"wrote {len(rows)} pages to {out}")


if __name__ == "__main__":
    main()

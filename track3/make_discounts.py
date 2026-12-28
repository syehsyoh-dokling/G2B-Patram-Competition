"""Invoices with discounts per line, free goods and a rounding that is not printed: half of them correct, half with an error.

Real wholesale invoices have such lines, our earlier sets had none. Real pages may not be sent to a hosted model, so these are drawn.
Each row prints quantity, price, one to three discount columns, the taxable amount, the GST percentage and the amount with GST.

  errors: 4 x a line amount above quantity x price less discount   3 x taxable value   3 x tax   4 x grand total (two of them only 1 rupee off)

Usage: python track3/make_discounts.py --out track3/discounts --seed 261226 [--clean 14] [--faults 14] [--more]

--more: every second page has another table (other headings and order, no amount with GST), and some rows give less discount than they print.
--given: as --more, and every third page prints MRP, discount and the price after it; 14 of the 28 errors are a discount that is printed but not taken off.
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import date
from pathlib import Path

import numpy as np

import make_rates as mr
from PIL import Image, ImageDraw, ImageFont

mi, ms, r2 = mr.mi, mr.ms, mr.r2
FAULTS = ["R3"] * 4 + ["R4"] * 3 + ["R6"] * 3 + ["R8"] * 2 + ["R8small"] * 2
MORE = ["R3"] * 4 + ["R3part"] * 8 + ["R4"] * 5 + ["R6"] * 5 + ["R8"] * 3 + ["R8small"] * 3
GIVEN = ["none"] * 10 + ["cash"] * 4 + ["R3"] * 2 + ["R3part"] * 3 + ["R4"] * 3 + ["R6"] * 3 + ["R8"] * 2 + ["R8small"]
RULE = {None: [], "none": ["R3_LINE_MATH"], "cash": ["R3_LINE_MATH"], "R3part": ["R3_LINE_MATH"], "R3": ["R3_LINE_MATH"], "R4": ["R4_TAXABLE_SUM"], "R6": ["R6_TAX_AMOUNT"], "R8": ["R8_GRAND_TOTAL"], "R8small": ["R8_GRAND_TOTAL"]}
STYLES = ["percent", "rupees", "both", "both+cash"]


def build(fault: str | None, style: str, rng: random.Random, net: bool = False) -> dict:
    who = rng.choice([p for p, v in mi.PERSONAS.items() if len(v["items"]) > 1])
    f = mi.build(dict(persona=who, faults=[]), rng)["gold"]
    items, lines = mi.PERSONAS[who]["items"], []
    cash = rng.choice([1.0, 1.5, 2.0]) if style == "both+cash" else 0
    for _ in range(rng.randint(3, 8)):
        rate = rng.choice(list(items))
        name, hsn, base = rng.choice(items[rate])
        qty, price = float(rng.choice([2, 3, 4, 6, 8, 10, 12, 24])), r2(base * rng.uniform(0.9, 1.15))
        pct = float(rng.choice([0, 2, 3, 4, 5, 8, 15]))
        off = r2(qty * price * pct / 100)
        amount = r2((qty * price - off) * (1 - cash / 100))
        shown = {"percent": [f"{pct:g}%"], "rupees": [off], "both": [f"{pct:g}%", off], "both+cash": [f"{pct:g}%", off, f"{cash:g}%"]}[style]
        if net:  # the rate is the price after the discount
            mrp, price = price, r2(price * (1 - pct / 100))
            amount = r2(qty * price)
        lines.append({**({"mrp": mrp} if net else {}), "description": name + " (synthetic)", "hsn": hsn, "quantity": qty, "rate": price, "amount": amount, "gst_rate_percent": float(rate), "discounts": shown})
    if rng.random() < 0.5:  # goods given free with a scheme
        lines.append({**rng.choice(lines), "quantity": 1.0, "amount": 0.0, "discounts": [0.0 if x == "rupees" else "0%" for x in [style]]})
        lines[-1]["description"] = lines[-1]["description"].replace("(synthetic)", "FREE (synthetic)")
    if fault == "R3":
        x = max(lines, key=lambda li: li["amount"])
        x["amount"] = r2(x["quantity"] * x["rate"] + rng.choice([90.0, 450.0]))
    if fault in ("none", "cash"):
        x = max((li for li in lines if li["amount"]), key=lambda li: li["quantity"] * li.get("mrp", li["rate"]) - li["amount"])
        full, was = r2(x["quantity"] * x.get("mrp", x["rate"])), x["amount"]
        if fault == "cash" and cash:  # only the last discount is missing
            full = r2(was / (1 - cash / 100))
        if net:
            x["rate"] = x["mrp"]
        x["amount"] = full
        if full - was > 5:
            x["discount_not_given"] = True
    if fault == "R3part":  # half of the printed discount was given
        x = max(lines, key=lambda li: li["quantity"] * li["rate"] - li["amount"])
        x["amount"] = r2((x["quantity"] * x["rate"] + x["amount"]) / 2)
    taxable = r2(sum(x["amount"] for x in lines))
    tax = r2(sum(x["amount"] * x["gst_rate_percent"] for x in lines) / 100)
    if fault == "R6":
        tax = r2(tax * rng.choice([0.5, 1.5]))
    if fault == "R4":
        taxable = r2(taxable + rng.choice([100.0, 900.0]))
    inter = f["supplier_gstin"][:2] != f["place_of_supply_state_code"]
    cgst = 0.0 if inter else r2(tax / 2)
    igst = tax if inter else 0.0
    before = r2(taxable + 2 * cgst + igst)
    total = float(round(before))
    f.update(line_items=lines, taxable_value=taxable, cgst=cgst, sgst=cgst, igst=igst, round_off=0.0 if rng.random() < 0.6 else r2(total - before), grand_total=total)
    f["grand_total"] += {"R8": rng.choice([10.0, 100.0]), "R8small": 1.0}.get(fault, 0)
    f.pop("gst_rate_percent")
    return f


def draw(case: dict, spec: dict, path: Path, rng: random.Random) -> Path:
    p, W, H = case["printed"], 1500, 1754
    font = (lambda size: ImageFont.load_default(size=size)) if spec.get("hand") else (lambda size: ImageFont.truetype("C:/Windows/Fonts/arial.ttf", size))
    img = Image.new("RGB", (W, H), "white")
    dr, f, small = ImageDraw.Draw(img), font(26), font(21)
    text = lambda x, y, s, ft=f, **kw: dr.text((x, y), s, font=ft, fill="black", **kw)
    text(W // 2, 40, "TAX INVOICE", font(38), anchor="ma")
    text(60, 100, p["supplier_name"], font(30))
    text(60, 140, f"GSTIN: {p['supplier_gstin']}")
    text(W - 60, 100, f"Bill No: {p['invoice_number']}", anchor="ra")
    text(W - 60, 140, f"Bill Date: {date.fromisoformat(p['invoice_date']).strftime('%d-%m-%Y')}", anchor="ra")
    text(60, 200, f"To: {p['buyer_name']}")
    text(60, 236, f"GSTIN: {p['buyer_gstin'] or 'Unregistered'}")
    st = p["place_of_supply_state_code"]
    text(60, 272, f"Place of supply: {mi.STATES[st]} ({st})")
    n = max(len(x["discounts"]) for x in p["line_items"])
    names = {1: ["Disc %"] if any("%" in str(x["discounts"][0]) for x in p["line_items"]) else ["Disc Amt"], 2: ["Sch %", "Sch Amt"], 3: ["Sch %", "Sch Amt", "Cash %"]}[n]
    other = spec.get("other")
    if other:
        names = {"Disc %": ["Trade Disc %"], "Disc Amt": ["Less Rs"], "Sch %": ["Disc %", "Disc Rs", "CD %"][:n]}[names[0]]
    rows = [["Sl", "Item", "HSN", "Qty", "Rate", *names, "Taxable", "GST %", "Net Amt"]]
    for i, x in enumerate(p["line_items"], 1):
        d = [str(v).rstrip("%") if "%" in str(v) else mi.money(v) for v in x["discounts"]]
        d += ["0"] * (n - len(d))
        rows.append([str(i), x["description"][:34], x["hsn"], f"{x['quantity']:g}", mi.money(x["rate"]), *d, mi.money(x["amount"]), f"{x['gst_rate_percent']:g}",
                     mi.money(r2(x["amount"] * (1 + x["gst_rate_percent"] / 100)))])
    cols, y = [40, 85, 500, 600, 660, 790, *(790 + 105 * (k + 1) for k in range(n)), 0, 0, W - 40], 330
    cols[-3], cols[-2] = cols[-4] + 145, cols[-4] + 225
    if other:  # GST before the taxable amount, no amount with GST
        rows = [["No", "Particulars", "HSN/SAC", "Qty", "Price", *names, "GST %", "Taxable Value"]] + [[*r[:-3], r[-2], r[-3]] for r in rows[1:]]
        cols = [*cols[:6 + n], 790 + 105 * n + 100, W - 40]
    if spec.get("net"):
        rows = [["No", "Particulars", "HSN", "Qty", "MRP", "Disc %", "Rate", "GST %", "Taxable Value"]] + [
            [*r[:4], mi.money(x["mrp"]), r[5], mi.money(x["rate"]), r[-2], r[-3]] for r, x in zip(rows[1:], p["line_items"])]
        cols = [40, 85, 500, 600, 660, 790, 895, 1030, 1130, W - 40]
    dr.line([40, y, W - 40, y], fill="black", width=2)
    for row in rows:
        for i, v in enumerate(row):
            text(cols[i + 1] - 8 if i > 2 else cols[i] + 6, y + 10, v, small, anchor="ra" if i > 2 else "la")
        y += 44
        dr.line([40, y, W - 40, y], fill="black", width=1)
    for x in cols:
        dr.line([x, 330, x, y], fill="black", width=1)
    tax = [("IGST", p["igst"])] if p["igst"] else [("CGST", p["cgst"]), ("SGST", p["sgst"])]
    y += 24
    for label, v in [("Sub total" if other else "Taxable value", p["taxable_value"]), *tax, *([("Round off", p["round_off"])] if p["round_off"] else []), ("Grand total" if other else "Net payable", p["grand_total"])]:
        text(900, y, label)
        text(W - 60, y, mi.money(v), anchor="ra")
        y += 44
    dr.text((W // 2, H - 50), "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT - FOR TESTING ONLY", font=small, fill=(150, 60, 0), anchor="mm")
    img.save(path)
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--clean", type=int, default=14)
    ap.add_argument("--faults", type=int, default=14)
    ap.add_argument("--more", action="store_true")
    ap.add_argument("--given", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "pages").mkdir(parents=True, exist_ok=True)
    rng, rows = random.Random(a.seed), []
    plan = [None] * a.clean + (GIVEN if a.given else MORE if a.more else FAULTS[:: max(1, len(FAULTS) // a.faults)])[: a.faults]
    for i, fault in enumerate(rng.sample(plan, len(plan)), 1):
        table = i // 4 % 3 if a.given else 1 if a.more and i // 4 % 2 else 0  # the style changes with every page, the table with every four
        net, style = table == 2, "percent" if table == 2 else STYLES[i % 4]
        for _ in range(500):
            gold = build(fault, style, rng, net)
            res = mi.rules.check(gold, today=mi.CHECK_DATE)
            if (res["decision"], res["failed_rules"]) == ("FLAG" if fault else "APPROVE", RULE[fault]):
                break
        else:
            raise SystemExit(f"could not build {fault}")
        cid, cond = f"disc_{i:03d}", ms.CONDITIONS[i % 6]
        dst, src = out / "pages" / f"{cid}.jpg", out / "pages" / f"{cid}_src.png"
        spec = [{}, {"other": True}, {"net": True}][table]
        draw({"printed": gold}, spec, src, rng)
        note = ms.make_page(cond, {"gold_fields": gold}, src, dst, i, rng, np.random.default_rng([a.seed, i]), lambda c, s, p, r: draw(c, {**spec, "hand": True}, p, r))
        src.unlink()
        rows.append({"case_id": cid, "condition": cond, "image": f"pages/{cid}.jpg", **note, "plan": fault or "clean", "style": "net" if net else style,
                     "expected_decision": res["decision"], "expected_failed_rules": RULE[fault], "gold_fields": gold})
    with open(out / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print(f"wrote {len(rows)} pages to {out}")


if __name__ == "__main__":
    main()

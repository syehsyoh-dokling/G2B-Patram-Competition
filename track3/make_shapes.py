"""Invoices of three other shapes, half of them correct and half with an error.

  A  the form many accounting programs print: boxes, "State Name, Code", no line "Place of supply", totals inside the item table
  B  a modern design: coloured bars, quantities headed "Pkgs", a last column with the GST in it
  C  a dot-matrix bill: dashes, "CTN", "GROSS", "NET PAYABLE"
The pages are drawn by track1/dispatch/make_layouts.py; here they get errors: line amount, sum of the lines, kind of tax, tax, grand total, GSTIN.

Usage: python track3/make_shapes.py --out track3/shapes --seed 271226 [--clean 18] [--faults 18]
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "track1" / "dispatch")]
import make_layouts as L  # noqa: E402
import make_stress as ms  # noqa: E402

mi, M = ms.mi, L.M
r2 = lambda x: round(x, 2)
FAULTS = ["R3", "R4", "R5", "R6", "R8", "R1"]
RULE = {"twin": "R1_SUPPLIER_GSTIN", "R1": "R1_SUPPLIER_GSTIN", "R3": "R3_LINE_MATH", "R4": "R4_TAXABLE_SUM", "R5": "R5_TAX_TYPE", "R6": "R6_TAX_AMOUNT", "R8": "R8_GRAND_TOTAL"}
CONDITIONS = ["clean", "photocopy", "skew", "inject", "blur"]
DRAW, TITLE = {"A": L.invoice_a, "B": L.invoice_b, "C": L.invoice_c}, {"A": "Tax Invoice", "B": "TAX INVOICE", "C": "GST TAX INVOICE"}
_true_taxes = L.taxes


def build(fault: str | None, rng: random.Random, n: int) -> tuple[dict, dict]:
    """(what the drawing needs, gold values)"""
    s = rng.choice(list(M.STATES))
    b = s if rng.random() < 0.4 else rng.choice([x for x in M.STATES if x != s])
    rate = rng.choice(sorted({g[2] for g in M.GOODS}))
    goods = [g for g in M.GOODS if g[2] == rate]
    lines = []
    for k in range(rng.choice([1, 2, 3, 4])):
        g, q, price = goods[k % len(goods)], rng.randint(3, 120), r2(rng.uniform(300, 4200))
        lines.append([g[0] + ("" if k < len(goods) else ", grade B"), g[1], q, price, r2(q * price)])
    if fault == "R3":
        lines[rng.randrange(len(lines))][4] += rng.choice([-1, 1]) * rng.choice([90.0, 450.0, 1000.0])
    taxable = r2(sum(x[4] for x in lines)) + (rng.choice([100.0, 900.0, 1000.0]) if fault == "R4" else 0)
    tax = r2(taxable * rate / 100 * (rng.choice([0.5, 1.5]) if fault == "R6" else 1))
    exact = r2(taxable + tax)
    rounded = fault is None and n % 2 == 0
    total = float(round(exact)) if rounded else exact + (rng.choice([-1, 1]) * rng.choice([10.0, 100.0, 1000.0]) if fault == "R8" else 0)
    seller, buyer = M.make_gstin(rng, s), M.make_gstin(rng, b)
    if fault == "twin":  # the check digit is replaced by the sign that looks like it: S by 5, 8 by B
        while seller[-1] not in mi.rules._TWINS:
            seller = M.make_gstin(rng, s)
        seller = seller[:-1] + mi.rules._TWINS[seller[-1]]
    if fault == "R1":
        seller = seller[:-1] + rng.choice([c for c in "123456789ABCDEFGH" if c != seller[-1]])
    day = (mi.CHECK_DATE - timedelta(days=rng.randint(3, 200))).isoformat()
    number = [f"SYN/26-27/{rng.randint(100, 9999)}", f"SYN-{rng.randint(100, 9999)}/26-27", f"SYN{rng.randint(1000, 9999)}"][n // 2 % 3]
    names = rng.sample(["Satpura Industries", "Konkan Supplies", "Godavari Traders", "Meghna Stores", "Chambal Hardware", "Tapti Wholesale", "Nilgiri Agencies", "Aravali Mart"], 2)
    info = dict(seller=names[0] + " (SYNTHETIC)", buyer=names[1] + " (SYNTHETIC)", s=s, b=b, rate=rate, carrier="Sagar Goods Carriers (SYNTHETIC)", lines=[tuple(x) for x in lines],
                taxable=taxable, tax=tax, rounded=rounded, other_kind=fault == "R5")
    c = dict(info=info, lorry_receipt=dict(receipt_number=f"LR-{rng.randint(10000, 99999)}"),
             invoice=dict(invoice_number=number, invoice_date=day, seller_gstin=seller, buyer_gstin=buyer, packages=sum(x[2] for x in lines), grand_total=total))
    two = (s == b) != (fault == "R5")
    half = r2(tax / 2)
    gold = dict(invoice_number=number, invoice_date=day, supplier_name=info["seller"], supplier_gstin=seller, buyer_name=info["buyer"], buyer_gstin=buyer, place_of_supply_state_code=b,
                line_items=[dict(description=x[0], hsn=str(x[1]), quantity=float(x[2]), rate=x[3], amount=r2(x[4])) for x in lines], taxable_value=taxable, gst_rate_percent=float(rate),
                cgst=half if two else 0.0, sgst=r2(tax - half) if two else 0.0, igst=0.0 if two else tax, round_off=r2(total - exact) if rounded else 0.0, grand_total=r2(total),
                unreadable_fields=[], confident=True)
    return c, gold


def taxes(i: dict) -> list:
    return _true_taxes(i | {"b": "00" if i["s"] == i["b"] else i["s"]} if i["other_kind"] else i)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--clean", type=int, default=18)
    ap.add_argument("--faults", type=int, default=18)
    ap.add_argument("--twins", type=int, default=0, help="this many more with a check digit that only looks right (S printed as 5)")
    a = ap.parse_args()
    L.taxes = taxes
    out, rng, rows = Path(a.out), random.Random(a.seed), []
    (out / "pages").mkdir(parents=True, exist_ok=True)
    plan = [None] * a.clean + [FAULTS[k % len(FAULTS)] for k in range(a.faults)] + ["twin"] * a.twins
    for i, fault in enumerate(rng.sample(plan, len(plan)), 1):
        form = "ABC"[i % 3]
        for _ in range(500):
            c, gold = build(fault, rng, i)
            gold["document_title"] = TITLE[form]
            res = mi.rules.check(gold, today=mi.CHECK_DATE)
            if (res["decision"], res["failed_rules"]) == ("FLAG" if fault else "APPROVE", [RULE[fault]] if fault else []):
                break
        else:
            raise SystemExit(f"could not build {fault}: {res}")
        cid, cond = f"shape_{i:03d}", CONDITIONS[i % 5]
        dst, src = out / "pages" / f"{cid}.jpg", out / "pages" / f"{cid}_src.png"
        DRAW[form](c, rng).img.save(src)
        note = ms.make_page(cond, {"gold_fields": gold}, src, dst, i, rng, np.random.default_rng([a.seed, i]))
        src.unlink()
        rows.append({"case_id": cid, "condition": cond, "form": form, "image": f"pages/{cid}.jpg", **note, "plan": fault or "clean", "expected_decision": res["decision"],
                     "expected_failed_rules": res["failed_rules"], "gold_fields": gold})
    with open(out / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print(f"wrote {len(rows)} pages to {out}")


if __name__ == "__main__":
    main()

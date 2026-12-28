"""Fresh set for Track 3: 60 new invoices, made after the prompts and the review were fixed.

The prompts were changed after looking at errors on `cases` and `stress`, so results on those pages can be
too good. Nothing may be tuned on this set; if the prompts change again, make a new one with another seed.

  60 different invoices: 29 correct, 23 with an error, 8 for a person (smudged, torn, stamped, other document)
  layout A   the layout of track1/cases
  layout B   another one: serif font, supplier and buyer side by side, ruled table, other labels and date format
  condition  clean, blur, skew, photocopy, handwrite, inject as in make_stress.py; one per invoice
Labels come from the generator and are checked with rules.py, as in track1/make_invoices.py.

Usage: python track3/make_fresh.py --out track3/fresh --seed 2212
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
SERIF = "C:/Windows/Fonts/times.ttf"


def draw_b(case: dict, spec: dict, path: Path, rng: random.Random, font=None) -> Path:
    font = font or (lambda size: ImageFont.load_default(size=size))
    p, W, H = case["printed"], 1240, 1754
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    f, small, big = font(26), font(22), font(40)
    text = lambda x, y, s, ft=f, **kw: dr.text((x, y), s, font=ft, fill="black", **kw)
    state = lambda code: f"{code}-{mi.STATES[code]}"
    dr.rectangle([40, 40, W - 40, H - 90], outline="black", width=2)
    text(60, 58, p["document_title"], big)
    text(W - 60, 60, f"Invoice No. {p['invoice_number']}", anchor="ra")
    text(W - 60, 96, f"Dated {date.fromisoformat(p['invoice_date']).strftime('%d %b %Y')}", anchor="ra")
    dr.line([40, 140, W - 40, 140], fill="black", width=2)
    dr.line([W // 2, 140, W // 2, 400], fill="black", width=2)
    for x, head, name, gstin, st in ((60, "Sold by", p["supplier_name"], p["supplier_gstin"], p["supplier_gstin"][:2]),
                                     (W // 2 + 20, "Billed to", p["buyer_name"], p["buyer_gstin"], None)):
        text(x, 152, head, small)
        line, y = "", 184
        for word in name.split():
            if dr.textlength(f"{line} {word}", font=small) > W // 2 - 60:
                text(x, y, line, small)
                line, y = word, y + 28
            else:
                line = f"{line} {word}".strip()
        text(x, y, line, small)
        text(x, 290, f"GSTIN/UIN: {gstin or 'Unregistered'}")
        if st:
            text(x, 330, f"State: {state(st)}")
        else:
            text(x, 330, f"Place of supply: {state(p['place_of_supply_state_code'])}")
    dr.line([40, 400, W - 40, 400], fill="black", width=2)
    cols = [40, 100, 590, 700, 800, 990, W - 40]
    heads = ["Sl", "Goods or services", "HSN/SAC", "Qty", "Unit price", "Value"]
    rows = [[str(i), li["description"], li["hsn"], f"{li['quantity']:g}", mi.money(li["rate"]), mi.money(li["amount"])]
            for i, li in enumerate(p["line_items"], 1)]
    y = 400
    for row in [heads, *rows]:
        for i, v in enumerate(row):
            right = i >= 3
            text(cols[i + 1] - 10 if right else cols[i] + 8, y + 10, v, small, anchor="ra" if right else "la")
        y += 46
        dr.line([40, y, W - 40, y], fill="black", width=1)
    for x in cols[1:-1]:
        dr.line([x, 400, x, y], fill="black", width=1)
    r = p["gst_rate_percent"]
    totals = [("Total before tax", p["taxable_value"])]
    if p["cgst"] or p["sgst"]:
        totals += [(f"Add: CGST {r / 2:g}%", p["cgst"]), (f"Add: SGST {r / 2:g}%", p["sgst"])]
    if p["igst"]:
        totals.append((f"Add: IGST {r:g}%", p["igst"]))
    if not (p["cgst"] or p["sgst"] or p["igst"]):
        totals.append((f"Add: GST {r:g}%", 0.0))
    totals += [("Rounding", p["round_off"]), ("Invoice total (Rs.)", p["grand_total"])]
    y += 24
    for i, (label, v) in enumerate(totals):
        last = i == len(totals) - 1
        text(640, y, label, font(32) if last else f)
        text(W - 60, y, mi.money(v), font(32) if last else f, anchor="ra")
        y += 46
    dr.line([40, y + 10, W - 40, y + 10], fill="black", width=2)
    text(60, H - 140, "For the supplier: signature not needed (synthetic)", small)
    dr.text((W // 2, H - 50), "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT - FOR TESTING ONLY", font=small, fill=(150, 60, 0), anchor="mm")
    img.save(path)
    return path


def serif(case, spec, path, rng):
    return draw_b(case, spec, path, rng, lambda size: ImageFont.truetype(SERIF, size))


def specs(rng: random.Random) -> list[dict]:
    base = [{k: v for k, v in s.items() if k != "scan"} for s in mi.SPECS if "dup_of" not in s]
    base += [dict(persona=p, inter=i % 2 == 0, lines=1 + i % 4) for i, p in enumerate(mi.PERSONAS)]
    rng.shuffle(base)
    return base


def build(spec: dict, rng: random.Random) -> dict:
    want = mi.expected(spec)
    for _ in range(300):
        case = mi.build(spec, rng)
        res = mi.rules.check(case["gold"], today=mi.CHECK_DATE)
        if (res["decision"], sorted(res["failed_rules"])) == want:
            return case
    raise SystemExit(f"could not build {spec}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "fresh"))
    ap.add_argument("--seed", type=int, default=2212)
    a = ap.parse_args()
    out = Path(a.out)
    (out / "pages").mkdir(parents=True, exist_ok=True)
    rng, rows, n = random.Random(a.seed), [], 0
    for i, spec in enumerate(specs(rng), 1):
        case = build(spec, rng)
        decision, failed = mi.expected(spec)
        if spec.get("page"):
            layout, cond = "A", "clean"  # the damage is the condition, and it is drawn for layout A only
        else:
            layout, cond = "AB"[n % 2], ms.CONDITIONS[n // 2 % 6]
            n += 1
        cid = f"new_{i:03d}"
        dst, src = out / "pages" / f"{cid}.jpg", out / "pages" / f"{cid}_src.png"
        (mi.draw_page if layout == "A" else serif)(case, spec, src, rng)
        note = ms.make_page(cond, {"gold_fields": case["gold"]}, src, dst, i, rng, np.random.default_rng([a.seed, i]),
                            mi.draw_page if layout == "A" else draw_b)
        src.unlink()
        rows.append({"case_id": cid, "condition": cond, "layout": layout, "image": f"pages/{cid}.jpg", **note,
                     "plan": "+".join(spec.get("faults", [])) or spec.get("page") or spec.get("doc") or "clean",
                     "expected_decision": decision, "expected_failed_rules": failed, "gold_fields": case["gold"]})
    with open(out / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    count = lambda k: {v: sum(r[k] == v for r in rows) for v in dict.fromkeys(r[k] for r in rows)}
    print(f"wrote {len(rows)} pages to {out}: {count('expected_decision')} {count('layout')} {count('condition')}")


if __name__ == "__main__":
    main()

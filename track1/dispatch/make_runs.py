"""48 new trucks for two repairs of 28 December 2026. The e-way bill number of every truck has a digit three to five times in a row, because
Patram had read 448333680696 as 4483333680696 on one truck of the 504, and some trucks have a fourth page behind the three papers.

  20  in order                                                                                     GO
   8  in order, with a weighbridge slip or an empty sheet behind the papers                        GO
   8  in order, but an invoice, e-way bill or lorry receipt of another truck lies behind them      PERSON
   6  another digit in the e-way bill number of the receipt                                        HOLD
   6  the receipt has one digit of the row too many or too few: it cannot be told from a misreading PERSON

runs2 is a second set of 48 with new values, more numbers with a digit too many or too few, and other papers at the back (weighment slip, gate pass, packing list),
drawn after the first reading of `runs` had shown two mistakes of the repair (results_gate_runs_first.json).

Drawn and frozen before anything was read.   python track1/dispatch/make_runs.py [runs2]
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter

import make_cases as M
import numpy as np

NAME, SEED = "runs", 281226
C, DOCS = "clean", ("invoice", "eway_bill", "lorry_receipt")
SCANS = [(C, C, C), (C, C, "photo"), ("photocopy", C, C), (C, "faded", C), (C, C, "skew"), (C, "photo", C), (C, C, "photocopy"), ("skew", C, C)]
PLAN = [("GO", "")] * 20 + [("GO", "slip"), ("GO", "blank")] * 4 + [("PERSON", "second " + d) for d in (*DOCS, *DOCS, "invoice", "lorry_receipt")] + [("HOLD", "bill_no_receipt")] * 6 + [
    ("PERSON", "row too long"), ("PERSON", "row too short")] * 3

PLAN2 = [("GO", "")] * 14 + [("GO", w) for w in ("slip", "weighment", "gate pass", "packing list", "blank")] * 2 + [("PERSON", "second " + d) for d in DOCS] * 2 + [("HOLD", "bill_no_receipt")] * 6 + [
    ("PERSON", "row too long"), ("PERSON", "row too short")] * 6


def back(c: dict, what: str, rng: random.Random) -> M.Page:
    """A page that only accompanies the papers."""
    v, i, p = c["lorry_receipt"], c["info"], M.Page(rng.choice(["sans", "serif", "mono"]))
    title, rows = {
        "weighment": ("SHREE BALAJI DHARAM KANTA", [("Weighment No.", rng.randint(1000, 9999)), ("Lorry", v["vehicle_number"]), ("Loaded weight", f"{i['weight'] + 7900} kg"), ("Empty weight", "7900 kg"), ("Goods", f"{i['weight']} kg"),
                                                    ("Charges", "Rs 60")]),
        "gate pass": ("OUTWARD GATE PASS", [("Pass No.", rng.randint(100, 999)), ("Vehicle", v["vehicle_number"]), ("Packages", v["packages"]), ("Time out", f"{rng.randint(9, 18)}:{rng.randint(10, 59)}"), ("Guard", "signed")]),
        "packing list": ("PACKING LIST", [("Invoice", v["invoice_number"]), *((f"Carton {k} to {k + 11}", f"{i['goods']}, 12 cartons") for k in range(1, v["packages"], 12))][:12])}[what]
    p.text((M.W // 2, 90), title, 36, anchor="ma")
    for k, (a, b) in enumerate(rows):
        p.text((120, 220 + 64 * k), a, 26)
        p.text((520, 220 + 64 * k), b, 26)
    return p


def number(rng: random.Random) -> tuple[str, int]:
    """12 digits, one of them 3 to 5 times in a row -> the number and where the row begins."""
    n, at, d = rng.randint(3, 5), rng.randint(2, 7), rng.choice("0123456789")
    other = [x for x in "0123456789" if x != d]
    head = rng.choice("12345678") + "".join(rng.choice("0123456789") for _ in range(at - 2)) + rng.choice(other)
    return head + d * n + rng.choice(other) + "".join(rng.choice("0123456789") for _ in range(12 - at - n - 1)), at


def main(NAME: str, SEED: int, PLAN: list) -> None:
    out = M.HERE / NAME
    (out / "pages").mkdir(parents=True, exist_ok=True)
    rng, nprng, rows = random.Random(SEED), np.random.default_rng(SEED), []
    for n, (outcome, what) in enumerate(PLAN, 1):
        cid, scans, hand = f"{NAME}_{n:02d}", SCANS[n % 8], n % 4 == 0
        c = M.build((outcome, "", scans, hand), rng)
        c["info"]["supply"] = True
        bill, at = number(rng)
        c["eway_bill"]["bill_number"] = c["lorry_receipt"]["bill_number"] = bill
        if what == "bill_no_receipt":
            c["lorry_receipt"]["bill_number"] = M.other_digit(bill, rng)
        elif what.startswith("row"):
            c["lorry_receipt"]["bill_number"] = bill[:at] + (bill[at] if what == "row too long" else "") + bill[at:] if what == "row too long" else bill[:at] + bill[at + 1:]
        draw = {"invoice": M.draw_invoice, "eway_bill": M.draw_bill, "lorry_receipt": lambda x, r: M.draw_receipt(x, r, hand)}
        pages = [draw[d](c, rng) for d in DOCS]
        if what == "slip":
            pages.append(M.draw_weighbridge(c, rng))
        elif what in ("weighment", "gate pass", "packing list"):
            pages.append(back(c, what, rng))
        elif what == "blank":
            pages.append(M.Page())
        elif what.startswith("second"):
            pages.append(draw[what[7:]](M.build(("GO", "", scans, hand), rng), rng))
        files = {}
        for k, (page, cond) in enumerate(zip(pages, (*scans, C))):
            f = out / "pages" / f"{cid}_p{k + 1}.jpg"
            M.scan(page.img, cond, rng, nprng).save(f, quality=88 if cond == C else 62)
            files[(*DOCS, "behind")[k]] = f"pages/{f.name}"
        rows.append({"case_id": cid, "expected": outcome, "what": what or "clean papers", "scans": list(scans), "handwritten_receipt": hand, "files": files, "gold": {d: c[d] for d in DOCS}})
    (out / "cases.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(len(rows), "trucks", dict(Counter(r["expected"] for r in rows)))


if __name__ == "__main__":
    main(*(("runs2", 281227, PLAN2) if "runs2" in sys.argv else (NAME, SEED, PLAN)))

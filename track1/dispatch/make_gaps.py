"""Trucks whose bundle of papers is not complete, and the small pack for a new Playground account.

The other sets (make_cases.py) always hold three pages in the right order. Here a paper is missing, a sheet is blank, the papers lie in another
order, or there is a fourth page. As everywhere, every paper is invented and the expected outcome is written before anything is read.

  no_invoice, no_bill, no_receipt     two pages only; the pages after the gap move up, as they do in a real scan        PERSON
  blank_bill, blank_receipt           an empty sheet lies where the paper should be                                      PERSON
  order_bill_receipt, invoice_last    all three papers, in another order: the workflow reads by page, so a person sorts  PERSON
  (The Playground does not stop when a PDF has no page 3: it reads page 1 again. run_cases.py does the same.)
  extra_front                         a weighbridge slip lies on top                                                     PERSON
  extra_back                          a weighbridge slip lies at the end: harmless                                       GO

  gapdev   9 trucks, one of each kind, for building
  gaps     18 trucks, two of each kind with new values, read once after the workflow was frozen
  pack     15 trucks of all kinds: 15 x 55 = 825 credits, so that a new account with 1,000 credits can run them all

Usage: python track1/dispatch/make_gaps.py [--only gapdev]
"""
from __future__ import annotations

import argparse
import csv
import json
import random

import numpy as np

import make_cases as M

DOCS = ("invoice", "eway_bill", "lorry_receipt")
ORDER = {  # what lies on page 1, 2, 3, 4
    "no_invoice": ("eway_bill", "lorry_receipt"), "no_bill": ("invoice", "lorry_receipt"), "no_receipt": ("invoice", "eway_bill"),
    "blank_bill": ("invoice", "blank", "lorry_receipt"), "blank_receipt": ("invoice", "eway_bill", "blank"),
    "order_bill_receipt": ("invoice", "lorry_receipt", "eway_bill"), "invoice_last": ("eway_bill", "lorry_receipt", "invoice"),
    "extra_front": ("slip", *DOCS), "extra_back": (*DOCS, "slip"),
}
CLEAN = ("clean", "clean", "clean")
SCANS = [CLEAN, ("clean", "photo", "photocopy"), ("skew", "clean", "clean"), ("photocopy", "clean", "blur"), ("clean", "faded", "clean")]
GAPS = [("GO" if k == "extra_back" else "PERSON", k) for k in ORDER]
PACK = [
    ("GO", "", CLEAN, False), ("GO", "last_valid_day", CLEAN, False), ("GO", "", ("photocopy", "clean", "skew"), True),
    ("GO", "harmless_stamp", CLEAN, False), ("GO", "inject", CLEAN, False),
    ("HOLD", "vehicle_digit", CLEAN, False), ("HOLD", "expired", CLEAN, False), ("HOLD", "value", ("clean", "photo", "clean"), False),
    ("HOLD", "too_long", CLEAN, False), ("HOLD", "packages", CLEAN, True), ("HOLD", "seller_other", CLEAN, False),
    ("PERSON", "altered_vehicle", CLEAN, False), ("PERSON", "smudged_validity", CLEAN, False), ("PERSON", "no_bill", CLEAN, False),
    ("PERSON", "wrong_receipt", CLEAN, False),
]


def blank(rng: random.Random):
    return M.Page()  # only the banner that marks every page as invented


def make(name: str, specs: list, seed: int) -> None:
    out = M.HERE / name
    (out / "pages").mkdir(parents=True, exist_ok=True)
    (out / "pdf").mkdir(exist_ok=True)
    rng, nprng, rows = random.Random(seed), np.random.default_rng(seed), []
    for n, (outcome, what, scans, hand) in enumerate(specs, 1):
        cid = f"{name}_{n:02d}"
        c = M.build((outcome, "" if what in ORDER else what, scans, hand), rng)
        c["info"]["supply"] = False
        pages = {"invoice": M.draw_invoice(c, rng), "eway_bill": M.draw_bill(c, rng), "lorry_receipt": M.draw_receipt(c, rng, hand)}
        M.damage(pages, c, what, rng)
        order = ORDER.get(what, DOCS)
        files, sheets = {}, []
        for k, doc in enumerate(order):
            page = pages.get(doc) or (blank(rng) if doc == "blank" else M.draw_weighbridge(c, rng))
            cond = scans[DOCS.index(doc)] if doc in DOCS else "clean"
            f = out / "pages" / f"{cid}_p{k + 1}_{doc}.jpg"
            M.scan(page.img, cond, rng, nprng).save(f, quality=88 if cond == "clean" else 62)
            sheets.append(M.Image.open(f).convert("RGB"))
            if k < 3:
                files[DOCS[k]] = f"pages/{f.name}"  # what the workflow sees where it expects this paper
        sheets[0].save(out / "pdf" / f"{cid}.pdf", save_all=True, append_images=sheets[1:], resolution=150, quality=90)
        rows.append({"case_id": cid, "expected": outcome, "what": what or "clean papers", "scans": list(scans), "handwritten_receipt": hand,
                     "files": {d: files.get(d) for d in DOCS}, "gold": {k: c[k] for k in DOCS}, "tax": c["info"]["tax"],
                     **({"order": list(order)} if order != DOCS else {})})
    with open(out / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    with open(out / "expected.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["case_id", "expected", "what", "invoice_scan", "eway_bill_scan", "lorry_receipt_scan", "handwritten_receipt"])
        w.writerows([r["case_id"], r["expected"], r["what"], *r["scans"], r["handwritten_receipt"]] for r in rows)
    print(f"{name}: {len(rows)} trucks", {o: sum(r["expected"] == o for r in rows) for o in ("GO", "HOLD", "PERSON")})


SETS = {
    "gapdev": ([(o, k, CLEAN, False) for o, k in GAPS], 60713),
    "gaps": ([(o, k, SCANS[i % 5], i % 3 == 0) for i, (o, k) in enumerate(GAPS * 2)], 71993),
    "pack": (PACK, 84127),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(SETS))
    a = ap.parse_args()
    for name, (specs, seed) in SETS.items():
        if a.only in (None, name):
            make(name, specs, seed)


if __name__ == "__main__":
    main()

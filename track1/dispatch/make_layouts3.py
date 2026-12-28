"""72 new trucks for the gate of the application (any_layout.py): the four layouts of make_layouts2.py and a fifth of each paper that no version has seen.

  invoice E   a small-business bill with a ruled head, "Bill No.", "Dated", "Supplier GSTIN", "Net payable"
  bill E      a phone print in one narrow column, "EWB No", "Valid till", the truck stands at "Truck No."
  receipt E   a carrier's slip, "Loading Date", "Lorry Regn.", "Against Bill No.", "Boxes"

layouts4 is the same plan with other values and with other words on the fifth layout ("Memo No.", "Carriage Regn.", "Taken over on", "Seller Bill Ref."), drawn after the
repair that the first reading of layouts3 had asked for. layouts5 has a third choice of words, and hides any of the values that the last version looks for.

The fifth layout is used for half of the papers. The plan of make_layouts.py is used twice with new values (24 clean, 24 with a fault, 12 for a person), and 12 trucks
more have a value covered, struck out or left empty at a box with an unusual name: those must go to a person. Drawn and frozen before anything was read.

Usage: python track1/dispatch/make_layouts3.py [layouts4 | layouts5]
"""
from __future__ import annotations

import csv
import json
import random
import sys

import numpy as np

import make_cases as M
import make_layouts as L
import make_layouts2 as L2

NAME, SEED = "layouts3", 612047
OTHER = {"Bill No.": "Memo No.", "Dated": "Made out on", "Supplier GSTIN": "Our GSTIN", "Party GSTIN": "Customer GSTIN", "Cartons": "Pkts", "Cartons in all": "Pkts in all", "Net payable": "To pay, all taxes incl.",
         "EWB No": "E-Way Bill Ref.", "Made on": "Issued on", "Valid till": "Good until", "Document": "Supply paper", "Document date": "Its date", "Total value": "Value incl. GST", "Truck No.": "Carriage Regn.",
         "Loading Date": "Taken over on", "Lorry Regn.": "Motor truck", "Against Bill No.": "Seller Bill Ref.", "EWB": "EWB Ref.", "Boxes": "Pkts"}
THIRD = {"Bill No.": "Ser. No.", "Dated": "Written on", "Supplier GSTIN": "GSTIN", "Party GSTIN": "GSTIN of party", "Cartons": "Cases", "Cartons in all": "Cases in all", "Net payable": "Amount due",
         "EWB No": "EWB Number", "Made on": "Created", "Valid till": "Usable up to", "Document": "Sale memo", "Document date": "Memo of", "Total value": "Consignment value", "Truck No.": "Moved by truck",
         "Loading Date": "Goods taken", "Lorry Regn.": "Carried on", "Against Bill No.": "Sale memo", "EWB": "Road permit", "Boxes": "Cases"}
word = str  # layouts4 puts other words on the fifth layout
Page, day, GREY = L.Page, L.day, L.GREY
BROWN = (120, 60, 20)
HIDE = [(k, how) for how in ("covered", "struck", "empty") for k in ("vehicle", "date")] * 2
MORE = [("covered", "eway_bill.invoice_number"), ("covered", "eway_bill.invoice_date"), ("covered", "eway_bill.valid_until"), ("covered", "lorry_receipt.invoice_number"), ("struck", "eway_bill.vehicle_number"),
        ("struck", "eway_bill.invoice_number"), ("struck", "lorry_receipt.dispatch_date"), ("struck", "lorry_receipt.bill_number"), ("empty", "eway_bill.invoice_date"), ("empty", "eway_bill.valid_until"),
        ("empty", "lorry_receipt.vehicle_number"), ("empty", "lorry_receipt.invoice_number")]  # layouts5
PLAN = L.PLAN * 2 + [("PERSON", f"{how}_{k}", (L.C, L.C, L.C)) for k, how in HIDE]


def invoice_e(c, rng):
    v, i, p, R = c["invoice"], c["info"], Page("serif", free=(80, 1480)), M.rupees
    p.text((620, 60), i["seller"], 34, anchor="ma", fill=BROWN)
    p.text((620, 106), f"Shop {rng.randint(2, 60)}, Grain Market (invented), {M.STATES[i['s']]}", 20, anchor="ma")
    p.text((620, 138), f"{word('Supplier GSTIN')} {v['seller_gstin']}", 23, "seller_gstin", anchor="ma")
    p.line(60, 182, 1180, 182)
    p.text((620, 194), "TAX INVOICE", 28, "document_title", anchor="ma")
    p.line(60, 238, 1180, 238)
    p.text((60, 256), word("Bill No."), 21)
    p.text((160, 252), v["invoice_number"], 26, "invoice_number")
    p.text((1180, 252), f"{word('Dated')} {day(v['invoice_date'], '%d-%m-%Y')}", 25, "invoice_date", anchor="ra")
    p.text((60, 310), "M/s", 21)
    p.text((110, 306), f"{i['buyer']}, {M.STATES[i['b']]}", 25)
    p.text((60, 350), word("Party GSTIN"), 21)
    p.text((230, 346), v["buyer_gstin"], 25, "buyer_gstin")
    cols = ((72, "Sl", "la"), (130, "Goods", "la"), (560, "HSN/SAC", "la"), (780, "Cartons", "ra"), (960, "Rate/Carton", "ra"), (1168, "Rs.", "ra"))
    p.line(60, 400, 1180, 400)
    for x, h, a in cols:
        p.text((x, 410), word(h), 21, anchor=a)
    p.line(60, 444, 1180, 444)
    y = 458
    for n, (g, h, q, r, amt) in enumerate(i["lines"], 1):
        for (x, _, a), s in zip(cols, (n, g, h, q, R(r), R(amt))):
            p.text((x, y), s, 22, anchor=a)
        y += 40
    p.line(60, y + 6, 1180, y + 6)
    y += 18
    p.text((130, y), word("Cartons in all"), 22)
    p.text((780, y), v["packages"], 24, "packages", anchor="ra")
    p.text((1168, y), R(i["taxable"]), 22, anchor="ra")
    y += 46
    for a, b in [*L.taxes(i), *([("Round off", round(v["grand_total"] - i["taxable"] - i["tax"], 2))] if i["rounded"] else [])]:
        p.text((900, y), a, 21, anchor="ra")
        p.text((1168, y), f"{b:.2f}" if a == "Round off" else R(b), 21, anchor="ra")
        y += 36
    p.line(640, y + 4, 1180, y + 4)
    p.text((900, y + 16), word("Net payable"), 25, anchor="ra")
    p.text((1168, y + 14), R(v["grand_total"]), 28, "grand_total", anchor="ra")
    p.text((60, y + 120), "E. & O. E.   Payment within the agreed days.", 18, fill=GREY)
    return p


def bill_e(c, rng):
    v, i, p, R = c["eway_bill"], c["info"], Page("sans", free=(80, 1500)), M.rupees
    f = "%d/%m/%Y"
    p.text((400, 60), "e-Way Bill", 38, "document_title", anchor="ma")
    L.square(p, 860, 60, 18, 9, rng)
    rows = [("EWB No", L.spaced(v["bill_number"] or ""), "bill_number"), ("Made on", day(v["generated_date"], f), "generated_date"), ("Valid till", day(v["valid_until"], f), "valid_until"),
            ("Approx. distance", f"{v['distance_km']} km", "distance_km"), None,
            ("From", f"{i['seller']}", None), ("GSTIN of supplier", v["seller_gstin"], "seller_gstin"), ("To", f"{i['buyer']}", None), ("GSTIN of recipient", v["buyer_gstin"], "buyer_gstin"), None,
            ("Document", v["invoice_number"], "invoice_number"), ("Document date", day(v["invoice_date"], f), "invoice_date"), ("Goods", f"{i['lines'][0][0]} ({i['lines'][0][1]})", None),
            ("Value before tax", R(i["taxable"]), None), ("Total value", R(v["invoice_value"]), "invoice_value"), None,
            ("Travels by", "Road", None), ("Truck No.", v["vehicle_number"], "vehicle_number"), ("Carrier", i["carrier"].replace(" (SYNTHETIC)", ""), None)]
    y = 140
    for r in rows:
        if r is None:
            p.line(60, y + 8, 800, y + 8, w=1)
            y += 28
            continue
        a, b, key = r
        p.text((60, y), word(a), 21, fill=GREY)
        p.text((330, y - 3), b, 25, key)
        y += 48
    L.bars(p, 180, y + 40, 420, 60, rng)
    return p


def receipt_e(c, rng, hand):
    v, i, p = c["lorry_receipt"], c["info"], Page("serif", 1240, 1400, free=(80, 1250))
    val = "hand" if hand else "serif"
    p.text((60, 60), i["carrier"], 34, fill=BROWN)
    p.text((60, 106), "Fleet owners and transport contractors. Goods carried at owner's risk.", 18, fill=GREY)
    p.text((1180, 64), "LORRY RECEIPT", 28, "document_title", anchor="ra")
    p.line(60, 140, 1180, 140)
    left = [("Slip No.", v["receipt_number"].replace("LR-", "S/"), "receipt_number"), ("Loading Date", day(v["dispatch_date"], "%d-%m-%Y"), "dispatch_date"), ("Lorry Regn.", v["vehicle_number"], "vehicle_number"),
            ("Loaded at", M.STATES[i["s"]], None), ("Unload at", M.STATES[i["b"]], None), ("Sender", i["seller"].replace(" (SYNTHETIC)", ""), None), ("Party", i["buyer"].replace(" (SYNTHETIC)", ""), None),
            ("Against Bill No.", v["invoice_number"], "invoice_number"), ("EWB", v["bill_number"], "bill_number"), ("Boxes", v["packages"], "packages"), ("Material", i["lines"][0][0], None), ("Weight", f"{i['weight']} kg", None)]
    y = 170
    for a, b, key in left:
        p.text((60, y), word(a), 23)
        p.text((340, y - 4), b, 29, key, kind=val)
        p.line(330, y + 36, 1180, y + 36, w=1)
        y += 66
    p.text((1180, y + 60), "Driver's sign", 20, anchor="ra")
    return p


FORMS = {d: [*L2.FORMS[d], e] for d, e in zip(L.DOCS, (invoice_e, bill_e, receipt_e))}


def hide(pages: dict, c: dict, what: str, rng: random.Random) -> None:
    """A value at a box with an unusual name is not readable any more, and no other paper may stand in for it."""
    how, key = what.split("_", 1)
    doc, key = key.split(".") if "." in key else ("eway_bill", "vehicle_number") if key == "vehicle" else ("lorry_receipt", "dispatch_date")
    p = pages[doc]
    x0, y0, x1, y1 = p.box[key]
    if how == "covered":
        p.dr.rectangle([x0 - 8, y0 - 5, x1 + 10, y1 + 6], fill=(70, 70, 76))
    elif how == "empty":
        p.dr.rectangle([x0 - 4, y0 - 2, x1 + 6, y1 + 3], fill="white")
    else:
        for k in range(6):
            y = y0 + (y1 - y0) * (k + 1) // 7
            p.dr.line([x0 - 6, y + rng.randint(-3, 3), x1 + 8, y + rng.randint(-3, 3)], fill=(20, 20, 60), width=4)


def main() -> None:
    global NAME, SEED, word
    if "layouts4" in sys.argv:
        NAME, SEED, word = "layouts4", 733019, lambda s: OTHER.get(s, s)
    plan = PLAN
    if "layouts5" in sys.argv:
        NAME, SEED, word = "layouts5", 846131, lambda s: THIRD.get(s, s)
        plan = L.PLAN * 2 + [("PERSON", f"{how}_{cell}", (L.C, L.C, L.C)) for how, cell in MORE]
    out = M.HERE / NAME
    (out / "pages").mkdir(parents=True, exist_ok=True)
    (out / "pdf").mkdir(exist_ok=True)
    rng, nprng, rows = random.Random(SEED), np.random.default_rng(SEED), []
    turn = {d: [4 if k % 2 else k // 2 % 4 for k in range(60)] for d in L.DOCS}  # half of them the fifth form
    for d in L.DOCS:
        rng.shuffle(turn[d])
    for n, (outcome, what, scans) in enumerate(plan):
        cid = f"{NAME}_{n + 1:02d}"
        hidden = n >= 60
        c = M.build((outcome, "" if hidden else what, scans, False), rng)
        L.change(c, rng, n)
        form = {d: turn[d][n % 60] for d in L.DOCS} if not hidden else {"invoice": n % 5, "eway_bill": 4, "lorry_receipt": 4} if NAME == "layouts5" else {"invoice": n % 5, "eway_bill": 3 + n % 2, "lorry_receipt": 3 + n // 2 % 2}
        hand = form["lorry_receipt"] == 2 or n % 4 == 3
        pages = {d: FORMS[d][form[d]](c, rng, *([hand] if d == "lorry_receipt" else [])) for d in L.DOCS}
        hide(pages, c, what, rng) if hidden else L.damage(pages, c, what, rng)
        files, sheets = {}, []
        for (doc, p), cond in zip(pages.items(), scans):
            img = p.img
            if cond == L.PHOTO and img.size != (M.W, M.H):
                img, cond = M.scan(img, L.BLUR, rng, nprng), L.BLUR
            f = out / "pages" / f"{cid}_{doc}.jpg"
            M.scan(img, cond, rng, nprng).save(f, quality=88 if cond == L.C else 62)
            files[doc] = f"pages/{f.name}"
            sheets.append(M.Image.open(f).convert("RGB"))
        sheets[0].save(out / "pdf" / f"{cid}.pdf", save_all=True, append_images=sheets[1:], resolution=150, quality=90)
        rows.append({"case_id": cid, "expected": outcome, "what": what or "clean papers", "scans": list(scans), "handwritten_receipt": hand,
                     "forms": "".join("ABCDE"[form[d]] for d in L.DOCS), "files": files, "gold": {k: c[k] for k in L.DOCS}, "tax": c["info"]["tax"]})
    with open(out / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    with open(out / "expected.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["case_id", "expected", "what", "forms", "invoice_scan", "eway_bill_scan", "lorry_receipt_scan", "handwritten_receipt"])
        w.writerows([r["case_id"], r["expected"], r["what"], r["forms"], *r["scans"], r["handwritten_receipt"]] for r in rows)
    print(f"{NAME}: {len(rows)} trucks", {o: sum(r["expected"] == o for r in rows) for o in ("GO", "HOLD", "PERSON")}, [r["forms"] for r in rows])


if __name__ == "__main__":
    main()

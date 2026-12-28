"""60 new trucks for workflow6.json: the three layouts of make_layouts.py and a fourth of each paper that no version of the workflow has seen.

  invoice D   a letterhead with side boxes, "Invoice Serial No.", "Sold By", "Sold To", dates like 05.10.2026, "Amount payable incl. GST"
  bill D      a printed summary in sentences and boxes, "EWB Number", "Validity up to ... (11:59 PM)", taxable value and invoice value side by side
  receipt D   a courier-like docket, "Docket No.", "Vehicle Regn. No.", "Customer Invoice No.", "Articles"

The plan of make_layouts.py is used twice, with new values: 24 clean trucks, 24 with a fault, 12 for a person. Drawn and frozen before anything was read.

Usage: python track1/dispatch/make_layouts2.py
"""
from __future__ import annotations

import csv
import json
import random

import numpy as np

import make_cases as M
import make_layouts as L

NAME, SEED = "layouts2", 270311
Page, day, GREY = L.Page, L.day, L.GREY
GREEN = (30, 95, 70)


def invoice_d(c, rng):
    v, i, p, R = c["invoice"], c["info"], Page("serif", free=(80, 1500)), M.rupees
    p.text((60, 60), "GST INVOICE", 36, "document_title")
    p.text((1180, 66), "Original for Buyer", 19, anchor="ra", fill=GREY)
    for x, h, who, st, g, key in ((60, "Sold By", i["seller"], i["s"], v["seller_gstin"], "seller_gstin"), (630, "Sold To", i["buyer"], i["b"], v["buyer_gstin"], "buyer_gstin")):
        p.frame(x, 130, x + 550, 320, w=1)
        p.text((x + 14, 138), h, 19, fill=GREEN)
        p.text((x + 14, 168), who, 26)
        p.text((x + 14, 206), f"{rng.randint(2, 90)}, Station Road (invented), {M.STATES[st]}", 20)
        p.text((x + 14, 250), "GST No.", 20)
        p.text((x + 110, 247), g, 24, key)
    rows = [("Invoice Serial No.", v["invoice_number"], "invoice_number"), ("Dt. of Invoice", day(v["invoice_date"], "%d.%m.%Y"), "invoice_date"), ("Place of Supply", M.STATES[i["b"]], None)]
    for k, (a, b, key) in enumerate(rows):
        x = 60 + 373 * k
        p.frame(x, 340, x + 373, 424, w=1)
        p.text((x + 12, 348), a, 18, fill=GREY)
        p.text((x + 12, 378), b, 25, key)
    cols = ((72, "Description", "la"), (520, "HSN", "la"), (720, "No. of Pkgs", "ra"), (900, "Unit Price", "ra"), (1168, "Value", "ra"))
    for x, h, a in cols:
        p.text((x, 460), h, 21, anchor=a, fill=GREEN)
    p.line(60, 494, 1180, 494)
    y = 510
    for g, h, q, r, amt in i["lines"]:
        for (x, _, a), s in zip(cols, (g, h, q, R(r), R(amt))):
            p.text((x, y), s, 22, anchor=a)
        y += 42
    p.line(60, y + 6, 1180, y + 6)
    y += 20
    p.text((72, y), "Total packages", 22)
    p.text((720, y), v["packages"], 24, "packages", anchor="ra")
    p.text((1168, y), R(i["taxable"]), 22, anchor="ra")
    y += 50
    for a, b in [*L.taxes(i), *([("Rounded off", round(v["grand_total"] - i["taxable"] - i["tax"], 2))] if i["rounded"] else [])]:
        p.text((900, y), a, 21, anchor="ra")
        p.text((1168, y), f"{b:.2f}" if a == "Rounded off" else R(b), 21, anchor="ra")
        y += 36
    p.frame(560, y + 10, 1180, y + 70)
    p.text((576, y + 24), "Amount payable incl. GST", 24)
    p.text((1168, y + 22), R(v["grand_total"]), 28, "grand_total", anchor="ra")
    p.text((60, y + 130), "Goods once sold will not be taken back. Interest at 18% after the due date.", 18, fill=GREY)
    return p


def bill_d(c, rng):
    v, i, p, R = c["eway_bill"], c["info"], Page("sans", free=(80, 1450)), M.rupees
    f = "%d/%m/%Y"
    p.text((60, 62), "E-Way Bill (summary print)", 32, "document_title")
    L.square(p, 1020, 56, 18, 8, rng)
    p.text((60, 130), "EWB Number", 20, fill=GREY)
    p.text((60, 156), v["bill_number"], 34, "bill_number")
    p.text((60, 214), f"Generated on {day(v['generated_date'], f)} {rng.randint(1, 11):02d}:{rng.randint(10, 59)} AM", 22, "generated_date")
    p.text((60, 248), f"Validity up to {day(v['valid_until'], f)} 11:59 PM", 22, "valid_until")
    p.text((60, 282), f"Distance {v['distance_km']} KM", 22, "distance_km")
    y = 350
    for h, g, who, st, key in (("Consignor", v["seller_gstin"], i["seller"], i["s"], "seller_gstin"), ("Consignee", v["buyer_gstin"], i["buyer"], i["b"], "buyer_gstin")):
        p.dr.rectangle([60, y, 1180, y + 34], fill=(228, 236, 232))
        p.text((72, y + 6), h, 20, fill=GREEN)
        p.text((72, y + 46), f"{who}, {M.STATES[st]}", 23)
        p.text((72, y + 82), f"GSTIN: {g}", 23, key)
        y += 134
    p.dr.rectangle([60, y, 1180, y + 34], fill=(228, 236, 232))
    p.text((72, y + 6), "Document and value", 20, fill=GREEN)
    cells = [("Doc. No.", v["invoice_number"], "invoice_number"), ("Doc. Dt.", day(v["invoice_date"], f), "invoice_date"),
             ("Taxable Value (Rs.)", R(i["taxable"]), None), ("Invoice Value (Rs.)", R(v["invoice_value"]), "invoice_value")]
    for k, (a, b, key) in enumerate(cells):
        x = 72 + 280 * k
        p.text((x, y + 46), a, 19, fill=GREY)
        p.text((x, y + 74), b, 23, key)
    y += 134
    p.dr.rectangle([60, y, 1180, y + 34], fill=(228, 236, 232))
    p.text((72, y + 6), "Conveyance", 20, fill=GREEN)
    for x, a, b, key in ((72, "Mode", "Road", None), (352, "Conveyance No.", v["vehicle_number"], "vehicle_number"), (632, "Carrier", i["carrier"].replace(" (SYNTHETIC)", ""), None)):
        p.text((x, y + 46), a, 19, fill=GREY)
        p.text((x, y + 74), b, 23, key)
    y += 134
    p.text((72, y), f"Goods: {i['lines'][0][0]}, HSN {i['lines'][0][1]}", 21)
    L.bars(p, 460, y + 70, 300, 56, rng)
    return p


def receipt_d(c, rng, hand):
    v, i, p = c["lorry_receipt"], c["info"], Page("sans", 1754, 1000, free=(80, 900))
    val = "hand" if hand else "sans"
    p.dr.rectangle([0, 40, p.w, 130], fill=GREEN)
    p.text((60, 62), i["carrier"], 36, fill="white")
    p.text((1690, 68), "CONSIGNMENT NOTE (DOCKET)", 28, "document_title", anchor="ra", fill="white")
    rows = [[("Docket No.", v["receipt_number"].replace("LR-", "DKT"), "receipt_number"), ("Pick-up Date", day(v["dispatch_date"], "%d/%m/%Y"), "dispatch_date"), ("Vehicle Regn. No.", v["vehicle_number"], "vehicle_number")],
            [("Shipper", i["seller"].replace(" (SYNTHETIC)", ""), None), ("Receiver", i["buyer"].replace(" (SYNTHETIC)", ""), None), ("Route", f"{M.STATES[i['s']]} - {M.STATES[i['b']]}", None)],
            [("Customer Invoice No.", v["invoice_number"], "invoice_number"), ("e-Waybill No.", L.spaced(v["bill_number"] or ""), "bill_number"), ("Articles", v["packages"], "packages")],
            [("Said to contain", i["lines"][0][0], None), ("Charged weight", f"{i['weight']} kg", None), ("Payment", "To be billed", None)]]
    y = 160
    for row in rows:
        for k, (a, b, key) in enumerate(row):
            x = 60 + 545 * k
            p.frame(x, y, x + 545, y + 120, w=1)
            p.text((x + 14, y + 10), a, 20, fill=GREY)
            p.text((x + 14, y + 50), b, 30, key, kind=val)
        y += 120
    p.text((60, 680), "Received the above articles in good condition. Subject to the terms overleaf.", 19, fill=GREY)
    p.text((1690, 800), "Hub manager", 20, anchor="ra")
    return p


FORMS = {"invoice": [*L.FORMS["invoice"], invoice_d], "eway_bill": [*L.FORMS["eway_bill"], bill_d], "lorry_receipt": [*L.FORMS["lorry_receipt"], receipt_d]}


def main() -> None:
    out = M.HERE / NAME
    (out / "pages").mkdir(parents=True, exist_ok=True)
    (out / "pdf").mkdir(exist_ok=True)
    rng, nprng, rows = random.Random(SEED), np.random.default_rng(SEED), []
    turn = {d: [k % 4 for k in range(60)] for d in L.DOCS}  # each form 15 times, in an order of its own for each paper
    for d in L.DOCS:
        rng.shuffle(turn[d])
    for n, (outcome, what, scans) in enumerate(L.PLAN * 2):
        cid = f"{NAME}_{n + 1:02d}"
        c = M.build((outcome, what, scans, False), rng)
        L.change(c, rng, n)
        form = {d: turn[d][n] for d in L.DOCS}
        hand = form["lorry_receipt"] == 2 or n % 4 == 3
        pages = {d: FORMS[d][form[d]](c, rng, *([hand] if d == "lorry_receipt" else [])) for d in L.DOCS}
        L.damage(pages, c, what, rng)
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
                     "forms": "".join("ABCD"[form[d]] for d in L.DOCS), "files": files, "gold": {k: c[k] for k in L.DOCS}, "tax": c["info"]["tax"]})
    with open(out / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    with open(out / "expected.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["case_id", "expected", "what", "forms", "invoice_scan", "eway_bill_scan", "lorry_receipt_scan", "handwritten_receipt"])
        w.writerows([r["case_id"], r["expected"], r["what"], r["forms"], *r["scans"], r["handwritten_receipt"]] for r in rows)
    print(f"{NAME}: {len(rows)} trucks", {o: sum(r["expected"] == o for r in rows) for o in ("GO", "HOLD", "PERSON")}, [r["forms"] for r in rows])


if __name__ == "__main__":
    main()

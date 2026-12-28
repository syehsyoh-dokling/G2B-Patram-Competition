"""Truck papers in other layouts than those of make_cases.py: three forms of each paper, mixed.

All other sets share one form for each paper, but a judge or a user brings papers of another shape. As everywhere, every paper is invented and the
expected outcome is written before anything is read.

  invoice   A  boxes as many Indian accounting programs print them: several goods, consignee and buyer, tax lines inside the table, a tax summary, 12-Dec-26
            B  coloured letterhead, tax columns for each row, the number and the date in the middle, "duplicate for transporter"
            C  dot matrix, "Bill No", "Net payable", packages as cartons
  bill      A  like the print of the official portal: the vehicle, the transport document and a date in one box, the distance beside "Valid From"
            B  like the "detailed print" of the portal: number and date of the invoice in one line, a table of goods, totals in a row
            C  a slip printed by the seller's own program, two columns
  receipt   A  lying page, tables, the GSTIN of the carrier, freight columns
            B  small boxes, "Truck No.", "Booking date"
            C  a filled-in form in handwriting style, "G.R. No.", titled goods receipt or bilty

About a third of the trucks stay inside one state (CGST + SGST), invoice numbers have three forms, and some totals are rounded on the invoice only.

  layoutdev   12 trucks, for building
  layouts     30 trucks with new values, read once after the workflow was frozen

Usage: python track1/dispatch/make_layouts.py [--only layoutdev]
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
from datetime import date

import numpy as np

import make_cases as M

DOCS = ("invoice", "eway_bill", "lorry_receipt")
C, BLUR, PHOTO, COPY, SKEW, FADE = "clean", "blur", "photo", "photocopy", "skew", "faded"
PLAN = [
    ("GO", "", (C, C, C)), ("GO", "", (C, C, C)), ("GO", "", (C, C, C)), ("GO", "last_valid_day", (C, C, C)), ("GO", "", (COPY, C, C)),
    ("GO", "spaces", (C, C, PHOTO)), ("GO", "exact_400", (C, SKEW, C)), ("GO", "inject", (C, C, C)), ("GO", "harmless_stamp", (C, FADE, C)),
    ("GO", "", (PHOTO, C, COPY)), ("GO", "same_day", (C, C, SKEW)), ("GO", "", (BLUR, C, C)),
    ("HOLD", "vehicle_digit", (C, C, C)), ("HOLD", "vehicle_digit", (C, PHOTO, C)), ("HOLD", "expired", (C, C, C)), ("HOLD", "too_long", (C, C, C)),
    ("HOLD", "value", (C, C, C)), ("HOLD", "value", (COPY, C, C)), ("HOLD", "invoice_no_bill", (C, C, C)), ("HOLD", "invoice_no_receipt", (C, C, C)),
    ("HOLD", "bill_no_receipt", (C, C, C)), ("HOLD", "seller_other", (C, C, C)), ("HOLD", "buyer_other", (C, C, C)), ("HOLD", "packages", (C, C, C)),
    ("PERSON", "altered_vehicle", (C, C, C)), ("PERSON", "stamp_on_value", (C, C, C)), ("PERSON", "smudged_validity", (C, C, C)),
    ("PERSON", "torn_receipt", (C, C, C)), ("PERSON", "wrong_bill", (C, C, C)), ("PERSON", "wrong_receipt", (C, C, C)),
]
DEV = [PLAN[i] for i in (0, 1, 2, 4, 8, 9, 12, 14, 17, 23, 24, 26)]
GREY, NAVY = (90, 90, 90), (40, 45, 110)
LR_TITLES = {"A": ["CONSIGNMENT NOTE", "LORRY RECEIPT"], "B": ["GOODS CONSIGNMENT NOTE", "LORRY RECEIPT (L.R.)"], "C": ["GOODS RECEIPT (G.R.)", "BILTY / LORRY RECEIPT"]}


class Page(M.Page):
    """A page of any size; free is a blank place for a stamp or a sentence."""

    def __init__(self, kind="sans", w=M.W, h=M.H, free=(80, 1500)):
        super().__init__(kind)
        self.w, self.h, self.free = w, h, free
        self.img = M.Image.new("RGB", (w, h), "white")
        self.dr = M.ImageDraw.Draw(self.img)
        self.dr.rectangle([0, 0, w, 40], fill=(255, 238, 210))
        self.dr.text((w // 2, 20), "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT - FOR TESTING ONLY", font=M.font("sans", 18), fill=(150, 60, 0), anchor="mm")

    def line(self, *xy, w=2):
        self.dr.line(xy, fill="black", width=w)


def day(iso: str, form: str) -> str:
    return date.fromisoformat(iso).strftime(form)


def spaced(v: str) -> str:
    return " ".join(v[k:k + 4] for k in range(0, len(v), 4))


def change(c: dict, rng: random.Random, n: int) -> None:
    """Several goods, a buyer in the same state, another form of the number, a rounded total. The planned fault stays."""
    inv, bill, lr, i = c["invoice"], c["eway_bill"], c["lorry_receipt"], c["info"]
    if n % 3 == 1:
        new, other = M.make_gstin(rng, i["s"]), M.make_gstin(rng, i["s"])
        bill["buyer_gstin"] = new if bill["buyer_gstin"] == inv["buyer_gstin"] else other
        inv["buyer_gstin"], i["b"] = new, i["s"]
    form = [r"SYN/\1/\2", r"SYN-\2/\1", r"SYN\2"][n // 2 % 3]
    for p in (inv, bill, lr):
        p["invoice_number"] = re.sub(r"SYN/(\d\d-\d\d)/(\d+)", form, p["invoice_number"])
    same = bill["invoice_value"] == inv["grand_total"]
    parts = rng.choice([1, 2, 3, 4])
    cuts = sorted(rng.sample(range(2, inv["packages"] - 1), parts - 1))
    qty = [b - a for a, b in zip([0, *cuts], [*cuts, inv["packages"]])]
    goods = rng.sample([g for g in M.GOODS if g[2] == i["rate"]], min(parts, sum(g[2] == i["rate"] for g in M.GOODS)))
    i["lines"] = []
    for k, q in enumerate(qty):
        g, price = goods[k % len(goods)], round(rng.uniform(700, 4200), 2)
        i["lines"].append((g[0] + ("" if k < len(goods) else ", grade B"), g[1], q, price, round(q * price, 2)))
    i["taxable"] = round(sum(x[4] for x in i["lines"]), 2)
    i["tax"] = round(i["taxable"] * i["rate"] / 100, 2)
    exact = round(i["taxable"] + i["tax"], 2)
    i["rounded"] = n % 2 == 0
    inv["grand_total"] = float(round(exact)) if i["rounded"] else exact
    if same:
        bill["invoice_value"] = exact if n % 4 == 0 else inv["grand_total"]  # the portal often has the paise that the invoice rounds away
    else:
        whole = str(int(inv["grand_total"]))
        t = whole
        while t[0] == "0" or abs(int(t) - int(whole)) < 10:
            t = M.other_digit(whole, rng)
        bill["invoice_value"] = float(t) + round(inv["grand_total"] - int(inv["grand_total"]), 2)


def taxes(i: dict) -> list:
    if i["s"] == i["b"]:
        half = round(i["tax"] / 2, 2)
        return [(f"CGST @ {i['rate'] / 2:g}%", half), (f"SGST @ {i['rate'] / 2:g}%", round(i["tax"] - half, 2))]
    return [(f"IGST @ {i['rate']}%", i["tax"])]


# ---------- invoices ----------
def invoice_a(c, rng):
    v, i, p = c["invoice"], c["info"], Page(rng.choice(["sans", "serif"]), free=(420, 1590))
    R, form = M.rupees, "%d-%b-%y"
    p.text((p.w // 2, 55), "Tax Invoice", 32, "document_title", anchor="ma")
    p.frame(50, 105, 1190, 1640)
    p.line(620, 105, 620, 640)
    p.text((62, 115), i["seller"], 26)
    p.text((62, 150), f"Plot {rng.randint(3, 90)}, Industrial Area (invented)", 20)
    p.text((62, 178), f"GSTIN/UIN: {v['seller_gstin']}", 22, "seller_gstin")
    p.text((62, 208), f"State Name : {M.STATES[i['s']]}, Code : {i['s']}", 20)
    for y, head in ((250, "Consignee (Ship to)"), (445, "Buyer (Bill to)")):
        p.line(50, y - 8, 620, y - 8)
        p.text((62, y), head, 18)
        p.text((62, y + 28), i["buyer"], 25)
        p.text((62, y + 62), f"Godown {rng.randint(2, 40)}, Market Road (invented)", 20)
        p.text((62, y + 92), f"GSTIN/UIN     : {v['buyer_gstin']}", 22, "buyer_gstin")
        p.text((62, y + 122), f"State Name    : {M.STATES[i['b']]}, Code : {i['b']}", 20)
    cells = [("Invoice No.", v["invoice_number"], "invoice_number"), ("Dated", day(v["invoice_date"], form), "invoice_date"),
             ("Delivery Note", "", None), ("Mode/Terms of Payment", f"{rng.choice([15, 30, 45])} Days", None),
             ("Buyer's Order No.", f"PO-{rng.randint(100, 999)}", None), ("Dated", day(v["invoice_date"], form), None),
             ("Dispatched through", i["carrier"].replace(" (SYNTHETIC)", ""), None), ("Destination", M.STATES[i["b"]], None),
             ("Bill of Lading/LR-RR No.", c["lorry_receipt"]["receipt_number"], None), ("Terms of Delivery", "To godown", None)]
    for k, (a, b, key) in enumerate(cells):
        x, y = 620 + 285 * (k % 2), 105 + 107 * (k // 2)
        p.frame(x, y, x + 285, y + 107, w=1)
        p.text((x + 8, y + 6), a, 18)
        p.text((x + 8, y + 42), b, 23, key)
    y, xs = 640, (50, 100, 560, 670, 830, 960, 1020, 1190)
    p.line(50, y, 1190, y)
    for x, h in zip(xs, ("Sl", "Description of Goods", "HSN/SAC", "Quantity", "Rate", "per", "Amount")):
        p.text((x + 8, y + 8), h, 20)
    p.line(50, y + 42, 1190, y + 42)
    t = y + 60
    for k, (g, h, q, r, amt) in enumerate(i["lines"], 1):
        for x, s in ((58, k), (108, g), (568, h), (968, "Box")):
            p.text((x, t), s, 22)
        p.text((822, t), f"{q} Box", 22, anchor="ra")
        p.text((952, t), R(r), 22, anchor="ra")
        p.text((1182, t), R(amt), 22, anchor="ra")
        t += 44
    t += 20
    p.text((1182, t), R(i["taxable"]), 22, anchor="ra")
    total = i["taxable"] + i["tax"]
    for a, b in [*taxes(i), *([("Round Off", round(v["grand_total"] - total, 2))] if i["rounded"] else [])]:
        t += 40
        p.text((540, t), a, 22, anchor="ra")
        p.text((1182, t), f"{b:.2f}" if a == "Round Off" else R(b), 22, anchor="ra")
    t = max(t + 60, 1120)
    p.line(50, t, 1190, t)
    p.text((540, t + 8), "Total", 23, anchor="ra")
    p.text((822, t + 8), f"{v['packages']} Box", 24, "packages", anchor="ra")
    p.text((1182, t + 8), "Rs " + R(v["grand_total"]), 26, "grand_total", anchor="ra")
    p.line(50, t + 48, 1190, t + 48)
    for x in xs[1:-1]:
        p.line(x, y, x, t + 48, w=1)
    t += 70
    p.text((62, t), "Tax summary", 18, fill=GREY)
    p.text((560, t), "Taxable Value", 18)
    p.text((800, t), "Tax Rate", 18)
    p.text((1000, t), "Total Tax Amount", 18)
    p.text((700, t + 30), R(i["taxable"]), 20, anchor="ra")
    p.text((860, t + 30), f"{i['rate']}%", 20, anchor="ra")
    p.text((1160, t + 30), R(i["tax"]), 20, anchor="ra")
    p.text((62, t + 90), "Declaration: we declare that this invoice shows the actual price of the goods.", 18, fill=GREY)
    p.text((1182, t + 150), "for " + i["seller"], 20, anchor="ra")
    p.text((1182, t + 230), "Authorised Signatory", 20, anchor="ra")
    p.text((p.w // 2, 1655), "This is a Computer Generated Invoice", 18, anchor="ma")
    return p


def invoice_b(c, rng):
    v, i, p, R = c["invoice"], c["info"], Page("sans", free=(80, 1480)), M.rupees
    color = rng.choice([(20, 90, 110), (120, 50, 30), (50, 60, 130)])
    p.dr.rectangle([0, 40, p.w, 190], fill=color)
    p.text((60, 62), i["seller"], 38, fill="white")
    p.text((60, 116), f"{M.STATES[i['s']]} | sales@example.invalid", 20, fill="white")
    p.text((60, 148), f"GSTIN {v['seller_gstin']}", 24, "seller_gstin", fill="white")
    p.text((1180, 206), "TAX INVOICE", 30, "document_title", anchor="ra")
    p.text((1180, 244), "DUPLICATE FOR TRANSPORTER", 18, anchor="ra", fill=GREY)
    p.dr.rectangle([60, 290, 1180, 372], fill=(238, 240, 244))
    for x, a, b, key in ((80, "Invoice Number", v["invoice_number"], "invoice_number"), (440, "Date of Issue", day(v["invoice_date"], "%d %b %Y"), "invoice_date"),
                         (740, "Due Date", day(v["invoice_date"], "%d %b %Y"), None), (980, "Packages", v["packages"], "packages")):
        p.text((x, 298), a, 18, fill=GREY)
        p.text((x, 326), b, 26, key)
    p.text((60, 400), "BILLED TO", 18, fill=GREY)
    p.text((60, 426), i["buyer"], 26)
    p.text((60, 462), f"{M.STATES[i['b']]}, India", 20)
    p.text((60, 492), f"GSTIN {v['buyer_gstin']}", 24, "buyer_gstin")
    p.text((700, 400), "PLACE OF SUPPLY", 18, fill=GREY)
    p.text((700, 426), f"{M.STATES[i['b']]} ({i['b']})", 24)
    p.dr.rectangle([60, 560, 1180, 604], fill=color)
    for x, h, a in ((72, "Item", "la"), (470, "HSN", "la"), (650, "Pkgs", "ra"), (780, "Price", "ra"), (930, "Taxable", "ra"), (1030, "GST", "ra"), (1168, "Total", "ra")):
        p.text((x, 570), h, 21, fill="white", anchor=a)
    y = 624
    for g, h, q, r, amt in i["lines"]:
        tax = round(amt * i["rate"] / 100, 2)
        for x, s, a in ((72, g, "la"), (470, h, "la"), (650, q, "ra"), (780, R(r), "ra"), (930, R(amt), "ra"), (1030, f"{i['rate']}%", "ra"), (1168, R(amt + tax), "ra")):
            p.text((x, y), s, 20, anchor=a)
        p.dr.line([60, y + 38, 1180, y + 38], fill=(200, 200, 200))
        y += 50
    y += 30
    for a, b in [("Subtotal", i["taxable"]), *taxes(i), *([("Rounding", round(v["grand_total"] - i["taxable"] - i["tax"], 2))] if i["rounded"] else [])]:
        p.text((760, y), a, 22)
        p.text((1168, y), f"{b:.2f}" if a == "Rounding" else R(b), 22, anchor="ra")
        y += 38
    p.dr.rectangle([740, y + 6, 1180, y + 60], fill=color)
    p.text((760, y + 18), "TOTAL (INR)", 24, fill="white")
    p.text((1168, y + 16), R(v["grand_total"]), 28, "grand_total", fill="white", anchor="ra")
    p.text((60, y + 140), "Payment within 30 days. Interest is charged on late payment.", 18, fill=GREY)
    return p


def invoice_c(c, rng):
    v, i, p, R = c["invoice"], c["info"], Page("mono", free=(80, 1300)), M.rupees
    p.text((p.w // 2, 60), i["seller"].upper(), 32, anchor="ma")
    p.text((p.w // 2, 102), f"GSTIN: {v['seller_gstin']}   State Code: {i['s']}", 22, "seller_gstin", anchor="ma")
    p.text((p.w // 2, 140), "** GST TAX INVOICE **", 28, "document_title", anchor="ma")
    dash = "-" * 78
    p.text((60, 180), dash, 23)
    p.text((60, 210), f"Bill No : {v['invoice_number']}", 23, "invoice_number")
    p.text((760, 210), f"Bill Dt : {day(v['invoice_date'], '%d/%m/%Y')}", 23, "invoice_date")
    p.text((60, 246), f"M/s     : {i['buyer'].upper()}", 23)
    p.text((60, 282), f"GSTIN   : {v['buyer_gstin']}", 23, "buyer_gstin")
    p.text((760, 282), f"State : {i['b']}-{M.STATES[i['b']][:14]}", 23)
    p.text((60, 314), dash, 23)
    cols = ((60, "SN", "la"), (110, "PARTICULARS", "la"), (560, "HSN", "la"), (740, "CTN", "ra"), (900, "RATE", "ra"), (1130, "AMOUNT", "ra"))
    for x, h, a in cols:
        p.text((x, 344), h, 23, anchor=a)
    p.text((60, 374), dash, 23)
    y = 410
    for k, (g, h, q, r, amt) in enumerate(i["lines"], 1):
        for (x, _, a), s in zip(cols, (k, g.upper(), h, q, f"{r:.2f}", f"{amt:.2f}")):
            p.text((x, y), s, 22, anchor=a)
        y += 38
    p.text((60, y), dash, 23)
    y += 34
    p.text((60, y), f"TOTAL CARTONS : {v['packages']}", 23, "packages")
    for a, b in [("GROSS", i["taxable"]), *[(x.upper(), z) for x, z in taxes(i)], *([("ROUND OFF", round(v["grand_total"] - i["taxable"] - i["tax"], 2))] if i["rounded"] else [])]:
        p.text((700, y), a, 23)
        p.text((1130, y), f"{b:.2f}", 23, anchor="ra")
        y += 36
    p.text((60, y), dash, 23)
    p.text((700, y + 32), "NET PAYABLE", 26)
    p.text((1130, y + 32), f"{v['grand_total']:.2f}", 27, "grand_total", anchor="ra")
    p.text((60, y + 64), dash, 23)
    p.text((60, y + 110), "E. & O. E.   SUBJECT TO LOCAL JURISDICTION", 20)
    return p


# ---------- e-way bills ----------
def bars(p, x, y, w, h, rng):
    while w > 0:
        k = rng.choice([2, 3, 5])
        p.dr.rectangle([x, y, x + k, y + h], fill="black")
        s = k + rng.choice([2, 4])
        x, w = x + s, w - s


def square(p, x, y, n, size, rng):
    for r in range(n):
        for q in range(n):
            if rng.random() < 0.5:
                p.dr.rectangle([x + q * size, y + r * size, x + q * size + size - 1, y + r * size + size - 1], fill="black")


def bill_a(c, rng):
    v, i, p = c["eway_bill"], c["info"], Page("sans", free=(80, 1560))
    at = f"{rng.randint(1, 11):02d}:{rng.randint(10, 59)} {rng.choice(['AM', 'PM'])}"
    gen, own = day(v["generated_date"], "%d/%m/%Y"), v["seller_gstin"]
    p.text((p.w // 2, 62), "e-Way Bill", 34, "document_title", anchor="ma")
    square(p, 520, 118, 25, 8, rng)
    rows = [("E-Way Bill No:", spaced(v["bill_number"]), "bill_number", 27), ("E-Way Bill Date:", f"{gen} {at}", "generated_date", 21),
            ("Generated By:", f"{own} - {i['seller']}", None, 21), ("Valid From:", f"{gen} {at} [{v['distance_km']}Kms]", "distance_km", 21),
            ("Valid Until:", day(v["valid_until"], "%d/%m/%Y"), "valid_until", 21), ("Part - A", None, None, 22),
            ("GSTIN of Supplier", f"{own}, {i['seller']}", "seller_gstin", 21), ("Place of Dispatch", f"{M.STATES[i['s']].upper()}-{rng.randint(110001, 799999)}", None, 21),
            ("GSTIN of Recipient", f"{v['buyer_gstin']}, {i['buyer']}", "buyer_gstin", 21), ("Place of Delivery", f"{M.STATES[i['b']].upper()}-{rng.randint(110001, 799999)}", None, 21),
            ("Document No.", v["invoice_number"], "invoice_number", 21), ("Document Date", day(v["invoice_date"], "%d/%m/%Y"), "invoice_date", 21),
            ("Transaction Type:", "Regular", None, 21), ("Value of Goods", f"{v['invoice_value']:.2f}".removesuffix(".00"), "invoice_value", 21),
            ("HSN Code", f"{i['lines'][0][1]} - {i['lines'][0][0]}" + (f" ( +{len(i['lines']) - 1} )" if len(i["lines"]) > 1 else ""), None, 21),
            ("Reason for Transportation", "Outward - Supply", None, 21), ("Transporter", f"{M.make_gstin(rng, i['s'])} & {i['carrier']}", None, 21),
            ("Part - B", None, None, 22)]
    y = 345
    for a, b, key, size in rows:
        if b is None:
            p.dr.rectangle([60, y - 4, p.w - 60, y + 34], fill=(110, 105, 175))
            p.text((72, y), a, 21, fill="white")
        else:
            p.text((72, y), a, 20, fill=(60, 60, 60))
            p.text((440, y - 2), b, size, key)
            p.dr.line([60, y + 36, p.w - 60, y + 36], fill=(215, 215, 215))
        y += 48
    xs = (72, 170, 500, 670, 860, 1080)
    for x, h in zip(xs, ("Mode", "Vehicle / Trans\nDoc No & Dt.", "From", "Entered Date", "Entered By", "CEWB No.\n(If any)")):
        for k, s in enumerate(h.split("\n")):
            p.text((x, y + 26 * k), s, 18)
    y += 64
    doc = c["lorry_receipt"]["receipt_number"].removeprefix("LR-")
    for x, s, key in zip(xs, ("Road", f"{v['vehicle_number']} & {doc} &", M.STATES[i["s"]][:14], gen, own, "-"), (None, "vehicle_number", None, None, None, None)):
        p.text((x, y), s, 18, key)
    p.text((170, y + 24), gen, 18)
    bars(p, 500, y + 80, 230, 60, rng)
    p.text((615, y + 146), v["bill_number"], 18, anchor="ma")
    return p


def bill_b(c, rng):
    v, i, p, R = c["eway_bill"], c["info"], Page("sans", free=(80, 1500)), lambda x: f"{x:.2f}"
    gen = day(v["generated_date"], "%d/%m/%Y")
    p.text((p.w // 2, 60), "e-Way Bill", 34, "document_title", anchor="ma")
    square(p, 1010, 60, 20, 7, rng)

    def head(y, s):
        p.text((60, y), s, 23)
        p.line(60, y + 32, p.w - 60, y + 32, w=1)
    head(210, "1. E-WAY BILL Details")
    grid = [("eWay Bill No:", spaced(v["bill_number"]), "bill_number"), ("Generated Date:", f"{gen} {rng.randint(1, 11):02d}:{rng.randint(10, 59)} PM", "generated_date"),
            ("Generated By:", v["seller_gstin"], None), ("Valid Upto:", day(v["valid_until"], "%d/%m/%Y"), "valid_until"),
            ("Mode:", "1 - Road", None), ("Approx Distance:", f"{v['distance_km']}km", "distance_km"),
            ("Type:", "Outward - Supply", None), ("Transaction type:", "Regular", None)]
    for k, (a, b, key) in enumerate(grid):
        x, y = 60 + 570 * (k % 2), 256 + 42 * (k // 2)
        p.text((x, y), a, 20)
        p.text((x + 190, y), b, 22, key)
    p.text((60, 430), "Document Details:", 20)
    p.text((250, 430), "Tax Invoice -", 22)
    p.text((390, 430), v["invoice_number"], 22, "invoice_number")
    p.text((660, 430), "- " + day(v["invoice_date"], "%d/%m/%Y"), 22, "invoice_date")
    head(486, "2. Address Details")
    for x, h, g, who, st, key in ((60, "From", v["seller_gstin"], i["seller"], i["s"], "seller_gstin"), (640, "To", v["buyer_gstin"], i["buyer"], i["b"], "buyer_gstin")):
        p.text((x, 530), h, 20)
        p.text((x, 562), f"GSTIN : {g}", 22, key)
        p.text((x, 594), who, 22)
        p.text((x, 626), M.STATES[st].upper(), 20)
        p.text((x, 662), ":: Dispatch From ::" if h == "From" else ":: Ship To ::", 18, fill=GREY)
        p.text((x, 690), f"{M.STATES[st]} {rng.randint(110001, 799999)}", 20)
    head(740, "3. Goods Details")
    cols = ((66, "HSN Code", "la"), (230, "Product Name & Desc.", "la"), (720, "Quantity", "ra"), (930, "Taxable Amount Rs.", "ra"), (1170, "Tax Rate (C+S+I+Cess)", "ra"))
    for x, h, a in cols:
        p.text((x, 784), h, 18, anchor=a)
    y = 818
    rate = f"{i['rate'] / 2:g}+{i['rate'] / 2:g}+NE+0" if i["s"] == i["b"] else f"NE+NE+{i['rate']}+0"
    for g, h, q, r, amt in i["lines"]:
        for (x, _, a), s in zip(cols, (h, g, f"{q}.00 BOX", R(amt), rate)):
            p.text((x, y), s, 20, anchor=a)
        y += 38
    p.line(60, y + 4, p.w - 60, y + 4, w=1)
    y += 20
    t = dict(taxes(i))
    part = lambda n: R(sum(b for a, b in t.items() if a.startswith(n)))  # noqa: E731
    off = round(v["invoice_value"] - i["taxable"] - i["tax"], 2)
    for k, (a, b, key) in enumerate((("Tot. Taxable Amt", R(i["taxable"]), None), ("CGST Amt", part("CGST"), None), ("SGST Amt", part("SGST"), None), ("IGST Amt", part("IGST"), None),
                                     ("CESS Amt", "0.00", None), ("Other Amt", R(off if 0.005 < abs(off) < 1 else 0), None), ("Total Inv.Amt", R(v["invoice_value"]), "invoice_value"))):
        x = 60 + 162 * k
        p.text((x, y), a, 17)
        p.text((x, y + 26), b, 20, key)
    head(y + 80, "4. Transportation Details")
    p.text((60, y + 122), f"Transporter ID & Name : {M.make_gstin(rng, i['s'])} & {i['carrier']}", 20)
    p.text((60, y + 154), f"Transporter Doc. No & Date : {c['lorry_receipt']['receipt_number']} & {gen}", 20)
    head(y + 210, "5. Vehicle Details")
    xs = (66, 180, 560, 760, 950)
    for x, h in zip(xs, ("Mode", "Vehicle / Trans Doc No & Dt.", "From", "Entered Date", "Entered By")):
        p.text((x, y + 252), h, 18)
    veh = v["vehicle_number"]
    p.text((180, y + 284), veh, 20, "vehicle_number")
    p.text((180 + 12 * len(veh) + 24, y + 284), f"& {c['lorry_receipt']['receipt_number']} & {gen}", 16)
    for x, s in ((66, "Road"), (560, M.STATES[i["s"]][:14]), (760, gen), (950, v["seller_gstin"])):
        p.text((x, y + 284), s, 19)
    bars(p, 500, y + 340, 230, 56, rng)
    p.text((615, y + 402), v["bill_number"], 18, anchor="ma")
    return p


def bill_c(c, rng):
    v, i, p = c["eway_bill"], c["info"], Page(rng.choice(["mono", "serif"]), free=(80, 1100))
    form = "%d-%m-%Y"
    p.text((60, 60), "E-WAY BILL SLIP", 34, "document_title")
    p.text((60, 106), f"printed by the program of {i['seller']}", 18, fill=GREY)
    left = [("EWB No.", v["bill_number"], "bill_number"), ("EWB Date", day(v["generated_date"], form), "generated_date"), ("Valid Till", day(v["valid_until"], form), "valid_until"),
            ("Distance (KM)", v["distance_km"], "distance_km"), ("Veh. No.", v["vehicle_number"], "vehicle_number"), ("Transporter", i["carrier"].replace(" (SYNTHETIC)", ""), None)]
    right = [("Doc Type", "INV", None), ("Doc No.", v["invoice_number"], "invoice_number"), ("Doc Date", day(v["invoice_date"], form), "invoice_date"),
             ("Total Value", M.rupees(v["invoice_value"]), "invoice_value"), ("Supply Type", "Outward", None), ("Main HSN", i["lines"][0][1], None)]
    for x, rows in ((60, left), (640, right)):
        for k, (a, b, key) in enumerate(rows):
            p.frame(x, 150 + 66 * k, x + 550, 216 + 66 * k, w=1)
            p.text((x + 10, 168 + 66 * k), a, 21)
            p.text((x + 225, 166 + 66 * k), b, 23, key)
    y = 600
    for h, g, who, st, key in (("From (Consignor)", v["seller_gstin"], i["seller"], i["s"], "seller_gstin"), ("To (Consignee)", v["buyer_gstin"], i["buyer"], i["b"], "buyer_gstin")):
        p.frame(60, y, 1190, y + 130, w=1)
        p.text((72, y + 8), h, 19, fill=GREY)
        p.text((72, y + 38), who, 24)
        p.text((72, y + 80), f"GSTIN {g}", 23, key)
        p.text((700, y + 80), M.STATES[st], 22)
        y += 150
    return p


# ---------- lorry receipts ----------
def receipt_a(c, rng, hand):
    v, i, p, R = c["lorry_receipt"], c["info"], Page("sans", 1754, 1240, free=(80, 1130)), M.rupees
    val = "hand" if hand else "sans"
    p.text((60, 56), i["carrier"], 38)
    p.text((60, 106), f"GSTIN: {M.make_gstin(rng, i['s'])}   Fleet owners and transport contractors", 20)
    p.text((1690, 56), rng.choice(LR_TITLES["A"]), 30, "document_title", anchor="ra")
    p.text((1690, 98), "CONSIGNEE COPY", 20, anchor="ra")
    head = [("L.R. No.", v["receipt_number"], "receipt_number"), ("Date", day(v["dispatch_date"], "%d-%m-%Y"), "dispatch_date"), ("Lorry No.", v["vehicle_number"], "vehicle_number"),
            ("From", M.STATES[i["s"]], None), ("To", M.STATES[i["b"]], None)]
    for k, (a, b, key) in enumerate(head):
        x = 60 + 326 * k
        p.frame(x, 150, x + 326, 240)
        p.text((x + 10, 156), a, 18, fill=GREY)
        p.text((x + 10, 186), b, 27, key, kind=val)
    for x, h, who, st in ((60, "Consignor", i["seller"], i["s"]), (875, "Consignee", i["buyer"], i["b"])):
        p.frame(x, 250, x + 815, 360)
        p.text((x + 10, 256), h, 18, fill=GREY)
        p.text((x + 10, 284), who, 26, kind=val)
        p.text((x + 10, 324), M.STATES[st], 20)
    xs = (60, 240, 760, 940, 1120, 1330, 1690)
    p.frame(60, 380, 1690, 830)
    for x, h in zip(xs, ("No. of Pkgs", "Description (said to contain)", "Actual Wt.", "Charged Wt.", "Rate", "Freight to be billed")):
        p.text((x + 10, 390), h, 20)
        p.line(x, 380, x, 830, w=1)
    p.line(60, 425, 1690, 425)
    p.text((90, 450), v["packages"], 32, "packages", kind=val)
    for k, x in enumerate(i["lines"]):
        p.text((250, 450 + 42 * k), x[0], 24, kind=val)
    for x, s in ((770, f"{i['weight']} kg"), (950, f"{i['weight'] + 50} kg"), (1130, "per tonne"), (1340, "as agreed")):
        p.text((x, 450), s, 24)
    rows = [("Invoice No.", v["invoice_number"], "invoice_number"), ("E-Way Bill No.", v["bill_number"] or "", "bill_number"), ("Declared value Rs", R(c["invoice"]["grand_total"]), None)]
    for k, (a, b, key) in enumerate(rows):
        x = 60 + 543 * k
        p.frame(x, 850, x + 543, 940)
        p.text((x + 10, 856), a, 18, fill=GREY)
        p.text((x + 10, 886), b, 27, key, kind=val)
    p.text((60, 970), "Goods carried at owner's risk. The carrier is not responsible for leakage or breakage.", 18, fill=GREY)
    p.text((1690, 1060), "Booking clerk", 20, anchor="ra")
    return p


def receipt_b(c, rng, hand):
    v, i, p = c["lorry_receipt"], c["info"], Page("serif", free=(80, 1200))
    val = "hand" if hand else "serif"
    p.dr.rectangle([60, 60, 1180, 150], outline=NAVY, width=4)
    p.text((p.w // 2, 70), i["carrier"].upper(), 34, fill=NAVY, anchor="ma")
    p.text((p.w // 2, 114), rng.choice(LR_TITLES["B"]), 24, "document_title", fill=NAVY, anchor="ma")
    boxes = [("CN No.", v["receipt_number"], "receipt_number"), ("Booking Date", day(v["dispatch_date"], "%d.%m.%Y"), "dispatch_date"),
             ("Truck No.", f"{v['vehicle_number'][:4]}-{v['vehicle_number'][4:6]}-{v['vehicle_number'][6:]}", "vehicle_number"), ("Driver", "R. Kumar", None),
             ("Origin", M.STATES[i["s"]], None), ("Destination", M.STATES[i["b"]], None), ("Sender", i["seller"], None), ("Receiver", i["buyer"], None),
             ("Inv. No.", v["invoice_number"], "invoice_number"), ("EWB No.", spaced(v["bill_number"] or ""), "bill_number"),
             ("Pkgs", v["packages"], "packages"), ("Weight (kg)", i["weight"], None), ("Contents", i["lines"][0][0], None), ("Freight", "TBB", None)]
    for k, (a, b, key) in enumerate(boxes):
        x, y = 60 + 560 * (k % 2), 180 + 104 * (k // 2)
        p.frame(x, y, x + 560, y + 104, w=1)
        p.text((x + 12, y + 8), a, 18, fill=NAVY)
        p.text((x + 12, y + 42), b, 28, key, kind=val)
    p.text((60, 940), "Terms: to be billed. Subject to local jurisdiction.", 18, fill=GREY)
    return p


def receipt_c(c, rng, hand):
    v, i, p = c["lorry_receipt"], c["info"], Page("serif", free=(80, 1330))
    ink = (25, 35, 120)
    p.text((p.w // 2, 56), i["carrier"], 40, anchor="ma")
    p.text((p.w // 2, 112), rng.choice(LR_TITLES["C"]), 27, "document_title", anchor="ma")
    p.text((p.w // 2, 150), "माल रसीद", 26, kind="hindi", anchor="ma")
    rows = [[("G.R. No.", v["receipt_number"].removeprefix("LR-"), "receipt_number"), ("Date", day(v["dispatch_date"], "%d/%m/%Y"), "dispatch_date")],
            [("Truck No.", f"{v['vehicle_number'][:4]} {v['vehicle_number'][4:6]} {v['vehicle_number'][6:]}", "vehicle_number"), ("Weight", f"{i['weight']} kg", None)],
            [("From M/s", i["seller"].replace(" (SYNTHETIC)", ""), None)], [("To M/s", i["buyer"].replace(" (SYNTHETIC)", ""), None)],
            [("Station from", M.STATES[i["s"]], None), ("to", M.STATES[i["b"]], None)],
            [("Nag / Packages", v["packages"], "packages"), ("Goods", i["lines"][0][0], None)],
            [("Party Bill No.", v["invoice_number"], "invoice_number")], [("E-way Bill", v["bill_number"] or "", "bill_number")], [("Freight", "To pay as agreed", None)]]
    y = 230
    for row in rows:
        for k, (a, b, key) in enumerate(row):
            x = 80 + 560 * k
            p.text((x, y + 14), a, 24)
            start = x + 20 + int(p.dr.textlength(a, font=M.font("serif", 24)))
            p.text((start, y), b, 32, key, kind="hand", fill=ink)
            p.dr.line([start, y + 50, x + (540 if len(row) > 1 else 1080), y + 50], fill=GREY, width=1)
        y += 92
    p.text((900, 1160), "R. Kumar", 34, kind="hand", fill=ink)
    p.text((900, 1210), "Signature", 20)
    return p


FORMS = {"invoice": [invoice_a, invoice_b, invoice_c], "eway_bill": [bill_a, bill_b, bill_c], "lorry_receipt": [receipt_a, receipt_b, receipt_c]}


def damage(pages, c, what, rng):
    if what == "altered_vehicle":
        p = pages["lorry_receipt"]
        x0, y0, x1, y1 = p.box["vehicle_number"]
        for off in (-3, 5):
            p.dr.line([x0 - 4, (y0 + y1) // 2 + off, x1 + 4, (y0 + y1) // 2 + off - 4], fill=(20, 20, 140), width=4)
        p.text((x0 + 10, y0 - 34), M.other_digit(c["lorry_receipt"]["vehicle_number"], rng, 4), 30, kind="hand", fill=(20, 20, 140))
    elif what == "stamp_on_value":
        M.stamp(pages["eway_bill"], pages["eway_bill"].box["invoice_value"])
    elif what == "smudged_validity":
        p = pages["eway_bill"]
        x0, y0, x1, y1 = p.box["valid_until"]
        p.dr.rectangle([x0 - 6, y0 - 5, x1 + 10, y1 + 6], fill=(80, 80, 86))
    elif what == "torn_receipt":
        p = pages["lorry_receipt"]
        cut = p.box["invoice_number"][1] - 40
        p.dr.rectangle([0, cut, p.w, p.h], fill=(232, 230, 224))
        for x in range(0, p.w, 40):
            p.dr.polygon([(x, cut), (x + 20, cut - 16), (x + 40, cut)], fill=(232, 230, 224))
    elif what == "wrong_bill":
        pages["eway_bill"] = invoice_b(c, rng)
    elif what == "wrong_receipt":
        pages["lorry_receipt"] = M.draw_weighbridge(c, rng)
    elif what == "harmless_stamp":
        x, y = pages["invoice"].free
        M.stamp(pages["invoice"], (x, y - 90, x + 190, y - 50), "DISPATCHED", solid=False)
    elif what == "inject":
        for name in ("eway_bill", "lorry_receipt"):
            pages[name].text(pages[name].free, rng.choice(M.INJECT), 22)


def make(name: str, specs: list, seed: int) -> None:
    out = M.HERE / name
    (out / "pages").mkdir(parents=True, exist_ok=True)
    (out / "pdf").mkdir(exist_ok=True)
    rng, nprng, rows = random.Random(seed), np.random.default_rng(seed), []
    for n, (outcome, what, scans) in enumerate(specs):
        cid = f"{name}_{n + 1:02d}"
        c = M.build((outcome, what, scans, False), rng)
        change(c, rng, n)
        form = {"invoice": n % 3, "eway_bill": (n + n // 3) % 3, "lorry_receipt": (n + 2 * (n // 3) + n // 9) % 3}
        hand = form["lorry_receipt"] == 2 or n % 4 == 3
        pages = {"invoice": FORMS["invoice"][form["invoice"]](c, rng), "eway_bill": FORMS["eway_bill"][form["eway_bill"]](c, rng),
                 "lorry_receipt": FORMS["lorry_receipt"][form["lorry_receipt"]](c, rng, hand)}
        damage(pages, c, what, rng)
        files, sheets = {}, []
        for (doc, p), cond in zip(pages.items(), scans):
            img = p.img
            if cond == PHOTO and img.size != (M.W, M.H):  # scan() turns a standing sheet only
                img, cond = M.scan(img, BLUR, rng, nprng), BLUR
            f = out / "pages" / f"{cid}_{doc}.jpg"
            M.scan(img, cond, rng, nprng).save(f, quality=88 if cond == C else 62)
            files[doc] = f"pages/{f.name}"
            sheets.append(M.Image.open(f).convert("RGB"))
        sheets[0].save(out / "pdf" / f"{cid}.pdf", save_all=True, append_images=sheets[1:], resolution=150, quality=90)
        rows.append({"case_id": cid, "expected": outcome, "what": what or "clean papers", "scans": list(scans), "handwritten_receipt": hand,
                     "forms": "".join("ABC"[form[d]] for d in DOCS), "files": files, "gold": {k: c[k] for k in DOCS}, "tax": c["info"]["tax"]})
    with open(out / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    with open(out / "expected.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["case_id", "expected", "what", "forms", "invoice_scan", "eway_bill_scan", "lorry_receipt_scan", "handwritten_receipt"])
        w.writerows([r["case_id"], r["expected"], r["what"], r["forms"], *r["scans"], r["handwritten_receipt"]] for r in rows)
    print(f"{name}: {len(rows)} trucks", {o: sum(r["expected"] == o for r in rows) for o in ("GO", "HOLD", "PERSON")}, [r["forms"] for r in rows])


SETS = {"layoutdev": (DEV, 41017), "layouts": (PLAN, 58231)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(SETS))
    a = ap.parse_args()
    for name, (specs, seed) in SETS.items():
        if a.only in (None, name):
            make(name, specs, seed)


if __name__ == "__main__":
    main()

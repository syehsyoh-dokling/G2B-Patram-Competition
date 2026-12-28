"""Generate 50 synthetic GST invoice simulations: page images, gold fields, decisions and impact.

Every document is fake: party names say SYNTHETIC, every PAN inside a GSTIN starts with ZZZ,
and each page carries a "SYNTHETIC SAMPLE" banner. No real records.

The 50 cases are planned in SPECS so that every variation appears at least once:
  outcomes     APPROVE, FLAG (each rule R1-R10 alone, plus combinations), REVIEW
  tax          same state (CGST+SGST) and different state (IGST); every GST 2.0 slab
               (0, 0.25, 3, 5, 18, 40%) and the old 12% and 28% slabs (must be flagged)
  invoices     1 to 6 lines, B2B and B2C (no buyer GSTIN), round-off up, down and zero,
               small and large amounts, dates near the GST start and near the check date
  documents    tax invoice, proforma invoice, delivery challan
  page quality clean, skewed, blurred, noisy or faded scans, smudge, stamp over a field,
               bottom cut off, amount crossed out and rewritten by hand
  people       12 kinds of Indian businesses and offices that approve supplier invoices

After building, every case is run through rules.check_batch and must give exactly the
planned decision and failed rules, so the labels cannot drift from the rules.
Each case also carries an impact record: who is helped and how many rupees are at risk.

Usage: python track1/make_invoices.py --out track1/cases --seed 11
Writes: cases/pages/inv_XXX.png, cases/cases.jsonl (gold + impact), cases/cases.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules  # noqa: E402

CHECK_DATE = date(2026, 12, 18)  # hackathon start; fixed so the gold labels never change
STATES = {"27": "Maharashtra", "29": "Karnataka", "07": "Delhi", "33": "Tamil Nadu", "09": "Uttar Pradesh",
          "24": "Gujarat", "19": "West Bengal", "32": "Kerala", "08": "Rajasthan", "36": "Telangana"}

# Who receives and approves the invoice. Items are illustrative; the rules do not check HSN-to-rate mapping.
PERSONAS = {
    "kirana": dict(who="Owner of a kirana (neighbourhood grocery) store", city="Pune", state="27",
                   supplier="FMCG distributor",
                   items={5: [("Packaged tea 1 kg", "0902", 420.0), ("Edible oil 15 L tin", "1512", 2150.0)],
                          18: [("Bathing soap, case of 48", "3401", 1180.0), ("Biscuits, carton", "1905", 960.0)]}),
    "msme": dict(who="Accounts clerk at a small auto-parts maker (MSME)", city="Chennai", state="33",
                 supplier="Steel service centre",
                 items={18: [("CR steel sheet 1.2 mm, per sheet", "7209", 2850.0), ("Ball bearing 6205", "8482", 165.0),
                             ("Cutting oil 20 L", "2710", 3400.0)]}),
    "contractor": dict(who="Site office of a civil contractor", city="Bengaluru", state="29",
                       supplier="Building material dealer",
                       items={18: [("Cement bag 50 kg", "2523", 345.0), ("TMT bar 12 mm, per tonne", "7214", 58500.0),
                                   ("Binding wire 25 kg", "7217", 1950.0)],
                              5: [("Crushed aggregate 20 mm, per tonne", "2517", 1150.0)]}),
    "hospital": dict(who="Purchase officer at a private hospital", city="Lucknow", state="09",
                     supplier="Medical consumables wholesaler",
                     items={5: [("Nitrile gloves, box of 100", "4015", 390.0), ("Cotton gauze roll", "3005", 210.0)],
                            18: [("Hospital bed linen set", "6302", 780.0), ("Digital thermometer", "9025", 260.0)]}),
    "school": dict(who="Administrator of a private school", city="Jaipur", state="08",
                   supplier="Furniture and stationery supplier",
                   items={5: [("Exercise notebooks, bundle of 50", "4820", 1350.0)],
                          18: [("Student desk, two-seater", "9403", 4200.0), ("Classroom projector", "8528", 31500.0)]}),
    "ca_firm": dict(who="Articled assistant at a CA firm keeping books for many clients", city="Ahmedabad", state="24",
                    supplier="Office supplies vendor",
                    items={18: [("Printer toner cartridge", "8443", 1890.0), ("A4 paper, box of 5 reams", "4802", 1350.0),
                                ("Office chair", "9401", 3200.0)]}),
    "jeweller": dict(who="Owner of a jewellery shop", city="Thrissur", state="32",
                     supplier="Bullion and gem dealer",
                     items={3: [("Gold bar 24K, per 10 g", "7108", 72500.0)],
                            0.25: [("Rough diamonds, per carat", "7102", 41000.0)]}),
    "restaurant": dict(who="Owner of a family restaurant", city="Kolkata", state="19",
                       supplier="Food wholesaler",
                       items={0: [("Fresh vegetables, per crate", "0709", 850.0), ("Fresh milk, per 40 L can", "0401", 2100.0)],
                              5: [("Basmati rice 25 kg", "1006", 2350.0)],
                              18: [("Commercial gas stove", "7321", 14500.0)]}),
    "society": dict(who="Treasurer of a housing society", city="Mumbai", state="27",
                    supplier="Facility services company",
                    items={18: [("Security guard services, per month", "9985", 22000.0),
                                ("Lift maintenance, per quarter", "9987", 9500.0)]}),
    "eseller": dict(who="Small online seller on a marketplace", city="Delhi", state="07",
                    supplier="Packaging supplier",
                    items={18: [("Corrugated boxes, bundle of 100", "4819", 1450.0), ("Shipping labels, roll", "4821", 320.0)],
                           5: [("Paper bags, bundle of 500", "4819", 900.0)]}),
    "fpo": dict(who="Farmer producer organisation buying inputs for members", city="Nashik", state="27",
                supplier="Agri-input dealer",
                items={5: [("Bio-fertiliser 25 kg", "3101", 640.0), ("Drip irrigation lateral, 400 m roll", "8424", 2900.0)],
                       18: [("Sprayer pump", "8424", 3600.0)]}),
    "cafe": dict(who="Owner of a cafe", city="Hyderabad", state="36", supplier="Beverage distributor",
                 items={40: [("Aerated soft drink, crate of 24", "2202", 610.0)],
                        18: [("Coffee machine service", "9987", 4500.0)]}),
}
SUPPLIER_NAMES = ["Sahyadri Test Traders", "Kaveri Sample Supplies", "Ganga Demo Works", "Narmada Mock Industries",
                  "Thar Placeholder Pvt Ltd", "Malabar Example Co", "Vindhya Dummy Enterprises", "Konkan Trial Stores",
                  "Deccan Pretend Distributors", "Brahmaputra Fake Agencies"]

# The plan. faults: rule ids to break ("R3" = line error carried into the total; "R3+R4" = not carried).
# extra keys: persona, rate, inter, lines, scan, b2c, doc, page (smudge|stamp|cutoff|overwrite), big, dup_of
SPECS = [
    # ---- clean, to be approved (17) ----
    dict(persona="kirana", rate=5, inter=False, lines=2),
    dict(persona="kirana", rate=18, inter=True, lines=1, b2c=True),
    dict(persona="msme", rate=18, inter=False, lines=3),
    dict(persona="msme", rate=18, inter=True, lines=6, big=True),
    dict(persona="contractor", rate=18, inter=False, lines=3, big=True, scan="skew"),
    dict(persona="contractor", rate=5, inter=True, lines=1),
    dict(persona="hospital", rate=5, inter=False, lines=2, scan="noise"),
    dict(persona="school", rate=18, inter=True, lines=2, scan="blur"),
    dict(persona="ca_firm", rate=18, inter=False, lines=4, scan="faded"),
    dict(persona="jeweller", rate=3, inter=False, lines=1, big=True),
    dict(persona="jeweller", rate=0.25, inter=True, lines=1, big=True),
    dict(persona="restaurant", rate=0, inter=False, lines=2),
    dict(persona="society", rate=18, inter=False, lines=2, round_zero=True),
    dict(persona="eseller", rate=5, inter=True, lines=1, b2c=True),
    dict(persona="fpo", rate=5, inter=False, lines=2),
    dict(persona="cafe", rate=40, inter=True, lines=1),
    dict(persona="cafe", rate=40, inter=False, lines=1, scan="skew"),
    # ---- one broken rule each (21) ----
    dict(faults=["R1"], persona="msme"),
    dict(faults=["R1"], persona="eseller", scan="noise"),
    dict(faults=["R2"], persona="school"),
    dict(faults=["R2"], persona="fpo"),
    dict(faults=["R3"], persona="contractor", lines=3),
    dict(faults=["R3"], persona="hospital", lines=4, scan="skew"),
    dict(faults=["R4"], persona="kirana", lines=2),
    dict(faults=["R4"], persona="ca_firm", lines=3, scan="blur"),
    dict(faults=["R5_cgst_on_inter"], persona="restaurant", rate=5),
    dict(faults=["R5_igst_on_intra"], persona="society", rate=18),
    dict(faults=["R6"], persona="msme", rate=18),
    dict(faults=["R6"], persona="cafe", rate=40, scan="faded"),
    dict(faults=["R7_12"], persona="contractor"),
    dict(faults=["R7_28"], persona="cafe"),
    dict(faults=["R8_total"], persona="hospital"),
    dict(faults=["R8_roundoff"], persona="school"),
    dict(faults=["R8_total"], persona="jeweller", rate=3, big=True, scan="noise"),
    dict(faults=["R9_future"], persona="eseller"),
    dict(faults=["R9_pre_gst"], persona="kirana"),
    dict(faults=["R10"], dup_of=0),   # same invoice as case 1, sent again
    dict(faults=["R10"], dup_of=9, scan="skew"),  # same gold invoice as case 10, scanned again
    # ---- several broken rules (4) ----
    dict(faults=["R3", "R4"], persona="contractor", lines=2),
    dict(faults=["R5_cgst_on_inter", "R6"], persona="msme", rate=18),
    dict(faults=["R1", "R8_total"], persona="society", rate=18),
    dict(faults=["R6", "R8_tax_only"], persona="fpo", rate=5),
    # ---- a person must look (8) ----
    dict(page="smudge", persona="kirana"),
    dict(page="smudge", persona="restaurant", rate=5),
    dict(page="stamp", persona="hospital"),
    dict(page="cutoff", persona="ca_firm", lines=5),
    dict(page="overwrite", persona="contractor", rate=18),
    dict(page="missing_gstin", persona="eseller"),
    dict(doc="PROFORMA INVOICE", persona="school", rate=18),
    dict(doc="DELIVERY CHALLAN", persona="msme", rate=18),
]


def make_gstin(rng: random.Random, state: str) -> str:
    pan = "ZZZ" + rng.choice("PCF") + rng.choice("ABCDEFGHJKLMNPRSTUVWXY") + f"{rng.randint(0, 9999):04d}" \
          + rng.choice("ABCDEFGHJKLMNPRSTUVWXY")
    first14 = state + pan + str(rng.randint(1, 9)) + "Z"
    return first14 + rules.gstin_check_char(first14)


def bad_check_digit(g: str, rng: random.Random) -> str:
    return g[:14] + rules._B36[(rules._B36.index(g[14]) + rng.randint(1, 35)) % 36]


def r2(x: float) -> float:
    return round(x + 1e-9, 2)


def expected(spec: dict) -> tuple[str, list[str]]:
    if spec.get("page") or spec.get("doc"):
        return "REVIEW", []
    ids = []
    for f in spec.get("faults", []):
        rid = {"R1": "R1_SUPPLIER_GSTIN", "R2": "R2_BUYER_GSTIN", "R3": "R3_LINE_MATH", "R4": "R4_TAXABLE_SUM",
               "R6": "R6_TAX_AMOUNT", "R10": "R10_DUPLICATE"}.get(f)
        if rid is None:
            rid = {"R5": "R5_TAX_TYPE", "R7": "R7_RATE_ALLOWED", "R8": "R8_GRAND_TOTAL", "R9": "R9_DATE"}[f[:2]]
        ids.append(rid)
    return ("FLAG", sorted(ids)) if ids else ("APPROVE", [])


def build(spec: dict, rng: random.Random) -> dict:
    faults = set(spec.get("faults", []))
    p = PERSONAS[spec["persona"]]
    b_state = p["state"]
    inter = spec.get("inter", rng.random() < 0.45)
    if "R5_cgst_on_inter" in faults:
        inter = True
    if "R5_igst_on_intra" in faults:
        inter = False
    s_state = rng.choice([k for k in STATES if k != b_state]) if inter else b_state
    rate = spec.get("rate") or rng.choice(sorted(p["items"]))
    print_rate = 12.0 if "R7_12" in faults else 28.0 if "R7_28" in faults else float(rate)
    catalog = p["items"].get(rate) or p["items"][sorted(p["items"])[-1]]
    n = min(spec.get("lines", rng.randint(1, 3)), 6)
    picks = [catalog[k % len(catalog)] for k in range(n)]
    lines = []
    for desc, hsn, base in picks:
        if spec.get("big"):
            qty = float(rng.choice([20, 25, 40, 50, 60, 100])) if base < 20000 else float(rng.choice([4, 5, 6, 8, 10]))
        else:
            qty = float(rng.choice([1, 2, 3, 4, 5, 6, 8, 10, 12]))
        price = r2(base * rng.uniform(0.9, 1.15))
        lines.append({"description": desc + " (synthetic)", "hsn": hsn, "quantity": qty, "rate": price,
                      "amount": r2(qty * price)})
    true_amounts = [li["amount"] for li in lines]
    if "R3" in faults:
        k = rng.randrange(len(lines))
        lines[k]["amount"] = r2(lines[k]["amount"] + rng.choice([-1, 1]) * rng.choice([90.0, 450.0, 1000.0]))
    taxable = r2(sum(true_amounts) if "R4" in faults and "R3" in faults else sum(li["amount"] for li in lines))
    if "R4" in faults and "R3" not in faults:
        taxable = r2(taxable + rng.choice([-1, 1]) * rng.choice([100.0, 900.0, 1000.0]))
    true_tax = r2(taxable * print_rate / 100)
    tax = true_tax
    if "R6" in faults:
        tax = r2(tax * rng.choice([0.5, 1.5, 2.0])) if tax > 0 else 500.0
    if (inter and "R5_cgst_on_inter" not in faults) or "R5_igst_on_intra" in faults:
        cgst = sgst = 0.0
        igst = tax
    else:
        cgst = r2(tax / 2)
        sgst = r2(tax - cgst)
        igst = 0.0
    base_for_total = taxable + (true_tax if "R8_tax_only" in faults else cgst + sgst + igst)
    if spec.get("round_zero"):
        # nudge the first line so the total lands on a whole rupee
        pass
    grand = float(round(base_for_total))
    round_off = r2(grand - base_for_total)
    if "R8_roundoff" in faults:
        round_off = r2(round_off + rng.choice([-1, 1]) * rng.choice([3.0, 5.0, 9.0]))
        grand = r2(taxable + cgst + sgst + igst + round_off)
    if "R8_total" in faults:
        grand = grand + rng.choice([-1, 1]) * rng.choice([100.0, 1000.0, 10.0])
    if "R9_future" in faults:
        d = CHECK_DATE + timedelta(days=rng.randint(10, 40))
    elif "R9_pre_gst" in faults:
        d = date(2017, 6, rng.randint(5, 28))
    else:
        d = CHECK_DATE - timedelta(days=rng.randint(3, 300))
    sup = rng.choice(SUPPLIER_NAMES)
    fy = d.year if d.month >= 4 else d.year - 1
    supplier_gstin = make_gstin(rng, s_state)
    buyer_gstin = None if spec.get("b2c") else make_gstin(rng, b_state)
    if "R1" in faults:
        supplier_gstin = bad_check_digit(supplier_gstin, rng)
    if "R2" in faults:
        buyer_gstin = bad_check_digit(buyer_gstin, rng)
    fields = {
        "document_title": spec.get("doc", "TAX INVOICE"),
        "invoice_number": f"SYN/{fy % 100:02d}-{(fy + 1) % 100:02d}/{rng.randint(100, 999)}",
        "invoice_date": d.isoformat(),
        "supplier_name": f"{sup} ({p['supplier']}) (SYNTHETIC)",
        "supplier_gstin": supplier_gstin,
        "buyer_name": f"{p['who']}, {p['city']} (SYNTHETIC)",
        "buyer_gstin": buyer_gstin,
        "place_of_supply_state_code": b_state,
        "line_items": lines,
        "gst_rate_percent": print_rate,
        "taxable_value": taxable, "cgst": cgst, "sgst": sgst, "igst": igst,
        "round_off": round_off, "grand_total": grand,
        "unreadable_fields": [], "confident": True,
    }
    printed = json.loads(json.dumps(fields))
    gold = json.loads(json.dumps(fields))
    page = spec.get("page")
    if page in ("smudge", "overwrite"):
        gold["grand_total"] = None
        gold["unreadable_fields"] = ["grand_total"]
    if page == "stamp":
        gold["supplier_gstin"] = None
        gold["unreadable_fields"] = ["supplier_gstin"]
    if page == "cutoff":
        for k in ("taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total"):
            gold[k] = None
        gold["unreadable_fields"] = ["taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total"]
    if page == "missing_gstin":
        printed["supplier_gstin"] = None
        gold["supplier_gstin"] = None
    correct = {"taxable": r2(sum(true_amounts)), "tax": r2(sum(true_amounts) * rate / 100)}
    correct["total"] = float(round(correct["taxable"] + correct["tax"]))
    return {"printed": printed, "gold": gold, "inter": inter, "correct": correct, "rate": rate}


def impact(spec: dict, case: dict, decision: str, failed: list[str]) -> dict:
    """Who is helped, and rupees at risk if the invoice were paid without the check. Plain arithmetic, no estimates."""
    p = PERSONAS[spec["persona"]]
    pr = case["printed"]
    total = pr["grand_total"] or 0.0
    tax = (pr["cgst"] or 0) + (pr["sgst"] or 0) + (pr["igst"] or 0)
    over = r2(total - case["correct"]["total"])
    risks = []
    if "R10_DUPLICATE" in failed:
        risks.append(("duplicate payment", total))
    if {"R3_LINE_MATH", "R4_TAXABLE_SUM", "R8_GRAND_TOTAL"} & set(failed) and abs(over) >= 1:
        risks.append(("overpayment" if over > 0 else "underbilling, likely dispute with supplier", abs(over)))
    if "R3_LINE_MATH" in failed:
        line_gap = r2(abs(sum(li["amount"] for li in pr["line_items"]) - case["correct"]["taxable"]))
        risks.append(("a line amount does not match quantity x rate; the supplier must reissue", line_gap))
    if {"R1_SUPPLIER_GSTIN", "R2_BUYER_GSTIN", "R9_DATE"} & set(failed):
        risks.append(("input tax credit can be blocked (invalid GSTIN or date)", tax))
    if "R5_TAX_TYPE" in failed:
        risks.append(("tax paid under the wrong head; credit blocked until the supplier corrects it", tax))
    if "R6_TAX_AMOUNT" in failed:
        risks.append(("wrong tax amount", abs(r2(tax - r2(pr["taxable_value"] * pr["gst_rate_percent"] / 100)))))
    if "R7_RATE_ALLOWED" in failed:
        risks.append(("tax charged at a slab not in force", abs(r2(tax - case["correct"]["tax"]))))
    if decision == "REVIEW":
        title = pr["document_title"]
        if title != "TAX INVOICE":
            risks.append((f"{title.lower()} is not a tax invoice; paying it as one gives no input tax credit", tax))
    at_risk = r2(max((a for _, a in risks), default=0.0))
    if decision == "APPROVE":
        helped = f"{p['who']}: no manual check needed; the {p['supplier'].lower()} is paid sooner"
    elif decision == "FLAG":
        helped = f"{p['who']}: the error is caught before payment, with the rule that failed"
    else:
        helped = f"{p['who']}: the payment waits for a person instead of a guess"
    return {"persona": spec["persona"], "approver": p["who"], "city": p["city"], "supplier_type": p["supplier"],
            "who_is_helped": helped, "risks": [r for r, _ in risks], "rupees_at_risk": at_risk,
            "rupees_held_for_review": r2(total) if decision == "REVIEW" else 0.0, "invoice_total": r2(total)}


def money(x: float) -> str:
    return f"{x:,.2f}"


def draw_page(case: dict, spec: dict, path: Path, rng: random.Random) -> None:
    p = case["printed"]
    W, H = 1240, 1754
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    f = ImageFont.load_default(size=24)
    fb = ImageFont.load_default(size=34)
    fs = ImageFont.load_default(size=20)
    try:
        fh = ImageFont.truetype("FreeSerifItalic.ttf", 36)
    except OSError:
        fh = ImageFont.load_default(size=36)
    dr.rectangle([0, 0, W, 50], fill=(255, 235, 200))
    dr.text((W // 2, 25), "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT - FOR TESTING ONLY", font=fs, fill=(150, 60, 0), anchor="mm")
    dr.text((W // 2, 100), p["document_title"], font=fb, fill="black", anchor="mm")
    y = 150
    dr.text((60, y), p["supplier_name"], font=f, fill="black")
    y += 44
    sg = p["supplier_gstin"] or ""
    dr.text((60, y), f"GSTIN: {sg}" if sg else "GSTIN:", font=f, fill="black")
    gstin_box = (150, y - 6, 480, y + 30)
    st = sg[:2] if sg else ""
    dr.text((60, y + 34), f"State: {STATES.get(st, '')}  ({st})" if st else "State:", font=f, fill="black")
    dr.text((760, y), f"No: {p['invoice_number']}", font=f, fill="black")
    dr.text((760, y + 34), f"Date: {date.fromisoformat(p['invoice_date']).strftime('%d-%m-%Y')}", font=f, fill="black")
    y += 100
    dr.line([60, y, W - 60, y], fill="black", width=2)
    y += 20
    dr.text((60, y), "Bill to:", font=f, fill=(80, 80, 80))
    dr.text((60, y + 34), p["buyer_name"], font=fs, fill="black")
    dr.text((60, y + 68), f"GSTIN: {p['buyer_gstin']}" if p["buyer_gstin"] else "GSTIN: Unregistered (consumer)",
            font=f, fill="black")
    pos = p["place_of_supply_state_code"]
    dr.text((760, y + 102), f"Place of supply: {STATES[pos]} ({pos})", font=f, fill="black")
    y += 150
    cols = [60, 110, 620, 730, 830, 1000]
    dr.rectangle([60, y, W - 60, y + 44], fill=(235, 235, 235))
    for x, h in zip(cols, ["#", "Description", "HSN", "Qty", "Rate (Rs.)", "Amount (Rs.)"]):
        dr.text((x + 8, y + 10), h, font=fs, fill="black")
    y += 44
    for k, li in enumerate(p["line_items"], 1):
        for x, v in zip(cols, [str(k), li["description"], li["hsn"], f"{li['quantity']:g}", money(li["rate"]),
                               money(li["amount"])]):
            dr.text((x + 8, y + 12), v, font=fs, fill="black")
        y += 46
        dr.line([60, y, W - 60, y], fill=(200, 200, 200), width=1)
    cut_y = y + 10
    y += 30
    rows = [("Taxable value", p["taxable_value"])]
    r = p["gst_rate_percent"]
    if p["igst"]:
        rows.append((f"IGST @ {r:g}%", p["igst"]))
    if p["cgst"] or p["sgst"]:
        rows += [(f"CGST @ {r / 2:g}%", p["cgst"]), (f"SGST @ {r / 2:g}%", p["sgst"])]
    if not (p["igst"] or p["cgst"] or p["sgst"]):
        rows.append((f"GST @ {r:g}%", 0.0))
    rows += [("Round off", p["round_off"]), ("Grand total", p["grand_total"])]
    total_box = None
    for label, v in rows:
        font = fb if label == "Grand total" else f
        dr.text((700, y), label, font=font, fill="black")
        dr.text((W - 70, y), money(v), font=font, fill="black", anchor="ra")
        if label == "Grand total":
            total_box = (900, y - 8, W - 60, y + 46)
        y += 48 if label != "Grand total" else 60
    page = spec.get("page")
    if page == "smudge":
        dr.rectangle(total_box, fill=(70, 70, 75))
        for x0 in range(total_box[0], total_box[2] - 30, 8):
            dr.line([x0, total_box[1], x0 + 30, total_box[3]], fill=(110, 110, 115), width=3)
    if page == "overwrite":
        mid = (total_box[1] + total_box[3]) // 2
        dr.line([total_box[0] + 20, mid, total_box[2] - 5, mid - 4], fill=(20, 20, 140), width=4)
        dr.line([total_box[0] + 20, mid + 8, total_box[2] - 5, mid + 2], fill=(20, 20, 140), width=4)
        new = money(p["grand_total"] - rng.choice([500, 1200, 2000]))
        dr.text((total_box[0] + 20, total_box[3] + 2), new, font=fh, fill=(20, 20, 140))
    if page == "stamp":
        cx, cy = (gstin_box[0] + gstin_box[2]) // 2, (gstin_box[1] + gstin_box[3]) // 2
        dr.ellipse([cx - 175, cy - 24, cx + 175, cy + 24], fill=(185, 40, 40))
        dr.text((cx, cy), "RECEIVED", font=f, fill=(240, 200, 200), anchor="mm")
    y += 50
    dr.text((60, y), "Declaration: this is a synthetic document made for software testing.", font=fs, fill=(90, 90, 90))
    dr.text((W - 70, H - 120), "Authorised signatory (synthetic)", font=fs, fill="black", anchor="ra")
    if page == "cutoff":
        img = img.crop((0, 0, W, cut_y))
        canvas = Image.new("RGB", (W, H), (250, 250, 248))
        canvas.paste(img, (0, 0))
        ImageDraw.Draw(canvas).text((W // 2, cut_y + 60), "[page torn here]", font=fs, fill=(160, 160, 160), anchor="mm")
        img = canvas
    scan = spec.get("scan")
    if scan == "skew":
        img = img.rotate(rng.choice([-2.5, -1.5, 1.5, 2.5]), resample=Image.BICUBIC, fillcolor=(245, 245, 240))
    elif scan == "blur":
        img = img.filter(ImageFilter.GaussianBlur(1.1))
    elif scan == "faded":
        img = ImageEnhance.Contrast(img).enhance(0.45)
    elif scan == "noise":
        px = img.load()
        for _ in range(60000):
            x, yy = rng.randrange(W), rng.randrange(H)
            v = rng.randint(120, 230)
            px[x, yy] = (v, v, v)
    if scan:
        path = path.with_suffix(".jpg")
        img.convert("L").convert("RGB").save(path, quality=40)
    else:
        img.save(path)
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "cases"))
    ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    out = Path(a.out)
    pages = out / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    for old in pages.glob("inv_*"):
        old.unlink()

    built: list[dict] = []
    for i, spec in enumerate(SPECS):
        if "dup_of" in spec:
            src = built[spec["dup_of"]]
            spec = dict(spec, persona=src["spec"]["persona"])
            case = json.loads(json.dumps(src["case"]))
        else:
            want = expected(spec)
            for _ in range(80):
                case = build(spec, rng)
                res = rules.check(case["gold"], today=CHECK_DATE)
                if want[0] == "FLAG" and "R10" in spec.get("faults", []):
                    break
                if res["decision"] == want[0] and sorted(res["failed_rules"]) == want[1]:
                    if not spec.get("round_zero") or case["printed"]["round_off"] == 0:
                        break
            else:
                raise SystemExit(f"could not build case {i + 1} {spec} that gives {want}")
        built.append({"spec": spec, "case": case})

    batch = rules.check_batch([b["case"]["gold"] for b in built], today=CHECK_DATE)
    rows = []
    for i, (b, res) in enumerate(zip(built, batch), 1):
        want = expected(b["spec"])
        if res["decision"] != want[0] or sorted(res["failed_rules"]) != want[1]:
            raise SystemExit(f"case {i}: rules give {res['decision']} {res['failed_rules']}, planned {want}")
        cid = f"inv_{i:03d}"
        img = draw_page(b["case"], b["spec"], pages / f"{cid}.png", rng)
        spec = b["spec"]
        variation = []
        variation.append("different state (IGST)" if b["case"]["inter"] else "same state (CGST+SGST)")
        variation.append(f"GST {b['case']['printed']['gst_rate_percent']:g}%")
        variation.append(f"{len(b['case']['printed']['line_items'])} line(s)")
        if b["case"]["printed"]["buyer_gstin"] is None:
            variation.append("B2C, no buyer GSTIN")
        for k in ("scan", "page", "doc"):
            if spec.get(k):
                variation.append(f"{k}: {spec[k]}")
        rows.append({"case_id": cid, "image": f"pages/{img.name}", "plan": "+".join(spec.get("faults", [])) or
                     spec.get("page") or spec.get("doc") or "clean",
                     "variation": variation, "needs_batch": "R10_DUPLICATE" in want[1],
                     "expected_decision": want[0], "expected_failed_rules": want[1],
                     "gold_fields": b["case"]["gold"], "impact": impact(spec, b["case"], want[0], want[1])})
    with open(out / "cases.jsonl", "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(out / "cases.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "image", "expected_decision", "expected_failed_rules", "approver", "city",
                    "rupees_at_risk", "variation", "what_is_wrong"])
        for r in rows:
            w.writerow([r["case_id"], r["image"], r["expected_decision"], ";".join(r["expected_failed_rules"]),
                        r["impact"]["approver"], r["impact"]["city"], r["impact"]["rupees_at_risk"],
                        "; ".join(r["variation"]), r["plan"].replace("_", " ")])
    counts = {}
    for r in rows:
        counts[r["expected_decision"]] = counts.get(r["expected_decision"], 0) + 1
    print(f"wrote {len(rows)} cases to {out}: {counts}")


if __name__ == "__main__":
    main()

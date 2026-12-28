"""From checked bills to the books: input tax credit, duplicates, purchase register, CSV and Tally XML. No model here."""
from __future__ import annotations

import csv
import io
import re
from datetime import date
from xml.sax.saxutils import escape

import bills as B

STATES = {
    "01": "Jammu & Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana",
    "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh",
    "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
    "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra & Nagar Haveli and Daman & Diu", "27": "Maharashtra", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep",
    "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry", "35": "Andaman & Nicobar Islands", "36": "Telangana",
    "37": "Andhra Pradesh", "38": "Ladakh"}


HINDI_TITLE = re.compile(r"कर\s*(बीजक|चालान)|(टैक्स|कर)\s*(इनवॉइस|इनवाइस|इन्वॉइस|इन्वाइस)")


def last_claim_day(invoice_date: str) -> date:
    """Section 16(4) CGST Act: 30 November after the financial year of the bill (or the annual return, if earlier)."""
    d = date.fromisoformat(invoice_date)
    return date(d.year + (d.month >= 4), 11, 30)


def tax(v: dict) -> float:
    return round(sum(v.get(t) or 0 for t in B.TAXES), 2)


def itc(v: dict, items: list, title: str | None, today: date, own: str = "", duplicate: bool = False) -> tuple[str, list[str]]:
    """("claim" | "blocked" | "none", reasons). "claim" still needs the bill to appear in GSTR-2B."""
    if not tax(v):
        return "none", []
    bad, why = B.problems(v, items, today), []
    if duplicate:
        why.append("duplicate")
    if not v.get("supplier_gstin") or "supplier_gstin" in bad:
        why.append("supplier_gstin")
    if title and "TAXINVOICE" not in re.sub(r"[^A-Z]", "", title.upper()) and not HINDI_TITLE.search(title):
        why.append("not_tax_invoice")
    if not v.get("buyer_gstin"):
        why.append("no_buyer_gstin")
    elif own and v["buyer_gstin"] != own:
        why.append("not_your_gstin")
    elif "buyer_gstin" in bad:
        why.append("buyer_gstin")
    why += [c for c in ("tax_type", "tax_amount", "rate_illegal", "rate_unknown", "total_sum", "date_range", "amount_missing") if c in bad]
    if v.get("invoice_date") and "date_range" not in bad and today > last_claim_day(v["invoice_date"]):
        why.append("too_late")
    if not v.get("invoice_number") or not v.get("invoice_date"):
        why.append("details_missing")
    return ("blocked" if why else "claim"), why


def _number(s) -> str:
    return B._name(s)


def _year(v: dict) -> int | None:
    d = str(v.get("invoice_date") or "")
    return int(d[:4]) - (int(d[5:7]) < 4) if re.fullmatch(r"\d{4}-\d\d-\d\d", d) else None


def duplicate_of(v: dict, digest: str, others: list[dict]) -> tuple[int | None, str | None]:
    """(id, kind) of an earlier bill. others: [{"id", "values", "digest"}]. kind `duplicate` is sure, `maybe` is a hint."""
    maybe = None
    for o in others:
        w = o["values"]
        if o["digest"] == digest:
            return o["id"], "duplicate"
        if not v.get("supplier_gstin") or not w.get("supplier_gstin"):  # a seller without a GSTIN has only its name: that is a hint, never a proof
            who, no = B._name(v.get("supplier_name")), _number(v.get("invoice_number"))
            if who and who == B._name(w.get("supplier_name")) and (no and no == _number(w.get("invoice_number")) or v.get("grand_total") and (v["grand_total"], v.get("invoice_date")) == (w.get("grand_total"), w.get("invoice_date"))):
                maybe = maybe or o["id"]
            continue
        if v["supplier_gstin"] != w["supplier_gstin"]:
            continue
        if _number(v.get("invoice_number")) and _number(v.get("invoice_number")) == _number(w.get("invoice_number")) and _year(v) == _year(w):  # a new financial year may begin with number 1 again
            return o["id"], "duplicate"
        if v.get("grand_total") and (v["grand_total"], v.get("invoice_date")) == (w.get("grand_total"), w.get("invoice_date")):
            maybe = maybe or o["id"]
    return maybe, "maybe" if maybe else None


def lines(bill: dict) -> list[dict]:
    """Register lines of one bill, one per GST rate. bill: {"values", "items", "itc", "itc_why", "id"}."""
    v = bill["values"]
    split = (bill["split"] if "split" in bill else B.rate_split(v, bill["items"])[0]) or [{"rate": None, "taxable": v["taxable_value"] or 0, "tax": tax(v)}]
    out, left = [], {t: v.get(t) or 0 for t in B.TAXES}
    for i, s in enumerate(split):
        last = i == len(split) - 1
        part = {t: round(left[t], 2) if last else round(s["tax"] * (v.get(t) or 0) / (tax(v) or 1), 2) for t in B.TAXES}
        left = {t: left[t] - part[t] for t in B.TAXES}
        out.append({"id": bill["id"], "month": (v.get("invoice_date") or "")[:7], "date": v.get("invoice_date"),
                    "supplier": v.get("supplier_name"), "gstin": v.get("supplier_gstin"), "number": v.get("invoice_number"),
                    "place": v.get("place_of_supply"), "rate": s["rate"], "taxable": s["taxable"], **part,
                    "bill_total": v.get("grand_total"), "itc": bill["itc"], "why": bill["itc_why"]})
    return out


def register(all_bills: list[dict]) -> dict:
    """{"rows", "groups"}: groups = month x GST rate with taxable value, taxes, credit to claim and credit on hold."""
    rows = [x for b in all_bills for x in lines(b)]
    rows.sort(key=lambda r: (r["date"] or "", r["id"], r["rate"] or 0))
    groups: dict = {}
    for r in rows:
        g = groups.setdefault((r["month"], r["rate"]), {"month": r["month"], "rate": r["rate"], "taxable": 0, "cgst": 0, "sgst": 0,
                                                        "igst": 0, "claim": 0, "hold": 0})
        for k in ("taxable", *B.TAXES):
            g[k] = round(g[k] + r[k], 2)
        k = "claim" if r["itc"] == "claim" else "hold"
        g[k] = round(g[k] + sum(r[t] for t in B.TAXES), 2)
    return {"rows": rows, "groups": [groups[k] for k in sorted(groups, key=lambda k: (k[0], k[1] is None, k[1] or 0))]}


def _safe(x):
    """Text from a photo must not start a formula when the CSV is opened in a spreadsheet."""
    return "'" + x if isinstance(x, str) and x[:1] in "=+-@\t\r" else x


def to_csv(reg: dict, reasons: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\r\n")
    w.writerow(["Month", "Bill date", "Supplier", "Supplier GSTIN", "Bill number", "Place of supply", "GST rate %", "Taxable value",
                "CGST", "SGST", "IGST", "Bill total", "Input tax credit", "Reason"])
    for r in reg["rows"]:
        status = {"claim": "claim if in GSTR-2B", "blocked": "on hold", "none": "no tax"}[r["itc"]]
        w.writerow([_safe(x) for x in (r["month"], r["date"], r["supplier"], r["gstin"], r["number"], r["place"], r["rate"])] +
                   [f"{r[k]:.2f}" for k in ("taxable", *B.TAXES)] + [f"{r['bill_total'] or 0:.2f}", status, "; ".join(reasons.get(c, c) for c in r["why"])])
    return out.getvalue()


# ---- Tally ---------------------------------------------------------------------------------------------------
# Structure after https://help.tallysolutions.com/sample-xml/ (checked 23 Dec 2026). Debit: ISDEEMEDPOSITIVE Yes and a
# negative amount; credit: No and positive. Every voucher adds up to zero. Not yet tried in a real TallyPrime.
HOLD = "Input GST on hold"
LEDGERS = {"cgst": "Input CGST", "sgst": "Input SGST", "igst": "Input IGST"}


def _party(v: dict) -> str:
    return f"{v['supplier_name'] or 'Supplier'} ({v['supplier_gstin'] or 'no GSTIN'})"


def _purchase(rate) -> str:
    return "Purchases" if rate is None else f"Purchases GST {rate:g}%"


def tally_masters(all_bills: list[dict]) -> str:
    """Ledgers the vouchers use. Import first."""
    led = {}
    for b in all_bills:
        v = b["values"]
        led[_party(v)] = ("Sundry Creditors", v["supplier_gstin"])
        for r in lines(b):
            led[_purchase(r["rate"])] = ("Purchase Accounts", None)
    led.update({n: ("Duties & Taxes", None) for n in (*LEDGERS.values(), HOLD)})
    led["Round Off"] = ("Indirect Expenses", None)
    body = "".join(
        f'<TALLYMESSAGE xmlns:UDF="TallyUDF"><LEDGER NAME={_attr(n)} ACTION="Create"><NAME>{escape(n)}</NAME><PARENT>{escape(p)}</PARENT>'
        + (f"<PARTYGSTIN>{escape(g)}</PARTYGSTIN>" + (f"<LEDSTATENAME>{escape(STATES[g[:2]])}</LEDSTATENAME>" if g[:2] in STATES else "") if g else "")
        + "</LEDGER></TALLYMESSAGE>\n" for n, (p, g) in led.items())
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<ENVELOPE><HEADER><TALLYREQUEST>Import Data</TALLYREQUEST></HEADER><BODY><IMPORTDATA>'
            "<REQUESTDESC><REPORTNAME>All Masters</REPORTNAME></REQUESTDESC><REQUESTDATA>\n" + body +
            "</REQUESTDATA></IMPORTDATA></BODY></ENVELOPE>\n")


def _attr(s: str) -> str:
    return '"' + escape(s, {'"': "&quot;"}) + '"'


def entries(bill: dict) -> list[tuple[str, float]]:
    """(ledger, amount) of one purchase voucher; debits negative, credits positive, sum zero."""
    v, rows = bill["values"], lines(bill)
    out = [(_party(v), v["grand_total"])]
    out += [(_purchase(r["rate"]), -r["taxable"]) for r in rows]
    if bill["itc"] == "claim":
        out += [(LEDGERS[t], -v[t]) for t in B.TAXES if v[t]]
    elif tax(v):
        out.append((HOLD, -tax(v)))
    rest = -round(sum(a for _, a in out), 2)  # the printed round-off; also takes up a sum that does not fit on the bill
    return out + ([("Round Off", rest)] if rest else [])


def tally_vouchers(all_bills: list[dict]) -> str:
    out = []
    for b in all_bills:
        v = b["values"]
        led = "".join(
            f"<LEDGERENTRIES.LIST><LEDGERNAME>{escape(n)}</LEDGERNAME><ISDEEMEDPOSITIVE>{'Yes' if a < 0 else 'No'}</ISDEEMEDPOSITIVE>"
            f"{'<ISPARTYLEDGER>Yes</ISPARTYLEDGER>' if i == 0 else ''}<AMOUNT>{a:.2f}</AMOUNT>"
            + (f"<BILLALLOCATIONS.LIST><NAME>{escape(v['invoice_number'] or '')}</NAME><BILLTYPE>New Ref</BILLTYPE><AMOUNT>{a:.2f}</AMOUNT></BILLALLOCATIONS.LIST>" if i == 0 else "")
            + "</LEDGERENTRIES.LIST>" for i, (n, a) in enumerate(entries(b)))
        out.append('<TALLYMESSAGE xmlns:UDF="TallyUDF"><VOUCHER VCHTYPE="Purchase" ACTION="Create" OBJVIEW="Accounting Voucher View">'
                   f"<DATE>{(v['invoice_date'] or '').replace('-', '')}</DATE><REFERENCEDATE>{(v['invoice_date'] or '').replace('-', '')}</REFERENCEDATE>"
                   f"<VOUCHERTYPENAME>Purchase</VOUCHERTYPENAME><REFERENCE>{escape(v['invoice_number'] or '')}</REFERENCE>"
                   f"<PARTYLEDGERNAME>{escape(_party(v))}</PARTYLEDGERNAME><NARRATION>Read by Patram from a photo, checked in Purchase bills to books, bill {b['id']}</NARRATION>"
                   f"{led}</VOUCHER></TALLYMESSAGE>\n")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Import</TALLYREQUEST><TYPE>Data</TYPE>'
            "<ID>Vouchers</ID></HEADER><BODY><DESC></DESC><DATA>\n" + "".join(out) + "</DATA></BODY></ENVELOPE>\n")

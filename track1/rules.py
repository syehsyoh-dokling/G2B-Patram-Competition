"""Track 1 invoice rules, in plain code.

Self-contained: standard library only, so the same text can be pasted into the
Playground's "Check" (rules in code) block if that block runs Python, and is also
used by the reference run and the tests in this repo.

Input: a dict of fields that the Extract step read from a GST tax invoice
(see invoice_schema.json). Output: a decision and the list of rules that failed.

    APPROVE  every rule passes and every field was read with confidence
    FLAG     the invoice itself breaks one or more rules (named in failed_rules)
    REVIEW   a required field is missing, unreadable or read without confidence,
             so a person must look; the pipeline does not guess

Synthetic data only. The allowed GST rates follow the GST 2.0 slabs from
22 Sep 2025 (0, 0.25, 3, 5, 18, 40 percent); check them against the current
notification before relying on them, and edit ALLOWED_RATES if needed. Invoices dated before
that day may carry the old slabs (OLD_RATES).
"""
from __future__ import annotations

import re
from datetime import date

ALLOWED_RATES = {0.0, 0.25, 3.0, 5.0, 18.0, 40.0}
OLD_RATES = {0.0, 0.25, 3.0, 5.0, 12.0, 18.0, 28.0}
NEW_RATES_FROM = date(2025, 9, 22)
MONEY_TOL = 0.50      # rupees, for line and sum checks (printed amounts are rounded)
TAX_TOL = 1.00        # rupees, tax vs rate x taxable value
ROUND_OFF_MAX = 1.00  # rupees, largest round-off an invoice may carry
GST_START = date(2017, 7, 1)

REQUIRED = [
    "document_title", "invoice_number", "invoice_date", "supplier_gstin", "place_of_supply_state_code",
    "line_items", "gst_rate_percent", "taxable_value", "cgst", "sgst", "igst",
    "round_off", "grand_total",
]

RULES = {
    "R1_SUPPLIER_GSTIN": "Supplier GSTIN has the 15-character format and a valid check digit",
    "R2_BUYER_GSTIN": "Buyer GSTIN, if printed, has the 15-character format and a valid check digit",
    "R3_LINE_MATH": "For every line, quantity x rate equals the line amount, after the discounts printed in that line; "
                    "goods given free have the amount 0",
    "R4_TAXABLE_SUM": "The line amounts add up to the taxable value",
    "R5_TAX_TYPE": "Same state (supplier GSTIN state = place of supply): CGST = SGST and no IGST; "
                   "different state: IGST only",
    "R6_TAX_AMOUNT": "Total tax equals the GST rate x taxable value (or the sum over the lines, if each line has its rate)",
    "R7_RATE_ALLOWED": "The GST rate is one of the allowed slabs",
    "R8_GRAND_TOTAL": "Taxable value + taxes + round-off equals the grand total, and round-off is at most 1 rupee; "
                      "a total in whole rupees may be rounded without a printed round-off",
    "R9_DATE": "The invoice date is a real date between 1 Jul 2017 and the check date",
    "R10_DUPLICATE": "The same supplier GSTIN and invoice number were not already seen in this batch "
                     "(needs the whole batch; check_batch only)",
}

_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_B36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_check_char(first14: str) -> str:
    """Check character for the first 14 characters of a GSTIN (base-36, factors 1,2,1,2...)."""
    total = 0
    for i, ch in enumerate(first14):
        product = _B36.index(ch) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return _B36[(36 - total % 36) % 36]


def gstin_ok(gstin) -> bool:
    if not isinstance(gstin, str):
        return False
    g = gstin.strip().upper()
    return bool(_GSTIN_RE.match(g)) and gstin_check_char(g[:14]) == g[14]


_AS_LETTER, _AS_DIGIT = str.maketrans("012568", "OIZSGB"), str.maketrans("OQDILZSGB", "000112568")
_TWINS = {"0": "O", "O": "0", "1": "I", "I": "1", "2": "Z", "Z": "2", "5": "S", "S": "5", "8": "B", "B": "8"}


def gstin_lookalike(gstin, free: bool = True):
    """270UJCP6180E1ZQ -> 27OUJCP6180E1ZQ. Eleven places of a GSTIN can hold only a letter or only a digit, so O and 0 are told apart by the place.
    Used only if the check digit is then right; otherwise the value stays as it was read. Places 13 and 15 take both: at most one of them
    may change, and only if a single choice fits. free=False leaves these two alone: a wrong check digit 5 on the page would become a right S."""
    if not isinstance(gstin, str) or gstin_ok(gstin):
        return gstin
    g = re.sub(r"\s+", "", gstin).upper()
    if len(g) != 15:
        return gstin
    w = g[:2].translate(_AS_DIGIT) + g[2:7].translate(_AS_LETTER) + g[7:11].translate(_AS_DIGIT) + g[11].translate(_AS_LETTER) + g[12] + g[13].replace("2", "Z") + g[14]
    if sum(x != y for x, y in zip(g, w)) > 4:
        return gstin
    if gstin_ok(w):
        return w
    fits = [x for i in (12, 14) if free and w[i] in _TWINS for x in [w[:i] + _TWINS[w[i]] + w[i + 1:]] if gstin_ok(x)]
    return fits[0] if len(fits) == 1 else gstin


def _num(x):
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).replace(",", "").replace("Rs.", "").replace("Rs", "").replace("\u20b9", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def line_ok(li: dict) -> bool:
    """quantity x rate = amount. The printed rate is itself rounded to paise, which counts for large quantities.

    `discounts`: what the row prints as discount, e.g. [24.41] or ["5%", 6.99, "1.5%"]. One of them, or several one after the other,
    must lead to the amount. The same discount is often printed twice, as a percentage and in rupees,
    and a column with the % only in its head gives a number without the sign. An amount above
    quantity x rate can never be explained by a discount.
    `discount_not_given` (set by track3/review.py): the row prints a discount that its amount leaves out.
    """
    if li.get("discount_not_given"):
        return False
    q, r, a = (_num(li[k]) for k in ("quantity", "rate", "amount"))
    if a == 0 and q * r > 0:
        return True  # free goods: nothing is charged, and the sum of the lines is checked apart
    ends = [q * r]
    for d in (li.get("discounts") or [])[:4]:
        percent, d = "%" in str(d), _num(str(d).replace("%", ""))
        if d and d > 0:
            ends += [e for x in ends for e in ([x - d] if not percent else []) + ([x * (1 - d / 100)] if percent or d <= 100 else [])]
    return min(abs(x - a) for x in ends) <= max(MONEY_TOL, 0.005 * abs(q))


def by_line(fields: dict) -> bool:
    """True if the GST rate is printed per item and not on the tax lines (an invoice can mix rates)."""
    lines = fields.get("line_items")
    return not _num(fields.get("gst_rate_percent")) and isinstance(lines, list) and any(
        isinstance(li, dict) and _num(li.get("gst_rate_percent")) is not None for li in lines)


def _missing(fields: dict) -> list[str]:
    out, per_line = [], by_line(fields)
    for k in REQUIRED:
        if k == "gst_rate_percent" and per_line:
            continue
        v = fields.get(k)
        if v is None or v == "" or v == []:
            out.append(k)
    for i, li in enumerate(fields.get("line_items") or []):
        for k in ("quantity", "rate", "amount", *(["gst_rate_percent"] if per_line else [])):
            if _num((li or {}).get(k)) is None:
                out.append(f"line_items[{i}].{k}")
    for k in ("gst_rate_percent", "taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total"):
        if k not in out and _num(fields.get(k)) is None and not (k == "gst_rate_percent" and per_line):
            out.append(k)
    return out


RATE_PARTS = ["cgst_rate_percent", "sgst_rate_percent", "igst_rate_percent"]


def prepare(fields: dict) -> dict:
    """Turn values copied as printed into the values the rules use.

    - The page prints one rate per tax line (CGST 2.5%, SGST 2.5%). The invoice's GST rate is their sum.
    - "Unregistered (consumer)" in place of the buyer GSTIN means that there is none.
    """
    f = dict(fields)
    if any(k in f for k in RATE_PARTS):
        parts = [_num(f.get(k)) for k in RATE_PARTS]
        read = [x for x in parts if x is not None]
        f["gst_rate_percent"] = round(sum(read), 4) if read else None
    if re.search(r"unregistered|consumer|^\s*(urp|na|n/a|none|nil)\s*$", str(f.get("buyer_gstin") or ""), re.I):
        f["buyer_gstin"] = None
    for k in ("supplier_gstin", "buyer_gstin"):
        if isinstance(f.get(k), str):
            f[k] = re.sub(r"\s+", "", f[k])  # Patram sometimes writes a space between the characters
    return f


def allowed_rates(invoice_date) -> set[float]:
    try:
        old = date.fromisoformat(str(invoice_date).strip()) < NEW_RATES_FROM
    except ValueError:
        old = False
    return OLD_RATES if old else ALLOWED_RATES


def check(fields: dict, today: date | None = None) -> dict:
    """Return {"decision", "failed_rules", "review_reasons", "details"}."""
    fields = prepare(fields)
    today = today or date.today()
    review = [f"missing: {k}" for k in _missing(fields)]
    for k in fields.get("unreadable_fields") or []:
        review.append(f"unreadable: {k}")
    if fields.get("confident") is False:
        review.append("reader not confident")
    title = fields.get("document_title")
    if isinstance(title, str) and title.strip() and "TAX INVOICE" not in title.upper().replace("-", " "):
        review.append(f"not a tax invoice: {title.strip()}")
    if review:
        return {"decision": "REVIEW", "failed_rules": [], "review_reasons": review, "details": {}}

    failed, details = [], {}

    if not gstin_ok(fields["supplier_gstin"]):
        failed.append("R1_SUPPLIER_GSTIN")
    buyer = fields.get("buyer_gstin")
    if buyer not in (None, "", "URP", "NA") and not gstin_ok(buyer):
        failed.append("R2_BUYER_GSTIN")

    lines = fields["line_items"]
    bad_lines = [i for i, li in enumerate(lines) if not line_ok(li)]
    if bad_lines:
        failed.append("R3_LINE_MATH")
        details["R3_LINE_MATH"] = f"lines {bad_lines}"

    taxable = _num(fields["taxable_value"])
    line_sum = sum(_num(li["amount"]) for li in lines)
    if abs(line_sum - taxable) > MONEY_TOL:
        failed.append("R4_TAXABLE_SUM")
        details["R4_TAXABLE_SUM"] = f"lines sum {line_sum:.2f} vs taxable {taxable:.2f}"

    cgst, sgst, igst = _num(fields["cgst"]), _num(fields["sgst"]), _num(fields["igst"])
    supplier_state = str(fields["supplier_gstin"]).strip()[:2]
    pos = str(fields["place_of_supply_state_code"]).strip().zfill(2)[:2]
    intra = supplier_state == pos
    if intra:
        type_ok = abs(igst) <= 0.005 and abs(cgst - sgst) <= 0.015  # one paisa apart: half of an odd tax
    else:
        type_ok = abs(cgst) <= 0.005 and abs(sgst) <= 0.005
    if not type_ok:
        failed.append("R5_TAX_TYPE")
        details["R5_TAX_TYPE"] = ("intra-state" if intra else "inter-state") + f" (supplier {supplier_state}, supply {pos})"

    if by_line(fields):
        rates = [_num(li["gst_rate_percent"]) for li in lines]
        expected_tax = sum(_num(li["amount"]) * r for li, r in zip(lines, rates)) / 100.0
    else:
        rates = [_num(fields["gst_rate_percent"])]
        expected_tax = taxable * rates[0] / 100.0
    if abs((cgst + sgst + igst) - expected_tax) > TAX_TOL:
        failed.append("R6_TAX_AMOUNT")
        details["R6_TAX_AMOUNT"] = f"tax {cgst + sgst + igst:.2f} vs expected {expected_tax:.2f}"

    wrong = [r for r in rates if r not in allowed_rates(fields["invoice_date"])]
    if wrong:
        failed.append("R7_RATE_ALLOWED")
        details["R7_RATE_ALLOWED"] = ", ".join(f"{r:g}%" for r in wrong)

    ro, gt = _num(fields["round_off"]), _num(fields["grand_total"])
    off = abs(taxable + cgst + sgst + igst + ro - gt)
    silent = ro == 0 and gt == round(gt) and off <= 0.505  # rounded to the nearest rupee, and the page does not say so
    if (off > 0.01 and not silent) or abs(ro) > ROUND_OFF_MAX:
        failed.append("R8_GRAND_TOTAL")
        details["R8_GRAND_TOTAL"] = f"sum {taxable + cgst + sgst + igst + ro:.2f} vs total {gt:.2f}"

    try:
        d = date.fromisoformat(str(fields["invoice_date"]).strip())
        if not (GST_START <= d <= today):
            raise ValueError
    except ValueError:
        failed.append("R9_DATE")

    return {"decision": "FLAG" if failed else "APPROVE", "failed_rules": failed,
            "review_reasons": [], "details": details}


def _dup_key(fields: dict):
    g, n = fields.get("supplier_gstin"), fields.get("invoice_number")
    if not g or not n:
        return None
    return str(g).strip().upper(), re.sub(r"\s+", "", str(n)).upper()


def check_batch(batch: list[dict], today: date | None = None) -> list[dict]:
    """check() on each document, plus R10: a repeat of an earlier supplier GSTIN + invoice number is FLAGged.

    The first copy keeps its own decision; every later copy fails R10 even if it is otherwise clean.
    """
    seen, out = set(), []
    for fields in batch:
        res = check(fields, today=today)
        key = _dup_key(fields)
        if key and key in seen and res["decision"] != "REVIEW":
            res = dict(res, decision="FLAG", failed_rules=res["failed_rules"] + ["R10_DUPLICATE"])
        if key:
            seen.add(key)
        out.append(res)
    return out

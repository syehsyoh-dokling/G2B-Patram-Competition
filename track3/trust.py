"""Give every invoice field a status: ACCEPT, REVIEW or ABSTAIN.

Input: two independent reads of the same page (dicts that follow track1/invoice_schema.json).

  ABSTAIN  Patram found no readable value, so there is no answer to give
  REVIEW   there is a value but a reason to doubt it: the two reads differ, only one read
           is usable, Patram said it was guessing, or an invoice rule that uses it fails
  ACCEPT   nothing speaks against the value

A failed rule means either a misread or a real error on the invoice. Code cannot tell
which, so both go to a person. Policies switch the signals on one by one:

  single   accept whatever the first read says (Patram alone, the baseline)
  agree    + the two reads must be the same
  rules    + no invoice rule that uses the field may fail            <- the proposed system
  strict   + at least one invoice rule must have confirmed the field
"""
from __future__ import annotations

import copy
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "track1"))
import rules  # noqa: E402

POLICIES = ["single", "agree", "rules", "strict"]
NUMBERS = ["gst_rate_percent", "taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total"]
TEXTS = ["document_title", "invoice_number", "invoice_date", "supplier_gstin", "buyer_gstin",
         "place_of_supply_state_code"]
LINE_KEYS = ["quantity", "rate", "amount"]
TAXES = ["cgst", "sgst", "igst"]

# The fields each rule uses. "lines.x" stands for column x of every line.
RULE_FIELDS = {
    "R1_SUPPLIER_GSTIN": ["supplier_gstin"],
    "R2_BUYER_GSTIN": ["buyer_gstin"],
    "R3_LINE_MATH": ["lines.quantity", "lines.rate", "lines.amount"],
    # A misread amount can still fit a rate or quantity that was misread with it, so those are in doubt too.
    "R4_TAXABLE_SUM": ["lines.amount", "lines.quantity", "lines.rate", "taxable_value"],
    "R5_TAX_TYPE": ["supplier_gstin", "place_of_supply_state_code", *TAXES],
    "R6_TAX_AMOUNT": ["gst_rate_percent", "lines.gst_rate_percent", "taxable_value", *TAXES],
    "R7_RATE_ALLOWED": ["gst_rate_percent", "lines.gst_rate_percent"],
    "R8_GRAND_TOTAL": ["taxable_value", *TAXES, "round_off", "grand_total"],
    "R9_DATE": ["invoice_date"],
}


def norm(name: str, value):
    """One comparable form per value: numbers to paise, text without spaces and case."""
    if value is None or value == "":
        return None
    if name in NUMBERS or name.startswith("line"):
        n = rules._num(value)
        return None if n is None else round(n, 2)
    s = re.sub(r"\s+", "", str(value)).upper()
    return s.zfill(2) if name == "place_of_supply_state_code" else s


def clean(read) -> dict | None:
    """Model output with the container types the code expects; odd parts become empty, not a crash.
    `discounts` count only from the question about them (review.py), never from a first read."""
    if not isinstance(read, dict):
        return None
    lines, unread = read.get("line_items"), read.get("unreadable_fields")
    return {**read, "line_items": [{k: v for k, v in x.items() if k not in ("discounts", "discount_not_given")} if isinstance(x, dict) else {} for x in lines] if isinstance(lines, list) else [],
            "unreadable_fields": [str(x) for x in unread] if isinstance(unread, list) else []}


def flatten(fields: dict | None) -> dict:
    """{'grand_total': ..., 'line1.amount': ...} with normalised values."""
    fields = rules.prepare(fields) if isinstance(fields, dict) else {}
    out = {k: norm(k, fields.get(k)) for k in TEXTS + NUMBERS}
    per_line = rules.by_line(fields)
    if per_line:
        del out["gst_rate_percent"]  # each line has its own rate
    lines = fields.get("line_items")
    for i, li in enumerate(lines if isinstance(lines, list) else [], 1):
        li = li if isinstance(li, dict) else {}
        for k in LINE_KEYS + ["gst_rate_percent"] * per_line:
            out[f"line{i}.{k}"] = norm(f"line{i}.{k}", li.get(k))
    return out


def _uses(rule: str, flat: dict) -> list[str]:
    names = []
    for f in RULE_FIELDS[rule]:
        if f.startswith("lines."):
            names += [n for n in flat if n.startswith("line") and n.endswith("." + f[6:])]
        elif f in flat:
            names.append(f)
    if rule == "R6_TAX_AMOUNT" and "gst_rate_percent" not in flat:
        names += [n for n in flat if n.endswith(".amount")]  # tax is added up over the lines
    return names


def run_rules(fields: dict, today: date) -> tuple[list[str], list[str]]:
    """(passed, failed) rules, using only rules whose inputs were all read.

    rules.check() stops at the first missing field. Here the page is partly usable, so
    missing values get a stand-in and every rule that would touch a stand-in is left out.
    """
    flat = flatten(fields)
    f = rules.prepare(copy.deepcopy(fields))
    for k in rules.RATE_PARTS:
        f.pop(k, None)  # already added up in gst_rate_percent
    f.update(document_title="TAX INVOICE", unreadable_fields=[], confident=True)
    for k in ["invoice_number", "invoice_date", "supplier_gstin", "place_of_supply_state_code"]:
        f[k] = "0" if flat[k] is None else f[k]
    for k in NUMBERS:
        f[k] = 0 if flat.get(k) is None else flat[k]
    n = len([k for k in flat if k.endswith(".amount")])
    keys = LINE_KEYS + ["gst_rate_percent"] * ("gst_rate_percent" not in flat)
    f["line_items"] = [{k: flat[f"line{i}.{k}"] or 0 for k in keys} for i in range(1, n + 1)] or [
        {k: 0 for k in LINE_KEYS}]
    for li, src in zip(f["line_items"], fields.get("line_items") or []):
        if isinstance(src, dict) and src.get("discounts"):
            li["discounts"] = src["discounts"]
        if isinstance(src, dict) and src.get("discount_not_given"):
            li["discount_not_given"] = True
    failed_all = set(rules.check(f, today=today)["failed_rules"])
    usable = []
    for r in RULE_FIELDS:
        names = _uses(r, flat)
        if names and all(flat[x] is not None for x in names):
            usable.append(r)
    return [r for r in usable if r not in failed_all], [r for r in usable if r in failed_all]


def judge(read_a: dict | None, read_b: dict | None, policy: str, today: date) -> dict:
    """{field: {"value", "status", "why"}} for one page."""
    a, b = flatten(read_a), flatten(read_b)
    ok_a, ok_b = isinstance(read_a, dict), isinstance(read_b, dict)
    if policy == "single":
        unread = _unreadable(read_a)
        return {n: _answer(v, "ACCEPT", "") if _has_answer(n, v, unread, ok_a) else _answer(None, "ABSTAIN", "not read")
                for n, v in a.items()}

    unread = _unreadable(read_a) | _unreadable(read_b)
    names = list(a) + [n for n in b if n not in a]
    passed, failed = run_rules(read_a, today) if ok_a and policy != "agree" else ([], [])
    hit = {n: [r for r in failed if n in _uses(r, a)] for n in names}
    backed = {n for r in passed for n in _uses(r, a)}
    guess = [x for x in (read_a, read_b) if isinstance(x, dict) and x.get("confident") is False]
    out = {}
    for n in names:
        va, vb = a.get(n), b.get(n)
        if va is None and vb is None:
            if ok_a and ok_b and _has_answer(n, None, unread, True):
                out[n] = _answer(None, "ACCEPT", "not printed on the page")
            else:
                out[n] = _answer(None, "ABSTAIN", "not read")
        elif not (ok_a and ok_b):
            out[n] = _answer(va if va is not None else vb, "REVIEW", "only one usable read")
        elif va != vb:
            out[n] = _answer(va, "REVIEW", f"reads differ: {va} / {vb}")
        elif n in unread or guess:
            out[n] = _answer(va, "REVIEW", "Patram was not sure")
        elif hit[n]:
            out[n] = _answer(va, "REVIEW", "failed " + ", ".join(hit[n]))
        elif policy == "strict" and n not in backed:
            out[n] = _answer(va, "REVIEW", "no rule confirms it")
        else:
            out[n] = _answer(va, "ACCEPT", "")
    return out


def _unreadable(read: dict | None) -> set[str]:
    u = (read or {}).get("unreadable_fields") if isinstance(read, dict) else None
    return {str(x) for x in u} if isinstance(u, list) else set()


def _has_answer(name: str, value, unread: set[str], read_ok: bool) -> bool:
    # A consumer invoice has no buyer GSTIN, so "none printed" is an answer for that field only.
    return value is not None or (name == "buyer_gstin" and read_ok and name not in unread)


def _answer(value, status: str, why: str) -> dict:
    return {"value": value, "status": status, "why": why}


def decide_invoice(read_a: dict | None, read_b: dict | None, today: date) -> dict:
    """Page decision: APPROVE or FLAG only when both reads say the same, else REVIEW."""
    if not isinstance(read_a, dict) or not isinstance(read_b, dict):
        return {"decision": "REVIEW", "failed_rules": []}
    if flatten(read_a) != flatten(read_b) or read_b.get("confident") is False or _unreadable(read_b):
        return {"decision": "REVIEW", "failed_rules": []}
    return rules.check(read_a, today=today)

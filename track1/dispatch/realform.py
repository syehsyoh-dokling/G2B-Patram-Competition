"""Values as the official e-way bill prints them. Used by the application, not by the Playground.

The real form puts two things into one box: "KA12BE2345 & 3463 & 03/12/2022" is the vehicle, the transport document and its date, and
"37BZN PM943 0M1KL ,NIC TECHNICAL TEAM" a GSTIN with the name of its owner. Patram copies the box, sometimes all of it and sometimes a part.
This takes the value out of the box. It never adds or changes a sign: what does not fit stays as it was read, and the rules then doubt it.
Found with official_bills.py on 26 December 2026.
"""
from __future__ import annotations

import re

GSTIN = re.compile(r"(?:GSTIN:?)?(\d{2}[A-Z0-9]{13})(?:[,\-:(].*|[A-Z]{3}.*)?")  # one letter too many is a misreading, not a name


def one(key: str, v):
    """key: the name of the value. v: the value after run_cases.clean, so codes have no spaces and are upper case."""
    if not isinstance(v, str):
        return v
    if key == "vehicle_number" and "&" in v:
        return v.split("&")[0] or None
    if key.endswith("gstin") and len(v) > 15:
        m = GSTIN.fullmatch(v)
        return m.group(1) if m else v
    return v


def tidy(values: dict) -> dict:
    """values: "e2.vehicle_number" -> value. A bill's own number is not the number of its invoice, and no truck drives 0 km: such values count as not read."""
    out = {k: one(k.split(".")[1], v) for k, v in values.items()}
    for k, v in values.items():
        b, name = k.split(".")
        if name == "distance_km" and v == 0:
            out[k] = None
        if name == "invoice_number" and v is not None and re.sub(r"\D", "", str(values.get(f"{b}.bill_number") or "")) == re.sub(r"[\W_]", "", str(v)):
            out[k] = None
    return out

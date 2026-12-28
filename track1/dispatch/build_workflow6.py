"""Write workflow6.json: workflow5.json after its first run in the Playground itself.

Through the API workflow5.json was right for 28 of 30 trucks with other layouts, in the Playground for 24 (27 December 2026). It let no problem truck go, but it
stopped 5 of 12 clean ones. The log of the run shows the words in which the Playground asks, and they are not the ones run_cases.py used. Asked in those words:

  invoice number   on the form that calls it "Party Bill No." Patram gave nothing, or the number of the receipt   -> all looks name both, and say what is not meant
  value            "value of goods" fits the taxable amount better when the e-way bill prints both amounts         -> all looks ask for the amount with tax
  date             on the form that calls it "Booking Date" two looks gave nothing                                  -> the looks name it
  GSTIN            the last two characters, ZO, were read as Z0 or 20 on one of the two papers                      -> see same_company()
  missing look     one look without an answer made the whole formula unknown, although the two others agreed         -> see forgive()

run_cases.py asks workflow6.json in the words of the Playground and works its rules out in the same way (playground.py).

Usage: python track1/dispatch/build_workflow6.py
"""
from __future__ import annotations

import json
import re

import build_workflow as two
import build_workflow5 as five

HINTS = {
    "e2.invoice_value": "the total invoice amount, with tax; not the taxable amount",
    "e5.invoice_value": "total value with tax; if a taxable amount and a total are printed, the total",
    "e8.invoice_value": "the full amount of the invoice, tax included",
    "e3.invoice_number": "Invoice No. or Party Bill No.; every character, with its slashes",
    "e6.invoice_number": "Invoice No. or Party Bill No.; every character, with its slashes",
    "e9.invoice_number": "Inv. No. or Party Bill No., the seller's invoice; every character, with its slashes; not the L.R., G.R. or C.N. number",
    "e6.dispatch_date": "the date of this receipt, also called Booking Date; " + two.AS_PRINTED,
    "e9.dispatch_date": "the date on which the goods were booked; " + two.AS_PRINTED,
    "e12.invoice_number": "Invoice No. or Party Bill No.",
    "e12.bill_number": "the 12 digits of the e-way bill number (EWB); " + five.four.EVERY,
}


STRICT = {"valid_until", "generated_date", "distance_km", "dispatch_date"}  # nothing on another paper confirms these: one look without an answer calls a person


def forgive(calc: str) -> str:
    """A look without an answer counts as an answer of its own, one that no other look can share. So two looks that agree still win, and two without one do not."""
    def put(m):
        free = m[2] in STRICT or m[2] in ("document_title", "altered") or m[2].endswith("_iso")
        return m[0] if free else f"first({m[0]}, \"missing {'abcdefghijkl'[int(m[1]) - 1]}\")"
    return re.sub(r"\be(\d+)\.(\w+)", put, calc)


def same_company(a: str, b: str) -> str:
    """Two readings of one GSTIN that ends in ZO: Z was read as 2, or O as 0. The first 13 characters are the same and one of the two numbers is valid.
    Any other difference, also in the last character alone, still goes to a person."""
    at = lambda v, n: f"mid({v}, {n}, 1)"  # noqa: E731
    z = " && ".join(f"({at(v, 14)} == \"Z\" || {at(v, 14)} == \"2\")" for v in (a, b))
    o = " && ".join(f"({at(v, 15)} == \"O\" || {at(v, 15)} == \"0\")" for v in (a, b))
    return (f"mid({a}, 1, 13) == mid({b}, 1, 13) && {z} && ({at(a, 15)} == {at(b, 15)} || {o}) && "
            f"(valid({a}, \"gstin\") || valid({b}, \"gstin\"))")


def workflow() -> dict:
    w = five.workflow()
    w |= {"id": "dispatch6", "name": "Truck dispatch check, for papers of any layout (6)"}
    left = dict(HINTS)
    for b in w["blocks"]:
        for f in b.get("fields", []):
            f["hint"] = left.pop(f"{b['id']}.{f['key']}", f["hint"])
    assert not left, left
    rules = next(b for b in w["blocks"] if b["id"] == "c1")["rules"]
    for who in ("seller", "buyer"):
        a, b = f"c0.e1_{who}_gstin", f"c0.e2_{who}_gstin"
        r = next(r for r in rules if r["label"] == f"The {who} GSTIN is the same on both papers, or valid on both")
        old, r["calc"] = r["calc"], f"{r['calc']} || {same_company(a, b)}"
        assert rules[-1]["calc"].count(f"({old})") == 1
        rules[-1]["calc"] = rules[-1]["calc"].replace(f"({old})", f"({r['calc']})")
    for b in w["blocks"]:
        for r in b.get("rules", []):
            r["calc"] = forgive(r["calc"])
    return w


if __name__ == "__main__":
    w = workflow()
    (two.HERE / "workflow6.json").write_text(json.dumps(w, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("workflow6.json:", sum(b["type"] == "extract" for b in w["blocks"]), "looks,", sum(len(b.get("rules", [])) for b in w["blocks"]), "rules, longest formula",
          max(len(r.get("calc", "")) for b in w["blocks"] for r in b.get("rules", [])), "characters")

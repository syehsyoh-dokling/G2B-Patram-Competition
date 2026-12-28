"""Write workflow5.json: workflow4.json with questions that also fit papers of another layout, and one more short look at the lorry receipt.

On 12 trucks with new layouts (make_layouts.py, layoutdev) workflow4.json let no problem truck go, but it stopped 4 of 6 clean ones. The rules were right,
the questions were not:

  title     asked for "the title printed at the top" Patram gave the name of the company       -> asks for the words that name the kind of paper
  dates     "07-Oct-26" has no full year, and the Playground knows no such date                 -> see long_year()
  boxes     the portal prints "KL07DE8632 & 77863 & 09/10/2026" and "GSTIN, name" in one box   -> asks for the vehicle number or the GSTIN only
  receipt   the third look took the number of the receipt for the number of the invoice        -> says which one is not meant

A lorry receipt may also be called goods receipt or bilty. The new look asks for the e-way bill number on the lorry receipt alone (pack_01 was stopped because
of it). No rule that compares papers was changed.

Asked to write every year with four digits, Patram turned day and month around on many papers. So it still copies the dates as printed.

Usage: python track1/dispatch/build_workflow5.py
"""
from __future__ import annotations

import json

import build_workflow as two
import build_workflow3 as three
import build_workflow4 as four

TITLE = "the words that name the kind of paper, such as its heading; not the name of a company"
PLATE = "without spaces or dashes; if other numbers follow in the same box after a & sign, leave them out"
TAX = "the GSTIN only, without the name printed behind it"
HINTS = {
    **{f"{b}.document_title": TITLE for b in ("e1", "e2", "e3")},
    "e2.vehicle_number": "the vehicle number in Part B, " + PLATE, "e8.vehicle_number": "the registration number of the truck, " + PLATE,
    "e9.vehicle_number": "the number of the lorry or truck, without spaces or dashes",
    "e8.seller_gstin": "the tax number of the supplier; " + TAX, "e8.buyer_gstin": "the tax number of the recipient; " + TAX,
    "e9.invoice_number": "the number of the invoice or party bill written on this receipt",
}
# The invoice number is asked along because Patram answered a question for one single number with a list. It is not used.
NEW = ("e12", "Lorry receipt, numbers only", "d3", [("bill_number", "code", "e-way bill number (EWB); " + four.EVERY), ("invoice_number", "code", "invoice number")])
LORRY = ('"lorry", "consignment"', '"lorry", "consignment", "goods receipt", "bilty"')

MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
LONG = {"e1": "invoice_date", "e3": "dispatch_date"}  # an e-way bill comes from the portal and has full years


def long_year(v: str, iso: str) -> str:
    """02-Oct-26 or 02/10/26: the same date as Patram wrote it a second time (2026-10-02), if day, month and year are those of the printed one.
    Every other form of a date stays as it was copied."""
    month = "\"\""
    for n, m in enumerate(MONTHS, 1):
        month = f"if(upper(mid({v}, 4, 3)) == \"{m}\", \"{n:02d}\", {month})"
    same = lambda at, size, want: f"mid({iso}, {at}, {size}) == {want}"  # noqa: E731
    base = f"mid({iso}, 1, 2) == \"20\" && {same(9, 2, f'mid({v}, 1, 2)')}"
    word = f"mid({v}, 9, 1) != \"\" && mid({v}, 10, 1) == \"\" && {base} && {same(6, 2, month)} && {same(3, 2, f'mid({v}, 8, 2)')}"
    number = (f"mid({v}, 8, 1) != \"\" && mid({v}, 9, 1) == \"\" && mid({v}, 3, 1) == mid({v}, 6, 1) && {base} && {same(6, 2, f'mid({v}, 4, 2)')} && "
              f"{same(3, 2, f'mid({v}, 7, 2)')}")
    return f"if(({word}) || ({number}), {iso}, {v})"


def workflow() -> dict:
    codes, fourth = four.CODES, four.FOURTH
    four.CODES, four.FOURTH = {**codes, NEW[0]: NEW[1:]}, {**fourth, "e3.bill_number": "e12.bill_number"}
    try:
        w = four.workflow()
    finally:
        four.CODES, four.FOURTH = codes, fourth
    w |= {"id": "dispatch5", "name": "Truck dispatch check, for papers of any layout"}
    left = dict(HINTS)
    for b in w["blocks"]:
        for f in b.get("fields", []):
            f["hint"] = left.pop(f"{b['id']}.{f['key']}", f["hint"])
        for r in b.get("rules", []):
            r["calc"] = r["calc"].replace(*LORRY)
    assert not left, left
    at = {b["id"]: b for b in w["blocks"]}
    for b, k in LONG.items():
        at[b]["fields"].append({"key": k + "_iso", "kind": "str", "hint": f"the {k.replace('_', ' ')} once more, as year-month-day with four digits for the year"})
        r = next(r for r in at["c0"]["rules"] if r["key"] == f"{b}_{k}")
        r["calc"] = long_year(r["calc"], f"{b}.{k}_iso")
    return w


if __name__ == "__main__":
    w = workflow()
    (two.HERE / "workflow5.json").write_text(json.dumps(w, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("workflow5.json:", sum(b["type"] == "extract" for b in w["blocks"]), "looks,", sum(len(b.get("rules", [])) for b in w["blocks"]), "rules, longest formula",
          max(len(r.get("calc", "")) for b in w["blocks"] for r in b.get("rules", [])), "characters")

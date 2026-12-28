"""Write workflow.json: the truck dispatch check, in the file format of the BharatGen Playground.

Three papers, two independent looks at each one, then rules in code:
  a value counts only when both looks read the same thing; then the rules may stop the truck,
  otherwise the case goes to a person with the value named.

Usage: python track1/dispatch/build_workflow.py
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


PAGE = {"d1": "1", "d2": "2", "d3": "3"}  # one PDF for each truck: invoice, e-way bill, lorry receipt


def papers():
    return {"id": "d1", "title": "Papers of one truck", "type": "document",
            "expected": "tax invoice, e-way bill and lorry receipt, in this order", "verify": False, "onMismatch": "stop",
            "sample": None, "fileName": None, "slot": "Papers of one truck", "after": [], "batch": True}


def extract(i, title, d, fields):
    return {"id": i, "title": title, "after": ["d1"], "type": "extract", "doc": "d1", "pages": {"mode": "choose", "list": PAGE[d]},
            "fields": [{"key": k, "kind": t, "hint": h} for k, t, h in fields], "tables": [], "when": None,
            "onError": {"mode": "stop", "retries": 5}}  # the shared server is sometimes busy; this changes no reading and no rule


AS_PRINTED = "copied exactly as printed, do not reorder it: in India the day comes first"
PLATE = "without spaces: 2 letters, 2 digits, 1 to 3 letters, 4 digits"
ALTERED = ("altered", "bool", "true if any typed or written value on the page is struck out, rewritten, smudged or hidden "
           "under a stamp; false if every value can be read")
FIRST = {
    "e1": ("Invoice, first look", "d1", [
        ("document_title", "str", "the title printed at the top"),
        ("invoice_number", "code", "as printed, with its slashes"), ("invoice_date", "date", AS_PRINTED),
        ("seller_gstin", "code", "GSTIN of the seller at the top"), ("buyer_gstin", "code", "GSTIN of the consignee or buyer"),
        ("packages", "num", "total packages"), ("grand_total", "money", "the invoice total with tax")]),
    "e2": ("E-way bill, first look", "d2", [
        ("document_title", "str", "the title printed at the top"),
        ("bill_number", "code", "the e-way bill number, without spaces"), ("generated_date", "date", AS_PRINTED + ", without the time"),
        ("valid_until", "date", AS_PRINTED), ("distance_km", "num", ""),
        ("invoice_number", "code", "the document number in Part A, with its slashes"),
        ("invoice_date", "date", "the document date in Part A; " + AS_PRINTED), ("seller_gstin", "code", "GSTIN of supplier"),
        ("buyer_gstin", "code", "GSTIN of recipient"), ("invoice_value", "money", "value of goods"),
        ("vehicle_number", "code", "the vehicle number in Part B, without spaces")]),
    "e3": ("Lorry receipt, first look", "d3", [
        ("document_title", "str", "the title printed at the top"), ("dispatch_date", "date", AS_PRINTED),
        ("vehicle_number", "code", "without spaces"), ("invoice_number", "code", "with its slashes"),
        ("bill_number", "code", "the e-way bill number, without spaces; empty if none is written"),
        ("packages", "num", "number of packages")]),
}
SECOND = {
    "e4": ("Invoice, second look", "d1", [
        ("grand_total", "money", "the last amount at the bottom, after tax"), ("packages", "num", ""),
        ("buyer_gstin", "code", "15 characters, under the buyer's name"),
        ("seller_gstin", "code", "15 characters, under the seller's name"), ("invoice_date", "date", AS_PRINTED),
        ("invoice_number", "code", "every character, with its slashes"), ALTERED]),
    "e5": ("E-way bill, second look", "d2", [
        ("vehicle_number", "code", "Part B; " + PLATE),
        ("invoice_value", "money", ""), ("buyer_gstin", "code", "15 characters"), ("seller_gstin", "code", "15 characters"),
        ("invoice_date", "date", "document date; " + AS_PRINTED), ("invoice_number", "code", "document no., every character"),
        ("distance_km", "num", ""), ("valid_until", "date", AS_PRINTED), ("generated_date", "date", AS_PRINTED + ", without the time"),
        ("bill_number", "code", "every digit of the e-way bill number, without spaces"), ALTERED]),
    "e6": ("Lorry receipt, second look", "d3", [
        ("packages", "num", ""), ("bill_number", "code", "every digit of the e-way bill number, without spaces; empty if none is written"),
        ("invoice_number", "code", "every character, with its slashes"),
        ("vehicle_number", "code", PLATE), ("dispatch_date", "date", AS_PRINTED), ALTERED]),
}
PAIR = {"e1": "e4", "e2": "e5", "e3": "e6"}
PAPER = {"e1": "invoice", "e2": "e-way bill", "e3": "lorry receipt"}


def same(ref: str) -> str:
    """Both looks at the page read the same value."""
    b, k = ref.split(".")
    return f"{ref} == {PAIR[b]}.{k}"


def rule(n, calc, label, severity, op="equals", value="true", key=None, field=""):
    r = {"id": f"r{n:02d}", "field": field, "op": op, "value": value, "value2": "", "other": "", "severity": severity}
    if calc:
        r["calc"] = calc
        r["label"] = label
    if key:
        r["key"] = key
    return r


def trusted(test: str, *refs: str) -> str:
    """The test may fail only on values that both looks agree on, on a page without altered values.
    Everything else is handled by the first check."""
    clear = [f"not({b}.altered)" for b in sorted({PAIR[r.split('.')[0]] for r in refs})]
    return f"if({' && '.join([same(r) for r in refs] + clear)}, {test}, true)"


def whole(ref: str, n: int, digits: bool = False) -> str:
    """At least n characters (or digits) were read; a shorter value is a misread, not a contradiction."""
    return f"mid({f'digits({ref})' if digits else ref}, {n}, 1) != \"\""


def rules() -> tuple[list, list]:
    read, n = [], 0
    for b, words in (("e1", '"invoice"'), ("e2", '"way"'), ("e3", '"lorry", "consignment"')):
        n += 1
        read.append(rule(n, f"has({b}.document_title, {words})", f"This paper is the {PAPER[b]}", "flag"))
    for b, second in PAIR.items():
        n += 1
        read.append(rule(n, f"{second}.altered", f"A value on the {PAPER[b]} is struck out, smudged or covered", "flag", value="false"))
        for k, _, _ in SECOND[second][2]:
            if k.endswith("gstin"):
                n += 1
                read.append(rule(n, f"mid({b}.{k}, 15, 1) != \"\"", f"All 15 characters of the {k.replace('_gstin', '')} GSTIN were read on the {PAPER[b]}", "flag"))
            if k == "bill_number":
                n += 1
                read.append(rule(n, f"{whole(f'{b}.{k}', 12, True)} || e2.bill_number == e3.bill_number",
                                 f"All 12 digits of the e-way bill number were read on the {PAPER[b]}", "flag"))
            if k == "vehicle_number":
                n += 1
                read.append(rule(n, f"mid(digits({b}.{k}), 6, 1) != \"\"", f"The vehicle number on the {PAPER[b]} has its 6 digits", "flag"))
            if k != "altered":
                n += 1
                read.append(rule(n, same(f"{b}.{k}"), f"Two looks agree: {k.replace('_', ' ')} on the {PAPER[b]}", "flag"))
    n += 1
    tests = [f"not({r['calc']})" if r["value"] == "false" else f"({r['calc']})" for r in read]
    # The answer is a word: a condition of a later block did not react to a plain false (seen in the Playground on 24 Dec 2026).
    read.append(rule(n, f"if({' && '.join(tests)}, \"yes\", \"no\")", "Every value was read with certainty", "flag", op="present", value="", key="sure"))
    T = [
        ("Same vehicle on e-way bill and lorry receipt", "e2.vehicle_number == e3.vehicle_number || mid(digits(e2.vehicle_number), 6, 1) == \"\" || mid(digits(e3.vehicle_number), 6, 1) == \"\"", "e2.vehicle_number", "e3.vehicle_number"),
        ("Dispatched on or before the last valid day", "days(e3.dispatch_date, e2.valid_until) >= 0", "e3.dispatch_date", "e2.valid_until"),
        ("Not dispatched before the e-way bill was made", "days(e2.generated_date, e3.dispatch_date) >= 0", "e2.generated_date", "e3.dispatch_date"),
        ("Validity fits the distance (1 day for each 200 km)", "days(e2.generated_date, e2.valid_until) <= ceil(e2.distance_km / 200)",
         "e2.generated_date", "e2.valid_until", "e2.distance_km"),
        ("Invoice not older than 180 days when the bill was made", "days(e2.invoice_date, e2.generated_date) <= 180", "e2.invoice_date", "e2.generated_date"),
        ("Same value on invoice and e-way bill", "abs(e1.grand_total - e2.invoice_value) <= 1", "e1.grand_total", "e2.invoice_value"),
        ("Same invoice number on invoice and e-way bill", "e1.invoice_number == e2.invoice_number", "e1.invoice_number", "e2.invoice_number"),
        ("Same invoice number on invoice and lorry receipt", "e1.invoice_number == e3.invoice_number", "e1.invoice_number", "e3.invoice_number"),
        ("Same invoice date on invoice and e-way bill", "e1.invoice_date == e2.invoice_date", "e1.invoice_date", "e2.invoice_date"),
        ("Same e-way bill number on the lorry receipt", "e2.bill_number == e3.bill_number || not(" + whole("e2.bill_number", 12, True) + " && " + whole("e3.bill_number", 12, True) + ")", "e2.bill_number", "e3.bill_number"),
        ("E-way bill number has 12 digits", "digits(e2.bill_number) == mid(digits(e2.bill_number), 1, 12) && mid(digits(e2.bill_number), 12, 1) != \"\" || e2.bill_number != e3.bill_number", "e2.bill_number", "e3.bill_number"),
        ("Same seller GSTIN on invoice and e-way bill", "e1.seller_gstin == e2.seller_gstin || not(" + whole("e1.seller_gstin", 15) + " && " + whole("e2.seller_gstin", 15) + ")", "e1.seller_gstin", "e2.seller_gstin"),
        ("Same buyer GSTIN on invoice and e-way bill", "e1.buyer_gstin == e2.buyer_gstin || not(" + whole("e1.buyer_gstin", 15) + " && " + whole("e2.buyer_gstin", 15) + ")", "e1.buyer_gstin", "e2.buyer_gstin"),
        ("Seller GSTIN has a right check digit", "valid(e1.seller_gstin, \"gstin\") || mid(e1.seller_gstin, 15, 1) == \"\"", "e1.seller_gstin"),
        ("Buyer GSTIN has a right check digit", "valid(e1.buyer_gstin, \"gstin\") || mid(e1.buyer_gstin, 15, 1) == \"\"", "e1.buyer_gstin"),
        ("Same number of packages on invoice and lorry receipt", "e1.packages == e3.packages", "e1.packages", "e3.packages"),
    ]
    match = []
    for label, test, *refs in T:
        n += 1
        match.append(rule(n, trusted(test, *refs), label, "fail"))
    # Sums up the rules above for the conditions of the next blocks; it never decides anything itself.
    match.append(rule(n + 1, f"if({' && '.join('(' + r['calc'] + ')' for r in match)}, \"yes\", \"no\")", "The papers agree", "flag", op="present", value="", key="agree"))
    return read, match


def workflow() -> dict:
    read, match = rules()
    blocks = [papers()]
    for i, (title, d, fields) in {**FIRST, **SECOND}.items():
        blocks.append(extract(i, title, d, fields))
    blocks.append({"id": "c1", "title": "Can the reading be trusted?", "after": list(FIRST) + list(SECOND), "type": "check", "rules": read, "when": None})
    blocks.append({"id": "c2", "title": "Do the papers agree?", "after": ["c1"], "type": "check", "rules": match, "when": None})
    on = lambda items: {"block": "", "mode": "all", "items": items}  # noqa: E731
    blocks.append({"id": "p1", "title": "Dispatch clerk: fix the papers", "after": ["c2"], "type": "review", "editable": True,
                   "instruction": "HOLD the truck. The red checks name the papers that disagree. Get the paper corrected, then run again.",
                   "when": on([{"block": "c2", "field": "agree", "op": "equals", "value": "no"}])})
    blocks.append({"id": "p2", "title": "Supervisor: look at the value", "after": ["c2"], "type": "review", "editable": True,
                   "instruction": "Patram could not read a value the same way twice, or it is altered, covered or on the wrong paper. "
                                  "Compare the marked value with the page, correct it, and approve or reject.",
                   "when": on([{"block": "c1", "field": "sure", "op": "not_equals", "value": "yes"},
                               {"block": "c2", "field": "agree", "op": "not_equals", "value": "no"}])})
    return {"id": "dispatch1", "name": "Truck dispatch check (invoice, e-way bill, lorry receipt)", "blocks": blocks, "version": 2,
            "real": ["Check the e-way bill number and its status on the e-way bill portal",
                     "Correct Part B or extend the validity on the portal", "Compare the number plate of the truck with the papers",
                     "Give the driver the invoice and the e-way bill before leaving"]}


if __name__ == "__main__":
    w = workflow()
    (HERE / "workflow.json").write_text(json.dumps(w, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("workflow.json:", len(w["blocks"]), "blocks,", sum(len(b.get("rules", [])) for b in w["blocks"]), "rules")

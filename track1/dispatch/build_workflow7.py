"""Write workflow7.json: workflow6.json and one look more, at the pages behind the three papers.

workflow6.json reads pages 1 to 3. A paper of another truck on page 4 went unseen: 8 of 8 such trucks were let go (results/results_gate_runs.json, saved answers).
The new look asks what lies on pages 4 to 8. An invoice, e-way bill or lorry receipt there calls a person; a weighbridge slip, a gate pass or an empty sheet changes nothing.

A PDF with three pages has no page 4. The Playground then reads page 1 again, so the look finds the truck's own invoice: it is known by its number and changes nothing.
Nothing else is different: the twelve looks, their words and the rules of workflow6.json stay as they are.

Usage: python track1/dispatch/build_workflow7.py
"""
from __future__ import annotations

import json

import build_workflow6 as six

two = six.two
KIND = ("INVOICE: a tax invoice or bill with prices. EWAY: an e-way bill. LORRY: a lorry receipt, consignment note or goods receipt of a transporter. SLIP: a weighbridge slip, gate pass, packing list "
        "or another slip that only accompanies them. EMPTY: nothing is written there. OTHER: anything else. One word; for several pages the word of each page")
FIELDS = [("page_kind", "str", KIND), ("document_title", "str", "the words that name the kind of paper, such as its heading; not the name of a company"),
          ("invoice_number", "code", "Invoice No. or Party Bill No.; every character, with its slashes")]
LABEL = "No paper of another truck behind page 3"


def behind() -> str:
    """True if nothing behind page 3 has to be looked at. An answer that is missing counts as an empty sheet, unless the heading says something else."""
    kind, title = 'first(e13.page_kind, "EMPTY")', 'first(e13.document_title, "none")'
    other = f'has({kind}, "EWAY", "E-WAY", "LORRY") || has({title}, "way bill", "lorry", "consignment", "goods receipt", "bilty")'
    bill = f'has({kind}, "INVOICE") || has({title}, "invoice")'
    own = " || ".join(f'first(e13.invoice_number, "missing m") == first({b}.invoice_number, "missing {c}")' for b, c in (("e1", "a"), ("e4", "d"), ("e7", "g")))
    return f"not({other}) && (not({bill}) || {own})"


def workflow() -> dict:
    w = six.workflow() | {"id": "dispatch7", "name": "Truck dispatch check, with the pages behind the papers (7)"}
    at = {b["id"]: k for k, b in enumerate(w["blocks"])}
    look = {**w["blocks"][at["e12"]], "id": "e13", "title": "Pages behind the three papers", "pages": {"mode": "choose", "list": "4-8"},
            "fields": [{"key": k, "kind": t, "hint": h} for k, t, h in FIELDS]}
    w["blocks"].insert(at["e12"] + 1, look)
    blocks = {b["id"]: b for b in w["blocks"]}
    blocks["c0"]["after"] = [*blocks["c0"]["after"], "e13"]
    rules = blocks["c1"]["rules"]
    last = rules[-1]
    assert last["label"] == "Every value was read with certainty" and last["calc"].startswith("if(")
    last["calc"] = f"if(({behind()}) && ({last['calc'][3:].rsplit(', ', 2)[0]}), " + ", ".join(last["calc"].rsplit(", ", 2)[1:])
    rules.insert(-1, {**rules[0], "id": "r300", "calc": behind(), "label": LABEL})
    return w


if __name__ == "__main__":
    w = workflow()
    (two.HERE / "workflow7.json").write_text(json.dumps(w, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("workflow7.json:", sum(b["type"] == "extract" for b in w["blocks"]), "looks,", sum(len(b.get("rules", [])) for b in w["blocks"]), "rules")

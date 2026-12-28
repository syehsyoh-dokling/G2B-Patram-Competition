"""patram_alone.json: Patram decides by itself in the BharatGen Playground, for comparison with workflow6.json.

One file for each truck, as for our workflow. No rule of ours decides anything here. Patram is asked in two ways:
  word    GO, HOLD or PERSON, in one word
  values  it first copies the values that must agree, gets all rules in words, and then decides

Run once on 28 December 2026 with 75 trucks. The field for the one word stayed empty every time, so only the second way is scored.

  python track1/dispatch/build_patram_alone.py        writes patram_alone.json; import it in the Playground
  python track1/dispatch/score_playground.py --set layouts2 --alone  scores playground_layouts2_alone.csv against the outcomes written down before
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import baseline  # noqa: E402
import run_cases  # noqa: E402

VALUES = [("vehicle_on_eway_bill", "vehicle number on the e-way bill"), ("vehicle_on_lorry_receipt", "vehicle number on the lorry receipt"), ("invoice_number_on_invoice", ""), ("invoice_number_on_eway_bill", ""),
          ("invoice_number_on_lorry_receipt", ""), ("total_on_invoice", "the total with tax"), ("value_on_eway_bill", ""), ("packages_on_invoice", ""), ("packages_on_lorry_receipt", ""),
          ("bill_number_on_eway_bill", ""), ("bill_number_on_lorry_receipt", ""), ("seller_gstin_on_invoice", ""), ("seller_gstin_on_eway_bill", ""), ("valid_until", "last valid day of the e-way bill"), ("dispatch_date", "on the lorry receipt")]


def look(i: str, title: str, fields: list) -> dict:
    return {"id": i, "title": title, "after": ["d1"], "type": "extract", "doc": "d1", "pages": {"mode": "choose", "list": "1-3"},
            "fields": [{"key": k, "kind": "str", "hint": h} for k, h in fields], "tables": [], "when": None, "onError": {"mode": "stop", "retries": 5}}


def rule(n: int, block: str) -> dict:
    return {"id": f"r{n}", "field": "", "op": "equals", "value": "GO", "value2": "", "other": "", "severity": "flag", "calc": f"{block}.decision", "label": f"Patram says GO ({'in one word' if block == 'e1' else 'after copying the values'})"}


def flow() -> dict:
    doc = json.loads((HERE / "workflow6.json").read_text(encoding="utf-8"))["blocks"][0]
    end = baseline.RULES + "Compare the values one by one, character by character. GO: every rule holds and every value can be read. HOLD: two papers contradict each other or a rule is broken. PERSON: a value is covered, struck out, missing or not readable, or a paper is the wrong one. Answer GO, HOLD or PERSON."
    return {"id": "alone1", "name": "Patram alone: may this truck leave?", "version": 2, "real": [], "blocks": [
        doc, look("e1", "Patram decides in one word", [("decision", run_cases.DECIDE.replace("The image shows the three papers of one truck, side by side:", "The three pages are the papers of one truck:"))]), look("e2", "Patram copies the values, then decides", [*VALUES, ("decision", end)]),
        {"id": "c1", "title": "What Patram said", "after": ["e1", "e2"], "type": "check", "when": None, "rules": [rule(1, "e1"), rule(2, "e2")]}]}


if __name__ == "__main__":
    (HERE / "patram_alone.json").write_text(json.dumps(flow(), ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print("patram_alone.json")

"""Module "invoices" (Track 3): one GST invoice -> APPROVE, FLAG or REVIEW, and a status for every field.

Runs the measured pipeline of track3/ as it is: two reads, checks in code, targeted second looks, Patram's review.
Then Patram puts the result into words, and code checks the words (suite/invoice_note.py).
"""
from __future__ import annotations

import copy
import sys
import tempfile
from datetime import date
from pathlib import Path

from suite import invoice_note
from suite.common import NotInDemo, ROOT, paper_module, patram, patram_text, today

sys.path[:0] = [str(ROOT / "track3"), str(ROOT / "track1")]
import review  # noqa: E402
import run_trust  # noqa: E402

_generate = None


def note(outcome: str, findings: list[str]) -> dict:
    try:
        said, facts = invoice_note.note(patram_text(), outcome, findings)
        return {"text": said.text, "by": said.by, "facts": facts}
    except NotInDemo:  # the decision and the findings do not need the model
        facts = invoice_note.facts(outcome, findings)
        return {"text": " ".join(facts), "by": "engine", "facts": facts}


def work(pages: list) -> dict:
    global _generate
    _generate = _generate or patram()
    page, day, calls = pages[0], today(), []
    with tempfile.TemporaryDirectory() as tmp:
        part = Path(tmp) / "part.png"

        def ask(k: str, prompt: str, zoom=False) -> str:
            calls.append(k)
            if zoom:
                review.header_image(page, part, *((zoom, 3.0) if isinstance(zoom, tuple) else ()))
            return _generate(part if zoom else page, prompt, next((n for s, n in run_trust.TOKENS.items() if k.startswith(s)), 1536))

        a, b = (run_trust.parse(ask(k, run_trust.ref.extract_prompt(k))) for k in ("A", "B"))
        res = review.run(a, b, ask, day)
        if res["a"] is None or res["b"] is None:
            why = ["The page could not be read reliably."]
            return {"outcome": "REVIEW", "why": why, "fields": [], "calls": len(calls), "note": note("REVIEW", why)}
    return {**result(res, day), "calls": len(calls)}


def result(res: dict, day: date) -> dict:
    report, fields = review.final_report(res, day), review.judge(res, day)
    return {"outcome": report["decision"], "why": report["findings"], "note": note(report["decision"], report["findings"]), "read_again": sorted(res["changed"]), "read": res["a"],
            "fields": [{"key": n, "field": n, "value": f["value"], "status": f["status"], "why": f["why"], "doubt": f["status"] != "ACCEPT"} for n, f in fields.items()]}


def revise(old: dict, given: dict, _arrived) -> tuple[dict, list]:
    """A person compared every value with the page: their values count as both reads, and the rules decide again. An error on the invoice stays an error."""
    if not old.get("read") or set(given) != {f["key"] for f in old["fields"]}:
        raise ValueError("send every value of the invoice")
    page, changed = copy.deepcopy(old["read"]), []
    page.update(unreadable_fields=[], confident=True)
    for f in old["fields"]:
        k, text = f["key"], (given[f["key"]] or "").strip()
        number = k.startswith("line") or k in review.trust.NUMBERS
        new = review.trust.norm(k, text.replace(",", "") if number else text)
        if text and new is None:
            raise ValueError(f"{k.replace('_', ' ')}: this value cannot be used")
        if new != f["value"]:
            changed.append({"field": k, "from": f["value"], "to": new})
            review._set(page, k, new)
    res = {"a": page, "b": copy.deepcopy(page), "doubtful": {}, "marked": [], "objection": [], "agreed": True, "rounds": [True], "changed": {}}
    return {**result(res, today()), "by": "person"}, changed


def about(r: dict) -> dict:
    """For the archive: the values and the lines with their prices, and which of them were accepted."""
    x = r["result"] or {}
    read, ok = x.get("read") or {}, {f["key"]: f["value"] for f in x.get("fields", []) if "key" in f and f["status"] == "ACCEPT"}
    lines = [{**{k: ln.get(k) for k in ("description", "hsn", "quantity", "rate", "amount")}, "sure": f"line{n}.rate" in ok and f"line{n}.quantity" in ok} for n, ln in enumerate(read.get("line_items") or [], 1) if isinstance(ln, dict)]
    gstin, day = ok.get("supplier_gstin"), ok.get("invoice_date")
    return {"papers": ["Tax invoice"], "values": {"Tax invoice": {f["field"]: f["value"] for f in x.get("fields", []) if f["value"] is not None} | {k: read[k] for k in ("supplier_name", "buyer_name") if read.get(k)}},
            "supplier": {"gstin": gstin, "name": read.get("supplier_name") if gstin else None}, "invoice": ok.get("invoice_number"), "day": str(day or r["created"])[:10],
            "more": {"date": str(day)[:10] if day else None, "lines": lines, "outcome": r["decision"] or r["outcome"] or "NOT READ", "why": x.get("why", []), "note": (x.get("note") or {}).get("text", ""), "decided": r["note"]}}


app = paper_module("invoices", "GST invoice check", work, {"APPROVE": "may be paid", "REJECT": "must not be paid"}, pages_needed=1, revise=revise, about=about)
__all__ = ["app", "NotInDemo"]

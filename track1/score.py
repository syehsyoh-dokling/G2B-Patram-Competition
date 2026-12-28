"""Score Track 1 results against the gold cases.

Results can come from the Playground (export or a sheet you fill by hand) or from
run_reference.py. Accepted formats:
  CSV  with columns case_id, decision, failed_rules (";"-separated), and optionally
       fields_json (the Extract output as JSON text)
  JSONL with keys case_id, decision, failed_rules, and optionally fields

Decisions: APPROVE, FLAG, REVIEW. Anything else counts as a wrong decision.

Metrics
  decision accuracy      share of cases with the right decision
  silent approvals       cases approved although they should be flagged or reviewed (the costly error)
  wrong flags            clean invoices that were flagged or sent to review
  rule match (FLAG)      of the cases that should be flagged, share where the failed rules match exactly
  field accuracy         if fields were given: share of gold fields read correctly (numbers within 0.5)

Usage: python track1/score.py results.csv [--cases track1/cases/cases.jsonl] [--out score.json]
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCALARS = ["document_title", "invoice_number", "invoice_date", "supplier_gstin", "buyer_gstin", "place_of_supply_state_code",
           "gst_rate_percent", "taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total"]


def load_results(path: Path) -> dict:
    out = {}
    if path.suffix.lower() == ".jsonl":
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                fr = r.get("failed_rules") or []
                out[r["case_id"]] = {"decision": str(r.get("decision", "")).strip().upper(),
                                     "failed_rules": fr if isinstance(fr, list) else str(fr).split(";"),
                                     "fields": r.get("fields")}
    else:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                fields = None
                if r.get("fields_json"):
                    try:
                        fields = json.loads(r["fields_json"])
                    except json.JSONDecodeError:
                        fields = None
                out[r["case_id"].strip()] = {
                    "decision": (r.get("decision") or "").strip().upper(),
                    "failed_rules": [x.strip() for x in (r.get("failed_rules") or "").split(";") if x.strip()],
                    "fields": fields}
    return out


def _same(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    try:
        return abs(float(str(a).replace(",", "")) - float(str(b).replace(",", ""))) <= 0.5
    except ValueError:
        return str(a).strip().upper() == str(b).strip().upper()


def field_hits(gold: dict, got: dict) -> tuple[int, int]:
    hit = tot = 0
    for k in SCALARS:
        tot += 1
        hit += _same(gold.get(k), got.get(k))
    gl, ol = gold.get("line_items") or [], got.get("line_items") or []
    for i, li in enumerate(gl):
        for k in ("quantity", "rate", "amount"):
            tot += 1
            hit += i < len(ol) and _same(li.get(k), (ol[i] or {}).get(k))
    return hit, tot


def score(cases: list[dict], results: dict) -> dict:
    n = len(cases)
    correct = silent = wrong_flag = missing = 0
    flag_total = flag_rules_ok = 0
    fh = ft = 0
    per_case = []
    for c in cases:
        r = results.get(c["case_id"])
        want = c["expected_decision"]
        got = r["decision"] if r else "MISSING"
        if not r:
            missing += 1
        ok = got == want
        correct += ok
        if got == "APPROVE" and want != "APPROVE":
            silent += 1
        if want == "APPROVE" and got in ("FLAG", "REVIEW"):
            wrong_flag += 1
        if want == "FLAG":
            flag_total += 1
            if r and sorted(r["failed_rules"]) == sorted(c["expected_failed_rules"]):
                flag_rules_ok += 1
        if r and r.get("fields"):
            h, t = field_hits(c["gold_fields"], r["fields"])
            fh, ft = fh + h, ft + t
        per_case.append({"case_id": c["case_id"], "expected": want, "got": got, "ok": ok,
                         "needs_batch": bool(c.get("needs_batch"))})
    single = [p for p in per_case if not p["needs_batch"]]
    return {
        "cases": n, "missing_results": missing,
        "decision_accuracy_single_page": (sum(p["ok"] for p in single) / len(single)) if single else None,
        "decision_accuracy": correct / n,
        "silent_approvals": silent, "silent_approval_rate": silent / n,
        "wrong_flags_on_clean": wrong_flag,
        "flag_rule_match": (flag_rules_ok / flag_total) if flag_total else None,
        "field_accuracy": (fh / ft) if ft else None,
        "per_case": per_case,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--cases", default=str(HERE / "cases" / "cases.jsonl"))
    ap.add_argument("--out")
    a = ap.parse_args()
    cases = [json.loads(x) for x in Path(a.cases).read_text(encoding="utf-8").splitlines() if x.strip()]
    s = score(cases, load_results(Path(a.results)))
    pct = lambda v: "n/a" if v is None else f"{100 * v:.1f}%"
    print(f"cases                 {s['cases']}  (missing results: {s['missing_results']})")
    print(f"decision accuracy     {pct(s['decision_accuracy'])}")
    print(f"  without duplicates  {pct(s['decision_accuracy_single_page'])}  (cases a page-by-page workflow can get right)")
    print(f"silent approvals      {s['silent_approvals']}  ({pct(s['silent_approval_rate'])})")
    print(f"wrong flags on clean  {s['wrong_flags_on_clean']}")
    print(f"rule match on FLAG    {pct(s['flag_rule_match'])}")
    print(f"field accuracy        {pct(s['field_accuracy'])}")
    wrong = [p for p in s["per_case"] if not p["ok"]]
    if wrong:
        print("wrong cases: " + ", ".join(f"{p['case_id']} ({p['expected']}->{p['got']})" for p in wrong))
    if a.out:
        Path(a.out).write_text(json.dumps(s, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

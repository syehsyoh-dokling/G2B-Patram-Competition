"""Turn the 50 simulations into impact numbers for the write-up ("Problem and impact").

Without results: what is at stake in the set (who approves, how many rupees each check protects).
With results (from the Playground or run_reference.py): how much of that a run actually protected,
counting a case only when the run gave the right decision.

Every figure is plain arithmetic on the synthetic invoices: no time savings or market sizes are invented.

Usage: python track1/impact_report.py [--results results.csv] [--out track1/IMPACT.md]
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def rs(x: float) -> str:
    return f"Rs {x:,.0f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(HERE / "cases" / "cases.jsonl"))
    ap.add_argument("--results")
    ap.add_argument("--out", default=str(HERE / "IMPACT.md"))
    a = ap.parse_args()
    cases = [json.loads(x) for x in Path(a.cases).read_text(encoding="utf-8").splitlines() if x.strip()]
    got = None
    if a.results:
        import score
        got = score.load_results(Path(a.results))

    def right(c):
        return got is None or (c["case_id"] in got and got[c["case_id"]]["decision"] == c["expected_decision"])

    by_person = defaultdict(lambda: {"n": 0, "approve": 0, "flag": 0, "review": 0, "risk": 0.0, "held": 0.0, "total": 0.0})
    by_risk = defaultdict(lambda: {"n": 0, "rs": 0.0})
    silent = []
    for c in cases:
        im, d = c["impact"], c["expected_decision"]
        b = by_person[im["approver"] + ", " + im["city"]]
        b["n"] += 1
        b[d.lower()] += 1
        b["total"] += im["invoice_total"]
        if right(c):
            b["risk"] += im["rupees_at_risk"]
            b["held"] += im["rupees_held_for_review"]
            for r in im["risks"]:
                by_risk[r.split(";")[0]]["n"] += 1
                by_risk[r.split(";")[0]]["rs"] += im["rupees_at_risk"] if len(im["risks"]) == 1 else 0
        elif got is not None and got.get(c["case_id"], {}).get("decision") == "APPROVE":
            silent.append(c)

    n = len(cases)
    counts = {k: sum(c["expected_decision"] == k for c in cases) for k in ("APPROVE", "FLAG", "REVIEW")}
    total_risk = sum(v["risk"] for v in by_person.values())
    total_held = sum(v["held"] for v in by_person.values())
    head = ("Expected impact if every decision is right" if got is None
            else f"Impact protected by this run ({sum(right(c) for c in cases)} of {n} decisions right)")
    L = [f"# Track 1 impact: GST invoice approval, {n} synthetic simulations", "",
         "## The problem", "",
         "Before a business pays a supplier, someone checks the GST tax invoice: the supplier's GSTIN, the line "
         "arithmetic, the tax split between CGST/SGST and IGST, the rate, the totals and the date. A mistake that "
         "slips through costs money twice: the overpayment itself, and input tax credit that can be blocked when the "
         "invoice is not valid. The people who do this check are usually not accountants with software: a shop owner, "
         "a site office, a school administrator, a housing-society treasurer. The supplier on the other side is often a "
         "small business waiting for payment.", "",
         f"The set has {n} invoices: {counts['APPROVE']} correct, {counts['FLAG']} with one or more errors, and "
         f"{counts['REVIEW']} that a person must look at (unreadable, altered, or not a tax invoice).", "",
         f"## {head}", "",
         f"- Rupees at risk caught before payment: **{rs(total_risk)}**",
         f"- Rupees held for a person to check instead of paid on a guess: **{rs(total_held)}**",
         f"- Correct invoices approved with no manual check: **{sum(right(c) for c in cases if c['expected_decision'] == 'APPROVE')} of {counts['APPROVE']}**", ""]
    if got is not None:
        L += [f"- Wrong or unreadable invoices approved anyway (silent errors): **{len(silent)}**"
              + ("" if not silent else " (" + ", ".join(c["case_id"] for c in silent) + ")"), ""]
    L += ["## Who is helped", "", "| Who approves the invoice | Invoices | Approve / Flag / Review | Rupees at risk caught | Held for review |",
          "|---|---|---|---|---|"]
    for who, v in sorted(by_person.items(), key=lambda kv: -kv[1]["risk"]):
        L.append(f"| {who} | {v['n']} | {v['approve']} / {v['flag']} / {v['review']} | {rs(v['risk'])} | {rs(v['held'])} |")
    L += ["", "## What each check prevents", "", "| Problem | Cases |", "|---|---|"]
    for r, v in sorted(by_risk.items(), key=lambda kv: -kv[1]["n"]):
        L.append(f"| {r} | {v['n']} |")
    L += ["", "All invoices, names and GSTINs are synthetic (every PAN part starts with ZZZ). Rupee figures are "
          "arithmetic on these invoices, not estimates of national savings. The rules on input tax credit and "
          "GST slabs are summarised for illustration; check them against the current law before quoting them."]
    Path(a.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:16]))
    print(f"... written to {a.out}")


if __name__ == "__main__":
    main()

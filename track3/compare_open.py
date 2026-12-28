"""The open weights on our own GPU against the hosted API, on the same pages: Track 1 (10 trucks) and Track 3 (10 invoices). Saved answers, no model.

  python track3/compare_open.py       # Track 2: python track2/compare_open.py results/open_weights
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track3"), str(ROOT / "track1" / "dispatch")]
import run_cases  # noqa: E402
import run_trust  # noqa: E402
import trust  # noqa: E402

OPEN = ROOT / "results" / "open_weights" / "open"


def rows(path: Path) -> list:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def invoices() -> dict:
    ours = {r["case_id"]: r["raw"] for r in rows(OPEN / "track3" / "reads_fresh5.jsonl")}
    api = {r["case_id"]: r["raw"] for r in rows(ROOT / "results" / "final_v2" / "a" / "reads_fresh5.jsonl")}
    out = dict.fromkeys(("values", "differ", "wrong_open", "wrong_api"), 0)
    for c in rows(ROOT / "track3" / "fresh5" / "cases.jsonl"):
        if c["case_id"] in ours:
            gold = trust.flatten(c["gold_fields"])
            a, b = (trust.flatten(run_trust.parse(x[c["case_id"]]["A"])) for x in (ours, api))
            for k, v in gold.items():
                out["values"] += 1
                out["differ"] += a.get(k) != b.get(k)
                out["wrong_open"] += a.get(k) != v
                out["wrong_api"] += b.get(k) != v
    return out


def trucks() -> dict:
    here = ROOT / "track1" / "dispatch"
    ours, api = ({(r["case_id"], r["block"]): r for r in rows(f)} for f in (OPEN / "track1" / "reads_final.jsonl", here / "results" / "reads_final.jsonl"))
    flow = json.loads((here / "workflow.json").read_text(encoding="utf-8"))
    cases = [c for c in rows(here / "final" / "cases.jsonl") if (c["case_id"], "alone") in ours]
    decide = lambda c, r: run_cases.run_checks(flow, run_cases.case_values(c, flow, r, False))["outcome"]  # noqa: E731
    return {"answers": len(ours), "same_to_the_letter": sum(r["raw"].strip() == api[k]["raw"].strip() for k, r in ours.items()),
            "trucks": len(cases), "same_decision": sum(decide(c, ours) == decide(c, api) for c in cases)}


if __name__ == "__main__":
    print("Track 3, first reading of 10 invoices:", invoices())
    print("Track 1, 10 trucks:", trucks())

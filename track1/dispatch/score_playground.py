"""Score results of the Playground run against the outcomes written down before it.

playground_<set>.csv has one row per truck: case_id, decision, why (as the Playground shows them).
  "Passes every check" = GO, "Does not pass" = HOLD, "Marked for human review" = PERSON

Usage: python track1/dispatch/score_playground.py [--set test] [--version 5]
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = {"passes every check": "GO", "does not pass": "HOLD", "marked for human review": "PERSON", "go": "GO", "hold": "HOLD", "person": "PERSON"}  # the last three: what Patram itself wrote (--alone)


def score(expected: list[dict], got: dict) -> dict:
    rows = [(e, NAMES.get(got[e["case_id"]]["decision"].strip().lower(), "NOT RUN") if e["case_id"] in got else "NOT RUN") for e in expected]
    ran = [(e, g) for e, g in rows if g != "NOT RUN"]
    bad = [g for e, g in ran if e["expected"] != "GO"]
    good = [g for e, g in ran if e["expected"] == "GO"]
    return {"cases": len(rows), "ran": len(ran), "right": sum(e["expected"] == g for e, g in ran),
            "problem_cases": len(bad), "let_go": bad.count("GO"), "clean_cases": len(good), "clean_stopped": len(good) - good.count("GO"),
            "confusion": dict(Counter((e["expected"], g) for e, g in rows)),
            "wrong": [(e["case_id"], e["what"], e["expected"], g, got.get(e["case_id"], {}).get("why", "")) for e, g in rows if e["expected"] != g]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="test", choices=["dev", "test", "final", "three", "four", "five", "seven", "gaps", "pack", "layouts", "layouts2", "runs2"], help="runs2: its 16 trucks with a fourth page")
    ap.add_argument("--again", action="store_true", help="the second run, playground_<set>_2.csv")
    ap.add_argument("--version", type=int, help="a set that ran with several versions of the workflow: playground_<set>_v5.csv")
    ap.add_argument("--alone", action="store_true", help="Patram decides by itself, patram_alone.json: playground_<set>_alone.csv")
    a = ap.parse_args()
    tail = "_alone" if a.alone else f"_v{a.version}" if a.version else "_2" if a.again else ""
    with open(HERE / a.set / "expected.csv", encoding="utf-8", newline="") as fh:
        expected = list(csv.DictReader(fh))
    with open(HERE / f"playground_{a.set}{tail}.csv", encoding="utf-8", newline="") as fh:
        got = {r["case_id"]: r for r in csv.DictReader(fh)}
    s = score(expected, got)
    print(f"Playground, {a.set}{', Patram alone' if a.alone else f', workflow{a.version}.json' if a.version else ''}: {s['ran']} of {s['cases']} trucks run, right outcome {s['right']}/{s['ran']} = {s['right'] / max(1, s['ran']):.1%}")
    print(f"problem trucks let go {s['let_go']}/{s['problem_cases']}   clean trucks stopped {s['clean_stopped']}/{s['clean_cases']}")
    print("expected -> got:", ", ".join(f"{e}->{g} {n}" for (e, g), n in sorted(s["confusion"].items())))
    for w in s["wrong"]:
        print("  ", *w)


if __name__ == "__main__":
    main()

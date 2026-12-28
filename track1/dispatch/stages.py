"""What each step adds: the same saved answers, decided with more and more of the workflow. No key, no network.

  python track1/dispatch/stages.py                                  # the 126 new trucks
  python track1/dispatch/stages.py final test three four five       # the trucks it was built on
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_cases as E  # noqa: E402

FLOWS = {n: json.loads((HERE / f"{n}.json").read_text(encoding="utf-8")) for n in ("workflow", "workflow3", "workflow4")}


def stages(sets: list) -> dict:
    out = collections.defaultdict(collections.Counter)
    for s in sets:
        reads = {(r["case_id"], r["block"]): r for r in map(json.loads, open(HERE / "results" / f"reads_{s}.jsonl", encoding="utf-8"))}
        for case in map(json.loads, open(HERE / s / "cases.jsonl", encoding="utf-8")):
            said = re.search("GO|HOLD|PERSON", reads[case["case_id"], "alone"]["raw"].upper())
            two = E.case_values(case, FLOWS["workflow"], reads, False)
            one = dict(two)
            for k in one:
                if k[:2] in ("e4", "e5", "e6"):  # the second look repeats the first
                    one[k] = False if k.endswith("altered") else one[f"e{int(k[1]) - 3}{k[2:]}"]
            got = {"Patram alone": said[0] if said else "PERSON",
                   "one look + rules": E.run_checks(FLOWS["workflow"], one)["outcome"],
                   "two looks": E.run_checks(FLOWS["workflow"], two)["outcome"],
                   "three looks": E.run_checks(FLOWS["workflow3"], E.case_values(case, FLOWS["workflow3"], reads, False))["outcome"],
                   "three looks + codes": E.run_checks(FLOWS["workflow4"], E.case_values(case, FLOWS["workflow4"], reads, False))["outcome"]}
            for k, o in got.items():
                clean = case["expected"] == "GO"
                out[k].update(n=1, right=o == case["expected"], clean=clean, stopped=clean and o != "GO", problem=not clean, let_go=not clean and o == "GO")
    return out


if __name__ == "__main__":
    for name, t in stages(sys.argv[1:] or ["six"]).items():
        print(f"{name:20} right {t['right']}/{t['n']} = {t['right'] / t['n']:6.1%}   problem trucks let go {t['let_go']}/{t['problem']}   clean trucks stopped {t['stopped']}/{t['clean']}")

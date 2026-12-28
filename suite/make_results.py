"""The data of the page "Accuracy Results": every simulation, Patram alone beside Patram with G2B.

  python suite/make_results.py        # writes suite/static/simulations.json from the saved answers; no key, no model

The trucks are scored here, one by one, from the saved answers (suite/playground_test.py). The other tests are listed with their counts and with
the command that works them out again; tests/test_results.py checks that the same counts stand in the README files.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "suite"), str(ROOT)]
import playground_test as trucks  # noqa: E402

T1, T2, T3, T4 = "Trucks", "Documents", "Invoices", "Shop bills"
WHOLE = "Whole way"
# group, test, number of cases, Patram alone, with G2B, how to repeat it, remark
RIGHT = [
    (T1, "Trucks, one layout, through the API", 126, 85, 126, "track1/dispatch/evaluate.py", "Patram alone: the best of three ways of asking"),
    (T1, "Trucks in layouts never seen before", 60, 36, 53, "track1/dispatch/evaluate.py", "All seven misses went to a person"),
    (T1, "Trucks with box names never seen before, at the gate of G2B", 72, 34, 68, "track1/dispatch/evaluate.py", "The Playground workflow alone: 52. Read once"),
    (T1, "Trucks with one value covered or struck out", 48, 3, 48, "track1/dispatch/evaluate.py", ""),
    (T3, "Correct invoices approved without a person", 188, 14, 176, "track3/evaluate.py", "The newest eight sets"),
    (T3, "Correct public invoices approved without a person", 120, 83, 114, "track3/evaluate.py", "Somebody else's invoices, also synthetic"),
    (T4, "Questions about the books", 65, 16, 62, "track4/run_track4.py", ""),
    (T2, "Numbers out of tables", 26, 21, 26, "track2/evaluate.py", ""),
    (T2, "Does the invoice keep to its contract and memos?", 42, 7, 36, "suite/measure_archive.py --split final --from-cache", "5 of the 6 others were left to a person"),
    (WHOLE, "Purchases with the troubles the organisers name", 40, 21, 38, "suite/whole_test.py --log", "Patram alone said no to all 40, so its 21 are the bad ones. After a repair the other 2 were paid too"),
]
HARM = [
    (T1, "Problem trucks let go, one layout", 78, 7, 0, "track1/dispatch/evaluate.py", "Patram alone: the best of three ways of asking"),
    (T1, "Problem trucks let go, layouts never seen before", 36, 1, 0, "track1/dispatch/evaluate.py", "The best of three ways of asking. Another way let 12 go"),
    (T1, "Problem trucks let go, box names never seen before", 48, 17, 0, "track1/dispatch/evaluate.py", "At the gate of G2B, read once"),
    (T1, "Trucks let go although a value was covered or struck out", 48, 45, 0, "track1/dispatch/evaluate.py", ""),
    (T3, "Wrong or damaged invoices approved", 212, 18, 2, "track3/evaluate.py", "The newest eight sets"),
    (T3, "Invoice values accepted although wrong", 24276, 1009, 12, "track3/evaluate.py", "All 18 sets, 1,060 invoices"),
    (T4, "Bills with a wrong value taken as sure", 288, 87, 7, "track4/run_track4.py --version 5 --own", ""),
    (T4, "The same, the 60 newest Hindi bills", 60, 35, 4, "track4/run_track4.py --version 6", ""),
    (T2, "Questions over 29 documents with a wrong answer shown", 100, 21, 6, "track2/evaluate.py", "Patram alone here: its text of the pages, without our checks"),
]
# test, cases, as they should, what the others were, how to repeat it
ONLY = [
    (T1, "48 new trucks drawn to be hard, sent to G2B", 48, 40, "1 of 24 problem trucks let go, 6 of 24 good ones stopped: the same digit up to five times in a row, or a page too many", "suite/playground_test.py --log"),
    (T1, "504 trucks at the gate of G2B", 504, 497, "0 of 312 problem trucks let go, 3 of 192 good ones stopped. An older version had read them once", "track1/dispatch/gate_test.py --set big"),
    (WHOLE, "Trucks from the gate to the payment, three runs", 120, 120, "0 of 54 problem purchases paid; a program played the person", "suite/flow_test.py --log third"),
    (WHOLE, "Transport of the last 40 trucks: paid or not paid as it should", 40, 40, "18 due and paid, 22 not due and not paid", "suite/flow_test.py --log third"),
    (WHOLE, "Cases for showing the application", 93, 90, "The 3 others ended safely. These cases were corrected while they were built", "suite/scenarios/play.py"),
    (T2, "Hard questions to documents, newest set", 66, 54, "1 wrong answer shown, 11 without an answer", "track2/evaluate.py"),
    (T2, "Questions about 40 purchases in the archive", 18, 16, "1 not found, 1 error in Gujarati, since repaired", "suite/whole_test.py --log"),
    (T2, "Questions in Gujarati, Tamil, Bengali, Telugu and Kannada", 20, 20, "New questions after a repair. Before it: 7 of 12 right, 1 wrong answer shown", "suite/languages_test.py"),
    ("Gate camera", "Trucks photographed and their number read", 18, 18, "Drawn films from one camera angle", "suite/measure_cctv.py"),
]


def build() -> dict:
    row = lambda g, name, n, a, b, run, note: {"group": g, "name": name, "n": n, "alone": a, "g2b": b, "run": "python " + run, "note": note}  # noqa: E731
    list_, right, harm = trucks.score(), [row(*x) for x in RIGHT], [row(*x) for x in HARM]
    three = [r for r in list_ if r["alone"] and r["g2b"]]
    if three:
        a, b = trucks.count(three, "alone"), trucks.count(three, "g2b")
        about = f"{len(three)} trucks: every set of the Playground, the same PDF files. Most were seen while the program was built"
        right.insert(0, row(T1, "The trucks of the Playground, sent to G2B", a["n"], a["right"], b["right"], "suite/playground_test.py --log", about))
        harm.insert(0, row(T1, "Problem trucks of the Playground let go", a["bad"], a["let_go"], b["let_go"], "suite/playground_test.py --log", about))
    return {"sets": {k: v[1] for k, v in trucks.SETS.items()}, "trucks": list_, "right": right, "harm": harm,
            "only": [{"group": g, "name": n, "n": k, "g2b": b, "note": w, "run": "python " + r} for g, n, k, b, w, r in ONLY]}


if __name__ == "__main__":
    x = build()
    (ROOT / "suite" / "static" / "simulations.json").write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(len(x["trucks"]), "trucks,", len(x["right"]) + len(x["harm"]) + len(x["only"]), "tests")

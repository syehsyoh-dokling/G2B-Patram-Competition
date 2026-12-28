"""The gate of the application as it is now (any_layout.py: workflow6.json and one step more), through the API, on two sets of trucks.

layouts3: 72 new trucks (make_layouts3.py), half of the papers in a layout that no version has seen. Drawn and frozen before anything was read. The first reading
is results_gate_layouts3_first.json; after it other_name() learned to look for the invoice number.

layouts4: 72 more, with other words on that layout, for the repaired gate. Read once.
layouts5: 72 more with a third choice of words, after other_name() had learned to look for ten values instead of three. Read once.

runs: 48 trucks for the repairs of 28 December (make_runs.py): numbers with a digit several times in a row, and a fourth page behind the papers. Read once.

big: the 504 trucks of big_test.py, 312 of them with a problem. These trucks were drawn and read once before, by the older reader of the gate (two looks + third.py: 492 right). workflow6.json was built on other trucks, and no
rule was changed after seeing these. So it is a test on trucks that did not shape the program, but not the first use of them. FROZEN_gate_big.txt holds the hashes from before.

  python track1/dispatch/big_test.py --make <folder>             draw the pages (about 0.3 GB, the same every time; not in the repository)
  python track1/dispatch/gate_test.py --set big --ask <folder>   read them with the hosted Patram; can be stopped and started again
  python track1/dispatch/gate_test.py --set layouts3 --ask       the same for the new layouts; their pages are in the repository
  python track1/dispatch/gate_test.py --set big                  score the saved answers in results/workflow6/, no key
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import any_layout  # noqa: E402
import playground  # noqa: E402
import run_cases as engine  # noqa: E402
import third  # noqa: E402

SET = "big"
FROZEN = ("workflow6.json", "any_layout.py", "third.py", "realform.py", "playground.py", "run_cases.py")


def reads_file() -> Path:
    return HERE / "results" / "workflow6" / f"reads_{'gate_' if SET != 'big' else ''}{SET}.jsonl"


def load() -> tuple[list, dict]:
    cases = [json.loads(x) for x in (HERE / SET / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    rows = map(json.loads, reads_file().read_text(encoding="utf-8").splitlines()) if reads_file().exists() else ()
    return cases, {(r["case_id"], r["block"]): r["raw"] for r in rows}


def looks(case: str, reads: dict) -> dict:
    return any_layout.look_values({b["id"]: reads[(case, b["id"])] for b in any_layout.BLOCKS})


def ask(folder: Path, per_minute: int) -> None:
    from patram_orch.reader import PatramOpenAI

    f = HERE / f"FROZEN_gate_{SET}.txt"
    if not f.exists():
        f.write_text("".join(f"{hashlib.sha256((HERE / n).read_bytes()).hexdigest()}  {n}\n" for n in (*FROZEN, f"{SET}/cases.jsonl")), encoding="utf-8", newline="\n")
    cases, reads = load()
    model, lock, turn = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto"), threading.Lock(), [0.0]

    def look(c: dict, block: str, page: str, question: str, size: int = 1) -> str:
        """block: "e1".."e12" for a look at the whole page, "e1.packages.1" for a value asked for alone."""
        if (c["case_id"], block) in reads:
            return reads[(c["case_id"], block)]
        src = folder / c["files"][page if page == "behind" else engine.DOCS[page]]
        if size > 1:
            src = third.larger(src, Path(tempfile.gettempdir()) / "g2b_large" / SET / src.name)
        with lock:
            at = max(time.time(), turn[0])
            turn[0] = at + 60 / per_minute
        time.sleep(max(0.0, at - time.time()))
        raw = model._chat(str(src), question, False, max_tokens=12 if page == "behind" else any_layout.room(block.split(".")[1]) if "." in block else 500)
        with lock:
            reads[(c["case_id"], block)] = raw
            fh.write(json.dumps({"case_id": c["case_id"], "block": block, "raw": raw}, ensure_ascii=False) + "\n")
            fh.flush()
        return raw

    def truck(c: dict) -> None:
        if "behind" in c["files"]:
            look(c, "behind.2", "behind", any_layout.WHICH)
        for b in any_layout.BLOCKS:
            look(c, b["id"], b["pages"]["list"], playground.question(b))
        any_layout.decide(looks(c["case_id"], reads), lambda b, key, n: look(c, f"{b}.{key}.{n}", b[1], any_layout.ask_for(b, key, n), n))

    reads_file().parent.mkdir(exist_ok=True)
    with open(reads_file(), "a", encoding="utf-8", newline="\n") as fh, ThreadPoolExecutor(14) as ex:
        for k, _ in enumerate(ex.map(truck, cases), 1):
            if k % 21 == 0:
                print(k, "trucks read", time.strftime("%H:%M"), flush=True)


def score() -> None:
    cases, reads = load()
    cases = [c for c in cases if all((c["case_id"], b["id"]) in reads for b in any_layout.BLOCKS)]
    before, after, extra, wrong = {}, {}, 0, []
    for c in cases:
        i = c["case_id"]
        v = looks(i, reads)
        try:
            _, r, asked = any_layout.decide(v, lambda b, key, n: reads[(i, f"{b}.{key}.{n}")])
        except KeyError:  # stopped in the middle of this truck
            continue
        if "behind" in c["files"]:
            r = any_layout.behind(r, [{"page": 4, "kind": any_layout.which(reads[(i, "behind.2")])}])
        before[i] = playground.run_checks(any_layout.FLOW, v)["outcome"]
        after[i], extra = r["outcome"], extra + sum(map(len, asked.values()))
        if r["outcome"] != c["expected"]:
            wrong.append({"case_id": i, "what": c["what"], "scans": c["scans"], "expected": c["expected"], "got": r["outcome"], "why": (r["failed"] + r["flagged"])[:3]})
    cases = [c for c in cases if c["case_id"] in after]
    summary = {"workflow6": engine.table("workflow6.json, as in the Playground", before, cases), "gate": engine.table("The gate of the application", after, cases)}
    print(f"values asked for alone: {extra} for {len(cases)} trucks, besides {len(any_layout.BLOCKS)} looks each")
    print(Counter((w["expected"], w["got"]) for w in wrong))
    for w in wrong:
        print("  ", *w.values())
    (HERE / "results" / f"results_gate_{SET}.json").write_text(json.dumps({"summary": summary, "asked_alone": extra, "wrong": wrong}, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", choices=("big", "runs", "runs2", "layouts3", "layouts4", "layouts5"), default="big")
    ap.add_argument("--ask", nargs="?", const="")
    ap.add_argument("--per-minute", type=int, default=88)
    a = ap.parse_args()
    SET = a.set
    if a.ask is not None:
        ask(Path(a.ask or HERE / SET), a.per_minute)
    score()

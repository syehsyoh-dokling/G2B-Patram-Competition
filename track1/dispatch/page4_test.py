"""workflow7.json through the API: only its new look is asked, at page 4 or, where there is none, at page 1 as the Playground does. The twelve other looks are the saved ones of workflow6.json.

  python track1/dispatch/page4_test.py --ask     ask what is not saved yet (needs a key)
  python track1/dispatch/page4_test.py           score the saved answers, no key
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import any_layout  # noqa: E402
import playground  # noqa: E402
import run_cases as engine  # noqa: E402

FLOW = json.loads((HERE / "workflow7.json").read_text(encoding="utf-8"))
OLD = json.loads((HERE / "workflow6.json").read_text(encoding="utf-8"))
LOOK = next(b for b in FLOW["blocks"] if b["id"] == "e13")
SAVED = HERE / "results" / "workflow7" / "reads_page4.jsonl"
SETS = {"runs": "reads_gate_runs.jsonl", "layouts2": "reads_layouts2.jsonl", "pack": "reads_pack.jsonl"}


def lines(p: Path) -> list:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def new_values(raw: str) -> dict:
    d = engine.parse(raw)
    return {f"e13.{f['key']}": playground.value(d.get(f["key"]), f["kind"]) for f in LOOK["fields"]}


def main() -> None:
    reads = {r["case_id"]: r["raw"] for r in lines(SAVED)}
    if "--ask" in sys.argv:
        from patram_orch.reader import PatramOpenAI
        model = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto")
        jobs = [(s, c) for s in SETS for c in lines(HERE / s / "cases.jsonl") if c["case_id"] not in reads]
        SAVED.parent.mkdir(exist_ok=True)
        with open(SAVED, "a", encoding="utf-8", newline="\n") as fh, ThreadPoolExecutor(6) as ex:
            for (_, c), raw in zip(jobs, ex.map(lambda j: model._chat(str(HERE / j[0] / (j[1]["files"].get("behind") or j[1]["files"]["invoice"])), playground.question(LOOK), False, max_tokens=300), jobs)):
                reads[c["case_id"]] = raw
                fh.write(json.dumps({"case_id": c["case_id"], "raw": raw}, ensure_ascii=False) + "\n")
                fh.flush()
    for s, file in SETS.items():
        looks: dict = {}
        for r in lines(HERE / "results" / "workflow6" / file):
            looks.setdefault(r["case_id"], {})[r["block"]] = r["raw"]
        cases, before, after = [], {}, {}
        for c in lines(HERE / s / "cases.jsonl"):
            i = c["case_id"]
            if i not in reads or any(b["id"] not in looks.get(i, {}) for b in any_layout.BLOCKS):
                continue
            v = any_layout.look_values({b["id"]: looks[i][b["id"]] for b in any_layout.BLOCKS})
            cases.append(c)
            before[i] = playground.run_checks(OLD, v)["outcome"]
            after[i] = playground.run_checks(FLOW, v | new_values(reads[i]))["outcome"]
        print(s)
        engine.table("  workflow6.json", before, cases)
        engine.table("  workflow7.json", after, cases)
        for c in cases:
            i = c["case_id"]
            if before[i] != after[i] or "behind" in c["files"]:
                print("   ", i, c["what"], "| expected", c["expected"], "|", before[i], "->", after[i], "|", list(new_values(reads[i]).values()))


if __name__ == "__main__":
    main()

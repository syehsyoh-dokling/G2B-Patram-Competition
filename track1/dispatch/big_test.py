"""The large test of the gate: 504 new trucks, 312 of them with a problem, read with the third look (third.py).

42 trucks are too few to say much: with no problem truck let go out of n, the true rate can still be about 3/n. So this set holds more than 300.
It follows the plan of `test` and `final` twelve times, with new values, from a seed that was not used before.

  python track1/dispatch/big_test.py --make <folder>             draw the pages (about 0.3 GB, the same every time; not in the repository)
  python track1/dispatch/big_test.py --ask <folder>              read them with the hosted Patram; can be stopped and started again
  python track1/dispatch/big_test.py                             score the saved answers in results/reads_big.jsonl, no key
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import run_cases as engine  # noqa: E402
import third  # noqa: E402

SEED, ROUNDS = 90417, 12
CASES, READS = HERE / "big" / "cases.jsonl", HERE / "results" / "reads_big.jsonl"
FLOW = json.loads((HERE / "workflow.json").read_text(encoding="utf-8"))
BLOCKS = {b["id"]: b for b in FLOW["blocks"] if b["type"] == "extract"}
PER_MINUTE = 85


def make(folder: Path) -> None:
    import make_cases as m
    import numpy as np

    folder.mkdir(parents=True, exist_ok=True)
    rng, nprng, rows = random.Random(SEED), np.random.default_rng(SEED), []

    def draw(n: int, spec: tuple) -> dict:
        outcome, what, scans, hand = spec
        c = m.build(spec, rng)
        c["info"]["supply"] = True
        pages = {"invoice": m.draw_invoice(c, rng), "eway_bill": m.draw_bill(c, rng), "lorry_receipt": m.draw_receipt(c, rng, hand)}
        m.damage(pages, c, what, rng)
        files = {}
        for (doc, p), cond in zip(pages.items(), scans):
            files[doc] = f"big_{n:03d}_{doc}.jpg"
            m.scan(p.img, cond, rng, nprng).save(folder / files[doc], quality=88 if cond == "clean" else 62)
        return {"case_id": f"big_{n:03d}", "expected": outcome, "what": what or "clean papers", "scans": list(scans), "handwritten_receipt": hand, "files": files,
                "gold": {k: c[k] for k in ("invoice", "eway_bill", "lorry_receipt")}}

    for n, spec in enumerate(m.TEST * ROUNDS, 1):
        while len(rows) < n:
            state = rng.getstate(), nprng.bit_generator.state
            try:
                rows.append(draw(n, spec))
            except MemoryError:  # a busy computer: wait and draw the same truck again
                rng.setstate(state[0])
                nprng.bit_generator.state = state[1]
                time.sleep(5)
    CASES.parent.mkdir(exist_ok=True)
    CASES.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(len(rows), "trucks", dict(Counter(r["expected"] for r in rows)))


def load() -> tuple[list, dict]:
    cases = [json.loads(x) for x in CASES.read_text(encoding="utf-8").splitlines()]
    rows = map(json.loads, READS.read_text(encoding="utf-8").splitlines()) if READS.exists() else ()
    return cases, {(r["case_id"], r["block"]): r["raw"] for r in rows}


def values(case: str, reads: dict) -> dict:
    out = {}
    for b in BLOCKS:
        got = engine.parse(reads[(case, b)])
        out |= {f"{b}.{f['key']}": engine.clean(got.get(f["key"]), f["kind"]) for f in BLOCKS[b]["fields"]}
    return out


def ask(folder: Path) -> None:
    from patram_orch.reader import PatramOpenAI

    cases, reads = load()
    model, lock, turn = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto"), threading.Lock(), [0.0]

    def look(c: dict, block: str, question: str, size: int = 1) -> str:
        """block: "e1".."e6" for a look at the whole page, "e1.packages.1" for a value asked for alone."""
        if (c["case_id"], block) in reads:
            return reads[(c["case_id"], block)]
        page = folder / c["files"][engine.DOCS[BLOCKS[block[:2]]["pages"]["list"]]]
        if size == 2:
            page = third.larger(page, folder / "large" / page.name)
        with lock:
            at = max(time.time(), turn[0])
            turn[0] = at + 60 / PER_MINUTE
        time.sleep(max(0.0, at - time.time()))
        raw = model._chat(str(page), question, False, max_tokens=80 if "." in block else 500)
        with lock:
            reads[(c["case_id"], block)] = raw
            fh.write(json.dumps({"case_id": c["case_id"], "block": block, "raw": raw}, ensure_ascii=False) + "\n")
            fh.flush()
        return raw

    def truck(c: dict) -> None:
        for b in BLOCKS:
            look(c, b, engine.prompt(BLOCKS[b]))
        third.decide(values(c["case_id"], reads), FLOW, lambda b, key, n: look(c, f"{b}.{key}.{n}", third.question(key), n))

    READS.parent.mkdir(exist_ok=True)
    with open(READS, "a", encoding="utf-8", newline="\n") as fh, ThreadPoolExecutor(10) as ex:
        for k, _ in enumerate(ex.map(truck, cases), 1):
            if k % 42 == 0:
                print(k, "trucks read", flush=True)


def score() -> None:
    cases, reads = load()
    before, after, extra, wrong, kinds = {}, {}, 0, [], Counter()
    for c in cases:
        i = c["case_id"]
        v = values(i, reads)
        before[i] = engine.run_checks(FLOW, v)["outcome"]
        _, r, asked = third.decide(v, FLOW, lambda b, key, n: reads[(i, f"{b}.{key}.{n}")])
        after[i], extra = r["outcome"], extra + sum(map(len, asked.values()))
        kinds[(c["expected"], r["outcome"])] += 1
        if r["outcome"] != c["expected"]:
            wrong.append({"case_id": i, "what": c["what"], "scans": c["scans"], "expected": c["expected"], "got": r["outcome"], "why": (r["failed"] + r["flagged"])[:3]})
    summary = {"two_looks": engine.table("Two looks (Playground)", before, cases), "third_look": engine.table("With the third look", after, cases)}
    print(f"values asked for alone: {extra} for {len(cases)} trucks ({extra / len(cases):.2f} each, besides 6)")
    for (e, g), n in sorted(kinds.items()):
        print(f"  {e:6} -> {g:6} {n}")
    for w in wrong:
        print("  ", *w.values())
    (HERE / "results" / "results_big.json").write_text(json.dumps({"summary": summary, "asked_alone": extra, "wrong": wrong}, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--make", type=Path)
    ap.add_argument("--ask", type=Path)
    a = ap.parse_args()
    if a.make:
        make(a.make)
    elif a.ask:
        ask(a.ask)
    else:
        score()


if __name__ == "__main__":
    main()

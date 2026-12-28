"""One command that runs the evaluation and prints the results table.

  python run_eval.py --dataset synthetic_beams --data-dir data/synthetic_beams --reader hf
  python run_eval.py --dataset tatdqa --data-dir /kaggle/input/tatdqa --reader hf --limit 200
  python run_eval.py --dataset synthetic_beams --data-dir data/synthetic_beams --reader mock   # no GPU

Two systems are scored on the same items:
  baseline     Patram answers the question directly (no engine, no checks).
  orchestrator Patram reads, the orchestrator computes, checks, and may abstain.

Metrics (per system):
  coverage              answered / all
  accuracy_answered     correct / answered
  silent_error_rate     answered but wrong / all     <- the number Track 3 is about
  accuracy_all          correct / all
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

from patram_orch.datasets import LOADERS, Item
from patram_orch.graph import build, solve
from patram_orch.units import normalise_unit, to_quantity

SCALES = {"none", "thousand", "million", "billion", "percent", ""}


def numbers_close(pred: float, gold: float, rel: float) -> bool:
    return abs(pred - gold) <= max(rel * abs(gold), 0.01 if rel >= 1e-3 else 1e-9)


def is_correct(item: Item, value, text, unit, scale) -> bool:
    gold = item.answer
    if isinstance(gold, list) and len(gold) == 1:
        gold = gold[0]
    if isinstance(gold, (int, float)) or (isinstance(gold, str) and re.fullmatch(r"-?[\d,.]+", gold.strip())):
        g = float(str(gold).replace(",", ""))
        if value is None:
            return False
        v = float(value)
        if item.unit:  # engineering item: convert the prediction to the gold unit
            try:
                v = to_quantity(v, unit or item.unit).to(normalise_unit(item.unit)).magnitude
            except Exception:
                return False
        if item.scale not in ("none", "") and (scale or "none") != item.scale:
            return False
        return numbers_close(v, g, item.rel_tol)
    norm = lambda s: re.sub(r"\W+", " ", str(s)).strip().lower()
    got = text if text is not None else ("" if value is None else str(value))
    gold_list = gold if isinstance(gold, list) else [gold]
    return sorted(map(norm, gold_list)) == sorted(map(norm, [got]))


_NUM_UNIT = re.compile(r"(-?[\d,]*\.?\d+(?:[eE][-+]?\d+)?)\s*([A-Za-z%·*/^²³⁴0-9]*)")


def parse_direct(text: str):
    """First number in a free-text answer, with the unit right after it if any."""
    m = _NUM_UNIT.search(text or "")
    if not m:
        return None, None
    try:
        return float(m.group(1).replace(",", "")), (m.group(2) or None)
    except ValueError:
        return None, None


def make_reader(args, items):
    if args.reader == "mock":
        from patram_orch.reader import MockReader

        gold = {it.image: it.gold_read for it in items if it.gold_read}
        if not gold:
            raise SystemExit("the mock reader needs gold reads (synthetic_beams only)")
        return MockReader(gold, p_misread=args.mock_misread, p_unsure=args.mock_unsure, seed=args.seed)
    if args.reader == "hf":
        from patram_orch.reader import PatramHF

        return PatramHF(dtype=args.dtype)
    from patram_orch.reader import PatramOpenAI

    return PatramOpenAI(base_url=args.base_url)


def summarise(rows, key):
    n = len(rows)
    answered = [r for r in rows if r[key]["answered"]]
    correct = [r for r in answered if r[key]["correct"]]
    return {
        "n": n,
        "coverage": len(answered) / n if n else 0,
        "accuracy_answered": len(correct) / len(answered) if answered else 0,
        "silent_error_rate": (len(answered) - len(correct)) / n if n else 0,
        "accuracy_all": len(correct) / n if n else 0,
        "sec_per_item": sum(r[key]["sec"] for r in rows) / n if n else 0,
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # units such as kN·m must print on Windows too
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=sorted(LOADERS), required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--reader", choices=["mock", "hf", "vllm"], default="hf")
    ap.add_argument("--base-url", default="http://localhost:8000/v1")
    ap.add_argument("--dtype", default="float16", help="float16 on T4 (no bfloat16 support)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--mock-misread", type=float, default=0.15)
    ap.add_argument("--mock-unsure", type=float, default=0.05)
    ap.add_argument("--out", default="results")
    args = ap.parse_args()

    random.seed(args.seed)
    items = LOADERS[args.dataset](args.data_dir)
    if args.limit:
        items = items[: args.limit]
    reader = make_reader(args, items)
    app = build(reader)
    do_baseline = not args.no_baseline and args.reader != "mock"

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    with open(out_dir / f"{args.dataset}_{args.reader}.jsonl", "w", encoding="utf-8") as f:
        for i, it in enumerate(items, 1):
            t0 = time.time()
            res = solve(app, it.image, it.question)
            t1 = time.time()
            orch = {"answered": res.status == "ANSWERED", "sec": t1 - t0, "value": res.answer, "unit": res.unit,
                    "reason": res.reason}
            orch["correct"] = orch["answered"] and is_correct(it, res.answer, res.answer_text, res.unit, res.scale)
            row = {"id": it.id, "gold": it.answer, "gold_unit": it.unit, "orchestrator": orch, "report": res.report}
            if do_baseline:
                t2 = time.time()
                raw = reader.answer_direct(it.image, it.question)
                v, u = parse_direct(raw)
                row["baseline"] = {"answered": v is not None, "sec": time.time() - t2, "raw": raw, "value": v,
                                   "correct": v is not None and is_correct(it, v, None, u, it.scale)}
            rows.append(row)
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            print(f"[{i}/{len(items)}] {it.id}: {res.status}"
                  + ("" if not orch["answered"] else f" {res.answer:.6g} {res.unit or ''} "
                     f"({'ok' if orch['correct'] else 'WRONG'}, gold {it.answer})"), flush=True)

    systems = ["orchestrator"] + (["baseline"] if do_baseline else [])
    summary = {s: summarise(rows, s) for s in systems}
    if args.reader == "mock":
        summary["note"] = "MOCK reader: tests the pipeline only; these numbers say nothing about Patram."
    json.dump(summary, open(out_dir / f"{args.dataset}_{args.reader}_summary.json", "w", encoding="utf-8"), indent=2)

    print("\n" + "=" * 78)
    print(f"dataset={args.dataset} reader={args.reader} n={len(rows)}")
    print(f"{'system':<14}{'coverage':>10}{'acc(answered)':>15}{'silent_err':>12}{'acc(all)':>10}{'s/item':>9}")
    for s in systems:
        m = summary[s]
        print(f"{s:<14}{m['coverage']:>10.1%}{m['accuracy_answered']:>15.1%}{m['silent_error_rate']:>12.1%}"
              f"{m['accuracy_all']:>10.1%}{m['sec_per_item']:>9.2f}")
    if args.reader == "mock":
        print(summary["note"])


if __name__ == "__main__":
    main()

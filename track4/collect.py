"""Ask the hosted Patram for the answers run_track4.py scores, and save them (track4/answers/<set>.jsonl).

  python track4/collect.py --sets public_dev fresh            # pages used while writing the prompts
  python track4/collect.py --sets public fresh3               # test pages, after the freeze
  python track4/collect.py --sets fresh5 rates public3              # new test pages for the present version

Two pages at a time, about 30 calls a minute. Saved answers are never asked again. Only synthetic or CC BY 4.0
pages are sent. The seconds in the file are API seconds: they include the network and say nothing about a GPU of yours.
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor

import bills
import engine as E
import readers

SETS = {n: E.ROOT / "track3" / n for n in ("public_dev", "public", "fresh", "fresh3", "fresh5", "rates", "public3", "public2")} | {n: E.HERE / n for n in ("hindi_dev", "hindi", "hindi2", "hindi3", "own2", "rates5")}


def load(name: str) -> list[dict]:
    d = SETS[name]
    return [{**json.loads(x), "path": d / json.loads(x)["image"]}
            for x in (d / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", nargs="+", choices=list(SETS), required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--per-minute", type=float, default=30)
    ap.add_argument("--own", action="store_true", help="the shop has entered its own GSTIN: the buyer on the label")
    ap.add_argument("--max-calls", type=int, default=700)
    ap.add_argument("--at-once", type=int, default=2, help="pages read at the same time")
    ap.add_argument("--version", type=int, default=bills.VERSION)
    a = ap.parse_args()
    bills.VERSION = a.version
    for name in a.sets:
        r, waited = readers.hosted(E.HERE / "answers" / f"{name}.jsonl", a.per_minute), {}

        def one(c):
            if r.calls >= a.max_calls:
                return
            try:
                t, ask = time.time(), bills.ahead(r.page(c["path"]))
                bills.check_lines(ask, bills.read_bill(ask, E.CHECK_DATE, (c["gold_fields"].get("buyer_gstin") or "") if a.own else ""))
                waited[c["case_id"]] = {"seconds": round(time.time() - t, 2), "calls": round(sum(ask.sec.values()), 2), "questions": len(ask.sec)}
            except Exception as exc:  # one failed page must not stop the others
                print(name, c["case_id"], "FAILED", type(exc).__name__, flush=True)

        cases = load(name)[: a.limit or None]
        with ThreadPoolExecutor(a.at_once) as ex:
            for i, _ in enumerate(ex.map(one, cases), 1):
                if i % 10 == 0:
                    print(f"[{name}] {i}/{len(cases)} pages, {r.calls} new calls", flush=True)
        print(f"[{name}] done: {len(cases)} pages, {r.calls} new calls", flush=True)
        if len(waited) == len(cases) and r.calls >= 3 * len(cases):  # nothing came from saved answers
            (E.HERE / "results" / f"waited_{name}.json").write_text(json.dumps(waited, indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

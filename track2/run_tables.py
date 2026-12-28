"""Questions that need a calculation: Patram alone, the system without the table engine (K) and with it (L).

  python track2/run_tables.py --set dev
  python track2/run_tables.py --set test                # after the code was frozen
  python track2/run_tables.py --set test --from-cache   # score the saved answers again
  python track2/run_tables.py --set old --from-cache    # the 100 questions of the main test: L must not make them worse than K
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from run_track2 import BEST, DATA, SYSTEMS, load  # noqa: E402
from t2 import score  # noqa: E402
from t2.answer import Answerer  # noqa: E402
from t2.library import Library  # noqa: E402
from t2.model import Cache, Patram  # noqa: E402
from t2.table_engine import TableAnswerer  # noqa: E402

K = next(v for n, v in SYSTEMS.items() if n.startswith("K."))
WAYS = {"Patram alone (reads the text it made)": lambda lib: Answerer(lib, find=BEST, by="md+el"),
        "K. checks in code, no table engine": lambda lib: Answerer(lib, **K),
        "L. K + table engine": lambda lib: TableAnswerer(lib, **K)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", choices=["dev", "test", "final", "old", "olddev"], default="dev")
    ap.add_argument("--from-cache", action="store_true")
    ap.add_argument("--per-minute", type=int, default=80)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    old = a.set.startswith("old")
    split = {"old": "test", "olddev": "dev"}.get(a.set, a.set)
    docs, qs = load("test" if split == "final" else split)
    if not old:
        qs = [q for q in json.loads((DATA / "table_questions.json").read_text(encoding="utf-8")) if q["split"] == split]
    cache = Cache(DATA / "cache.jsonl")
    more = Cache(DATA / "cache_tables.jsonl")  # new answers go to their own file; the file of the main test stays as it is
    more.rows = {**cache.rows, **more.rows}
    lib = Library(docs, DATA / "pages", Patram(more, online=not a.from_cache, per_minute=a.per_minute), more, online=not a.from_cache)
    for q in qs:
        lib.search(lib.english(q), **BEST)  # builds the index once, before the threads start
    out = {}
    for name, make in WAYS.items():
        if old and name.startswith("Patram"):
            continue
        ask = make(lib)
        plans = [ask.plan(q) for q in qs]  # the search index is used by one thread only
        with ThreadPoolExecutor(5) as pool:
            got = list(pool.map(lambda x: ask(x[0], x[1]), zip(qs, plans)))
        rows = [score.mark(q, r["answer"], r["cited"]) | dict(result=r) for q, r in zip(qs, got)]
        out[name] = rows
        c = Counter("right" if r["ok"] else "wrong" if r["answer"] is not None else "none" for r in rows)
        yes = [r for r in rows if r["q"]["must"]]
        print(f"{name:40} right {c['right']}/{len(rows)} = {c['right'] / len(rows):.1%}   wrong answer shown {c['wrong']}   no answer {c['none']}"
              f"   right page {sum(r['cite_ok'] for r in yes if r['ok'])}/{sum(r['ok'] for r in yes)}", flush=True)
    names = list(out)
    if "L. K + table engine" in out:
        L = out["L. K + table engine"]
        used = [r for r in L if r["result"].get("engine")]
        print(f"answered by the table engine: {len(used)}, right {sum(r['ok'] for r in used)}; sentence written by Patram {sum(r['result']['by'] == 'patram' for r in used)}")
    if a.show:
        for i, q in enumerate(qs):
            rs = [out[n][i] for n in names]
            if old and rs[-1]["ok"] == rs[-2]["ok"]:
                continue
            print(f"\n{q['id']} {q['question']}   gold {q['must']}")
            for n, r in zip(names, rs):
                print(f"   {n[:2]} {'ok ' if r['ok'] else 'BAD'} {r['answer']}   {r['result'].get('engine') or ''} {'(' + str(r['result']['why'])[:110] + ')' if r['answer'] is None else ''}")
    save = HERE / "results" / f"tables_{a.set}.json"
    save.write_text(json.dumps({n: [dict(id=r["q"]["id"], ok=r["ok"], cite_ok=r["cite_ok"], answer=r["answer"], cited=r["cited"], engine=r["result"].get("engine"), why=r["result"]["why"])
                                    for r in rs] for n, rs in out.items()}, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

"""System M (t2/careful.py) against system L, which the application used before.

  python track2/run_careful.py --set fresh3 --from-cache    # new documents and questions about rules, fixed before the first run (fresh3/FROZEN.txt)
  python track2/run_careful.py --set fresh2 --from-cache    # the second and the first new set. Each was run once and then used for repairs:
  python track2/run_careful.py --set fresh --from-cache     # the one run with the code of that time is in results/careful/second and first
  python track2/run_careful.py --set seen --from-cache      # every earlier question; M was built on these, so they are no test
  python track2/run_careful.py --set transport              # the truck circulars, only where their pages are on the computer
  python track2/run_careful.py --set fresh4 --from-cache    # system R (t2/rules.py) against M: a fourth new set, run once after freezing
  python track2/run_careful.py --set fresh3 --rules --from-cache   # R against M on an earlier set; R was built on these, so they are no test
  python track2/run_careful.py --set fresh5 --from-cache    # system V (t2/second.py) against R: the fifth new set; also fresh6. Each was run once after freezing
  python track2/run_careful.py --set fresh4 --second --from-cache  # V against R on an earlier set; V was built on these, so they are no test

Without --from-cache it asks Patram for what is not saved yet. Writes results/careful/<set>.{md,jsonl}.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import run_hindi  # noqa: E402
import run_track2 as r2  # noqa: E402
from t2 import score  # noqa: E402
from t2.careful import CarefulAnswerer, CarefulShelfAnswerer  # noqa: E402
from t2.library import Library  # noqa: E402
from t2.model import Cache, Patram  # noqa: E402
from t2.rules import RulesAnswerer, RulesShelfAnswerer  # noqa: E402
from t2.second import SecondAnswerer, SecondShelfAnswerer  # noqa: E402
from t2.shelf import Shelf, ShelfAnswerer, pages_of  # noqa: E402
from t2.table_engine import TableAnswerer  # noqa: E402

OUT = HERE / "results" / "careful"
K = r2.SYSTEMS["K. J + Patram looks at the cited page"]


def cached(own: Path, *others: Path) -> Cache:
    """New answers go to `own`; the files of the earlier tests are only read."""
    c = Cache(own)
    for f in others:
        c.rows = {**Cache(f).rows, **c.rows}
    return c


def groups(which: str) -> dict[str, list[dict]]:
    if which.startswith("fresh"):
        qs = json.loads((HERE / which / "questions.json").read_text(encoding="utf-8"))
        return {which: qs}
    if which == "transport":
        qs = json.loads((HERE / "transport" / "questions.json").read_text(encoding="utf-8"))
        return {f"truck circulars, {s}": [q for q in qs if q["split"] == s] for s in ("dev", "test")}
    tables = json.loads((r2.DATA / "table_questions.json").read_text(encoding="utf-8"))
    main, dev = r2.load("test")[1], r2.load("dev")[1]
    return {"main test, English": [q for q in main if q["lang"] == "en"], "development, English": [q for q in dev if q["lang"] == "en"],
            "main test, Hindi": run_hindi.questions("old"), "40 Hindi wordings": run_hindi.questions("test"), "development, Hindi": run_hindi.questions("dev"),
            **{f"tables, {s}": [q for q in tables if q["split"] == s] for s in ("test", "final")}}


def libraries(which: str, online: bool, per_minute: int):
    """-> how to make a library, the two systems, the settings"""
    data = r2.DATA
    if which == "transport":
        f = HERE / "transport"
        c = cached(f / "cache_careful.jsonl", f / "cache.jsonl")
        docs, pages, kind, pair = pages_of(f), f / "pages", Shelf, (ShelfAnswerer, CarefulShelfAnswerer)
        system = {**K, "find": {**K["find"], "extra": ("translation",)}}
    elif which.startswith("fresh"):
        f = HERE / which
        c = cached(f / "cache.jsonl")
        docs, pages, kind, pair, system = json.loads((f / "docs.json").read_text(encoding="utf-8")), f / "pages", Shelf, (ShelfAnswerer, CarefulShelfAnswerer), {**K, "find": {**K["find"], "extra": ("translation",)}}
    else:
        c = cached(data / "cache_careful.jsonl", data / "cache.jsonl", data / "cache_tables.jsonl", data / "cache_hindi.jsonl")
        docs, pages, kind, pair, system = r2.load("test")[0], data / "pages", Library, (TableAnswerer, CarefulAnswerer), K
    m = Patram(c, online=online, per_minute=per_minute)
    return (lambda: kind(docs, pages, m, c, online=online)), pair, system


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", choices=["fresh6", "fresh5", "fresh4", "fresh3", "fresh2", "fresh", "seen", "transport"], default="fresh2")
    ap.add_argument("--from-cache", action="store_true")
    ap.add_argument("--rules", action="store_true", help="compare M and R instead of L and M (always so for fresh4)")
    ap.add_argument("--second", action="store_true", help="compare R and V (always so for fresh5 and fresh6)")
    ap.add_argument("--per-minute", type=int, default=90)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--show", action="store_true", help="print every question on which the systems differ, and what M gets wrong")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    make, pair, system = libraries(a.set, not a.from_cache, a.per_minute)
    done: dict[str, list] = {}
    a.rules = a.rules or a.set == "fresh4"
    names, tag = "LM", a.set
    if a.rules:
        names, pair, tag = "MR", (pair[1], RulesShelfAnswerer if pair[1] is CarefulShelfAnswerer else RulesAnswerer), a.set if a.set == "fresh4" else f"rules_{a.set}"
    a.second = a.second or a.set in ("fresh5", "fresh6")
    if a.second:
        shelf = pair[1] in (CarefulShelfAnswerer, RulesShelfAnswerer)
        a.rules, names, tag = True, "RV", a.set if a.set in ("fresh5", "fresh6") else f"second_{a.set}"
        pair = (RulesShelfAnswerer, SecondShelfAnswerer) if shelf else (RulesAnswerer, SecondAnswerer)
    old, new = names
    sets = groups(a.set)
    qs = [q for part in sets.values() for q in part]
    for name, kind in zip(names, pair):
        lib = make()
        r2.many(lambda x, lib=lib: lib.read(*x), [(k, p) for p in lib.pages for k in ("md+el", "html", "json")], a.workers + 3, "pages")
        r2.many(lambda p, lib=lib: lib.labels(p, "translation") if system["find"].get("extra") else "", lib.pages, a.workers + 3, "translations")
        s = kind(lib, **system)
        lib.index(**system["find"])
        if name != "L":
            s.hindi_index()
        one = [None] * len(qs)
        plans = one if hasattr(lib, "one") or name != "L" else [s.plan(q) for q in qs]  # a plain library is searched from one thread only
        if name != "L" and not hasattr(lib, "one"):
            plans = [s.plan(q) for q in qs]
        got = r2.many(lambda i, s=s, plans=plans: s(qs[i], plans[i]), list(range(len(qs))), a.workers, f"system {name}")
        done[name] = [score.mark(q, g["answer"], g["cited"]) | dict(got=g) for q, g in zip(qs, got)]
    rows, at = [], 0
    split = {f"{n}: {t}": f for n in sets for t, f in (("all", lambda q: True), ("English", lambda q: q["lang"] == "en"), ("Hindi", lambda q: q["lang"] == "hi"), ("rules and two pages", lambda q: q["type"] == "multi"),
                                                     ("not in the documents", lambda q: not q["must"]))} if a.set.startswith("fresh") else {n: None for n in sets}
    for n, part in sets.items():
        idx = range(at, at + len(part))
        at += len(part)
        for title, keep in ({k: v for k, v in split.items() if k.startswith(n)} if a.set.startswith("fresh") else {n: lambda q: True}).items():
            ii = [i for i in idx if keep(qs[i])]
            cell = lambda s: (sum(done[s][i]["ok"] for i in ii), sum(done[s][i]["answer"] is not None and not done[s][i]["ok"] for i in ii))  # noqa: B023,E731
            (lo, lw), (mo, mw) = cell(old), cell(new)
            rows.append([title, len(ii), lo, lw, mo, mw])
    text = f"### System {old} and system {new}, set `{a.set}`\n\n" + r2.md_table(["questions", "n", f"{old} right", f"{old} wrong answer shown", f"{new} right", f"{new} wrong answer shown"], rows)
    if a.set.startswith("fresh"):
        both = list(zip(done[old], done[new]))
        for k in ("all right", "silent errors"):
            diff = lambda s, k=k: score.rates([y for _, y in s])[k] - score.rates([x for x, _ in s])[k]  # noqa: E731
            lo, hi = score.bootstrap(both, diff, lambda r: r[0]["q"]["family"])
            text += f"\n{old} to {new}, {'right' if k == 'all right' else 'wrong answers shown'}: {100 * diff(both):+.0f} points (95% interval {100 * lo:+.0f} to {100 * hi:+.0f}, documents drawn again)\n"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{tag}.md").write_text(text, encoding="utf-8", newline="\n")
    with (OUT / f"{tag}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for i, q in enumerate(qs):
            f.write(json.dumps(dict(id=q["id"], question=q["question"], must=q["must"], pages=q["pages"],
                                    **{s: dict(answer=r[i]["answer"], cited=r[i]["cited"], ok=r[i]["ok"], why=r[i]["got"].get("why"), votes=r[i]["got"].get("votes"), **({"rule": r[i]["got"].get("rule"), "doubt": r[i]["got"].get("doubt"), **({"voices": r[i]["got"].get("voices")} if a.second else {})} if a.rules else {})) for s, r in done.items()}), ensure_ascii=False) + "\n")
    if a.show:
        for x, y in zip(done[old], done[new]):
            if x["answer"] != y["answer"] and x["ok"] != y["ok"] or not y["ok"]:
                print(f"{'ok ' if x['ok'] else 'BAD'}->{'ok ' if y['ok'] else 'BAD'} {y['q']['id']} {y['q']['question']} {y['q']['must']} | {x['answer']} -> {y['answer']} | {y['got'].get('rule') or y['got'].get('why')} {y['got'].get('votes') or ''}"[:420])
    print("\n" + text)


if __name__ == "__main__":
    main()

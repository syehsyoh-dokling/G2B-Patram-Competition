"""Hindi questions over English pages: the plain translation against the one with the engine for sounds (t2/hindi.py).

  python track2/run_hindi.py --split test --from-cache     # the saved answers, no model
  python track2/run_hindi.py --split dev                   # asks Patram for what is not saved yet
  python track2/run_hindi.py --split old --from-cache      # the 22 Hindi questions of the main test, whose mistakes started this work

The questions of `test` are 40 new Hindi wordings of English questions of the main test (data/hindi.json), so their answers and pages were fixed
before. Both ways use the same system (J: text, versions, small steps, checks); only the translation differs.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import run_track2 as r2  # noqa: E402
from t2 import hindi, reading, score  # noqa: E402
from t2.answer import Answerer  # noqa: E402
from t2.library import Library  # noqa: E402
from t2.model import Cache, Patram  # noqa: E402
from t2.words import words  # noqa: E402

SYSTEM = r2.SYSTEMS["J. I + checks in code"]


def questions(split: str) -> list[dict]:
    old = {q["id"]: q for s in ("dev", "test") for q in r2.load(s)[1]}
    if split == "old":
        return [q for q in old.values() if q["lang"] == "hi" and q["split"] == "test"]
    rows = json.loads((HERE / "data" / "hindi.json").read_text(encoding="utf-8"))
    return [{**old[r["base"]], **r, "lang": "hi", "base_question": old[r["base"]]["question"]} for r in rows if r["split"] == split]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=["dev", "test", "old"], default="test")
    ap.add_argument("--from-cache", action="store_true")
    ap.add_argument("--show", action="store_true", help="print every translation")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    docs, _ = r2.load("test")
    qs = questions(a.split)
    cache = Cache(HERE / "data" / "cache.jsonl")
    model = Patram(cache, online=not a.from_cache, per_minute=90)
    new = HERE / "data" / "cache_hindi.jsonl"  # the answers of this script are kept apart
    cache.rows |= Cache(new).rows
    cache.path = new
    lib = Library(docs, HERE / "data" / "pages", model, cache, online=not a.from_cache)
    vocabulary = {w for p in lib.pages for w in words(reading.plain("md+el", lib.read("md+el", p)))}
    ways = {"plain translation": lambda q: lib.english(q), "with the engine for sounds": lambda q: hindi.translate(model, q["question"], vocabulary, q["id"])}
    if a.split != "old":
        ways["the English question itself (upper limit)"] = lambda q: q["base_question"]
    rows, done = [], {}
    for name, way in ways.items():
        english = r2.many(way, qs, 8, name)
        asked = [{**q, "lang": "en", "question": e} for q, e in zip(qs, english)]
        s = Answerer(lib, **SYSTEM)
        lib.index(**SYSTEM["find"])
        plans = [s.plan(q) for q in asked]
        known = [(q, p[0][1]) for q, p in zip(asked, plans) if q["must"]]
        first = score.retrieval(known)
        got = r2.many(lambda i: s(asked[i], plans[i]), list(range(len(asked))), 8, "answers")
        marks = [score.mark(q, g["answer"], g["cited"]) for q, g in zip(asked, got)]
        done[name] = marks
        rate = score.rates(marks)
        rows.append([name, f"{100 * first['hit@1']:.0f}", f"{100 * first['recall@3']:.0f}", f"{sum(m['ok'] for m in marks)} of {len(marks)}",
                     sum(m["answer"] is not None and not m["ok"] for m in marks)])
        assert abs(rate["all right"] - sum(m["ok"] for m in marks) / len(marks)) < 1e-9
    text = f"### Hindi questions, set `{a.split}` ({len(qs)})\n\n" + r2.md_table(["way", "right page first (%)", "right page in the first 3 (%)", "right", "wrong answer shown"], rows)
    out = HERE / "results" / "hindi"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{a.split}.md").write_text(text, encoding="utf-8", newline="\n")
    with (out / f"{a.split}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for i, q in enumerate(qs):
            f.write(json.dumps(dict(id=q["id"], hindi=q["question"], must=q["must"], **{n: dict(english=m[i]["q"]["question"], answer=m[i]["answer"], ok=m[i]["ok"])
                                                                                       for n, m in done.items()}), ensure_ascii=False) + "\n")
    if a.show:
        for i, q in enumerate(qs):
            print(q["id"], q["question"], "|", q.get("base_question", ""), "| sounds:", hindi.loans(q["question"], vocabulary))
            for n, m in done.items():
                print("    ", "ok " if m[i]["ok"] else "BAD", m[i]["q"]["question"], "=>", m[i]["answer"])
    print("\n" + text)


if __name__ == "__main__":
    main()

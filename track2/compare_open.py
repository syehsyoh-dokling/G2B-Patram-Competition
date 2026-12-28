"""Score what the GPU run brought back for Track 2 (kaggle/track2_open_models.py): no model, seconds.

  python track2/compare_open.py results/kaggle_<date>/results
      open/track2/same.jsonl          the open weights against the hosted API, on the same questions
      track2/vectors.npz              finding pages with Param 2 Embedding against word search
      track2/translations.json        the Hindi questions translated by opus-mt-hi-en: finding pages, and answers with --answers (asks the hosted API)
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
from t2.answer import Answerer  # noqa: E402
from t2.library import Library, loads  # noqa: E402
from t2.model import Cache, Patram  # noqa: E402
from t2.words import numbers, words  # noqa: E402


def table_same(rows: list[dict]) -> str:
    out = []
    for kind, name in (("read", "pages read to Markdown"), ("answer", "answers from text")):
        sub = [r for r in rows if r["kind"] == kind]
        if not sub:
            continue
        if kind == "read":
            share = lambda f: sum(len(set(f(r["open"])) & set(f(r["hosted"]))) / max(1, len(set(f(r["open"])) | set(f(r["hosted"])))) for r in sub) / len(sub)
            what = f"{100 * share(words):.1f}% of the words and {100 * share(numbers):.1f}% of the numbers in common"
        else:
            say = lambda t: str((loads(t) or {}).get("answer")).strip().lower()
            what = f"{sum(say(r['open']) == say(r['hosted']) for r in sub)} of {len(sub)} answers the same"
        secs = sorted(r["seconds"] for r in sub)
        out.append([name, len(sub), sum(r["open"].strip() == r["hosted"].strip() for r in sub), what, f"{secs[len(secs) // 2]:.0f}"])
    return "### Open weights on the GPU against the hosted API\n\n" + r2.md_table(["task", "n", "same to the letter", "in content", "seconds (median, GPU)"], out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--answers", action="store_true", help="also answer the Hindi questions from the open translations")
    ap.add_argument("--from-cache", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    parts, f = [], a.folder / "open" / "track2" / "same.jsonl"
    if f.exists():
        parts.append(table_same([json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]))
    cache = Cache(r2.DATA / "cache.jsonl")
    new = r2.DATA / "cache_hindi.jsonl"
    cache.rows |= Cache(new).rows
    cache.path = new
    lib = Library(r2.load("test")[0], r2.DATA / "pages", Patram(cache, online=a.answers and not a.from_cache, per_minute=60), cache, online=False)
    sets = {"English, main test": [q for q in r2.load("test")[1] if q["lang"] == "en"], "Hindi, main test": run_hindi.questions("old"), "Hindi, 40 new": run_hindi.questions("test")}
    f, ways = a.folder / "track2" / "vectors.npz", {}
    if f.exists():
        import numpy as np

        z = np.load(f)
        near, at = z["questions"] @ z["pages"].T, {q: i for i, q in enumerate(z["question_ids"])}
        ways["Param 2 Embedding, question as typed"] = lambda q: [str(z["page_ids"][j]) for j in np.argsort(-near[at[q["id"]]])[:10]]
    ways["word search (BM25), Hindi translated by Patram"] = lambda q: lib.search(lib.english(q), **r2.BEST)
    f, mt = a.folder / "track2" / "translations.json", {}
    if f.exists():
        mt = json.loads(f.read_text(encoding="utf-8"))
        ways["word search (BM25), Hindi translated by opus-mt"] = lambda q: lib.search(mt[q["id"]], **r2.BEST) if q["lang"] == "hi" else None
    rows = []
    for name, way in ways.items():
        for s, qs in sets.items():
            res = [(q, way(q)) for q in qs if q["must"]]
            if any(r is None for _, r in res):
                continue
            m = score.retrieval(res)
            rows.append([name, s, len(res), r2.pct(m["hit@1"]), r2.pct(m["recall@3"]), f"{m['MRR']:.2f}"])
    parts.append("### Finding the page\n\n" + r2.md_table(["way", "questions", "n", "right page first (%)", "right page in the first 3 (%)", "MRR"], rows))
    if a.answers and mt:
        s, rows = Answerer(lib, **run_hindi.SYSTEM), []
        lib.index(**run_hindi.SYSTEM["find"])
        for name, qs in list(sets.items())[1:]:
            asked = [{**q, "lang": "en", "question": mt[q["id"]]} for q in qs]
            plans = [s.plan(q) for q in asked]
            got = r2.many(lambda i: s(asked[i], plans[i]), list(range(len(asked))), 8, name)
            marks = [score.mark(q, g["answer"], g["cited"]) for q, g in zip(asked, got)]
            rows.append([name, f"{sum(m['ok'] for m in marks)} of {len(marks)}", sum(m["answer"] is not None and not m["ok"] for m in marks)])
        parts.append("### Answers to Hindi questions translated by opus-mt\n\n" + r2.md_table(["questions", "right", "wrong answer shown"], rows))
    text = "\n".join(parts)
    (a.folder / "track2_open.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()

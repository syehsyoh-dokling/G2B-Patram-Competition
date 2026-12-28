"""The public benchmark (benchmark_vidore.py) with worn pages: the same 5 reports and 83 questions, but every page looks like a scan, a phone photo or a
picture forwarded in a messaging app. The wear is the function `wear` of our own test (corpus/make_corpus.py), unchanged, with one fixed seed for each page;
the three looks take turns. So nobody chose how bad the pages are after seeing a result.

  python track2/benchmark_worn.py --pages                # draws the worn pages (needs the files of benchmark_vidore.py --download)
  python track2/benchmark_worn.py --read                 # OCR and Patram read them, needs a key
  python track2/benchmark_worn.py --score --from-cache   # finding the page, and the answers, clean beside worn

Answers are scored by facts. facts_vidore.json holds for each question the short facts that its reference answer states; it was written from the reference
answers only and fixed (results/FROZEN_worn.txt) before any answer to these questions was made. `need` facts must be in the answer.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE / "corpus")]
import benchmark_vidore as B  # noqa: E402

ROOT = HERE / "benchmark" / "vidore_hr"
LOOKS = ("scan", "photo", "forward")
READS = {"classical OCR text": ("ocr", False), "Patram Markdown": ("md", False), "Patram Markdown + elements": ("md+el", True)}


def make_pages(docs) -> Path:
    import make_corpus as M
    from PIL import Image

    clean, out = B.draw_pages(ROOT, docs), ROOT / "pages_worn"
    out.mkdir(exist_ok=True)
    for i, p in enumerate(p for d in docs for p in d["pages"]):
        if not (out / f"{p}.jpg").exists():
            img = Image.open(clean / f"{p}.jpg").convert("RGB")
            M.W, M.H = img.size
            M.wear(img, LOOKS[i % 3], random.Random(f"worn {p}")).save(out / f"{p}.jpg", quality=88)
    return out


def library(docs, worn: bool, online: bool):
    from t2.library import Library
    from t2.model import Cache, Patram

    cache = Cache(ROOT / ("cache_worn.jsonl" if worn else "cache.jsonl"))
    if not worn:  # new answers on the clean pages go to a file of their own
        old, cache = cache, Cache(ROOT / "cache_facts.jsonl")
        cache.rows = {**old.rows, **cache.rows}
    return Library(docs, ROOT / ("pages_worn" if worn else "pages"), Patram(cache, online=online, per_minute=60), cache, online=online)


def said(fact: str, answer: str) -> bool:
    """A fact is a number, or words of which every one (as the beginning of a word; whole if shorter than 4 letters) must be in the answer; '|' separates ways to say it."""
    import re

    from t2.words import numbers, numbers_said
    low = re.sub(r"[-–—]", " ", answer.lower())
    for way in fact.split("|"):
        if re.fullmatch(r"[\d.,]+", way):
            if {way, *numbers(way)} & numbers_said(answer):
                return True
        elif all(re.search(rf"\b{w}\b" if len(w) < 4 else rf"\b{w}", low) for w in way.lower().split()):
            return True
    return False


def right(fact: dict, answer: str | None) -> bool:
    return answer is not None and sum(said(f, answer) for f in fact["facts"]) >= fact["need"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for x in ("pages", "read", "score", "from-cache"):
        ap.add_argument(f"--{x}", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from run_track2 import many, md_table
    from t2 import score
    from t2.answer import Answerer

    docs, qs = B.load(ROOT)
    if a.pages or a.read:
        print("worn pages in", make_pages(docs).name)
    if a.read:
        lib = library(docs, True, True)
        many(lambda p: lib.read("md+el", p), lib.pages, a.workers, "Patram Markdown + elements")
        many(lambda p: lib.read("ocr", p), lib.pages, 1, "classical OCR")
    if not a.score:
        return
    facts = json.loads((HERE / "facts_vidore.json").read_text(encoding="utf-8"))
    asked = [q for q in qs if q["id"] in facts]
    find_rows, ans_rows, saved = [], [], []
    marks: dict = {}
    for state in ("clean", "worn"):
        lib = library(docs, state == "worn", not a.from_cache)
        base = None
        for name, (how, title) in READS.items():
            find = dict(how=how, chunk="page", title=title)
            res = [(q, lib.search(q["question"], **find)) for q in qs]
            m = B.measures(res)
            lo, hi = score.bootstrap(res, lambda s: B.measures(s)["nDCG@10"], lambda r: r[0]["id"])
            base = base or res
            d = score.bootstrap(list(zip(base, res)), lambda s: B.measures([y for _, y in s])["nDCG@10"] - B.measures([x for x, _ in s])["nDCG@10"], lambda r: r[0][0]["id"])
            find_rows.append([state, name, f"{m['nDCG@10']:.3f} ({lo:.3f}-{hi:.3f})", "" if res is base else f"{d[0]:+.3f} to {d[1]:+.3f}", f"{100 * m['right page first']:.0f}%", f"{100 * m['a right page in the first 3']:.0f}%"])
            an = Answerer(lib, find=find, by=how)
            plans = [an.plan(q) for q in asked]
            got = many(lambda i, an=an, plans=plans: an(asked[i], plans[i]), list(range(len(asked))), a.workers, f"{state}, {name}")
            marks[state, name] = [right(facts[q["id"]], r["answer"]) for q, r in zip(asked, got)]
            ok, none = sum(marks[state, name]), sum(r["answer"] is None for r in got)
            pairs = list(zip(range(len(asked)), marks[state, "classical OCR text"], marks[state, name]))
            d = score.bootstrap(pairs, lambda s: sum(y - x for _, x, y in s) / len(s), lambda r: r[0])
            ans_rows.append([state, name, f"{ok} of {len(asked)} ({100 * ok / len(asked):.0f}%)", "" if how == "ocr" else f"{100 * d[0]:+.0f} to {100 * d[1]:+.0f}", len(asked) - ok - none, none])
            saved += [dict(pages=state, way=name, id=q["id"], question=q["question"], reference=q["answer"], answer=r["answer"], ok=o, cited=r["cited"]) for q, r, o in zip(asked, got, marks[state, name])]
    text = (f"## The public benchmark on clean and on worn pages\n\nFinding the page, {len(qs)} questions, {len(lib.pages)} pages:\n\n"
            + md_table(["pages", "read by", "nDCG@10 (95% interval)", "difference to OCR", "right page first", "right page in the first 3"], find_rows)
            + f"\nAnswers to {len(asked)} questions, scored by facts fixed beforehand:\n\n"
            + md_table(["pages", "read by", "right", "points against OCR (95% interval)", "wrong or incomplete", "no answer"], ans_rows))
    out = HERE / "results" / "vidore_hr"
    (out / "worn.md").write_text(text, encoding="utf-8", newline="\n")
    (out / "worn.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in saved), encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()

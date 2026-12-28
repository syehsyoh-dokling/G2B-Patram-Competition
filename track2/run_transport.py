"""Real circulars about trucks (Hindi and English) as a shelf: questions with answers that were written down before the first run.

  python track2/run_transport.py --fetch               # downloads the four PDFs from the offices that published them (3.5 MB)
  python track2/run_transport.py --split dev           # asks Patram for what is not saved yet (needs a key)
  python track2/run_transport.py --split test
  python track2/run_transport.py --count               # counts the saved results again: no files, no key

The PDFs, their pages and what Patram read from them stay on this computer (not in the repository): the offices ask to be asked before their
pages are published again. The repository holds the links, the questions, and the short answers with their page.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import run_track2 as r2  # noqa: E402
from t2 import score  # noqa: E402
from t2.model import Cache, Patram  # noqa: E402
from t2.shelf import Shelf, ShelfAnswerer, pages_of  # noqa: E402

FOLDER = HERE / "transport"
OUT = HERE / "results" / "transport"
SYSTEM = dict(r2.SYSTEMS["K. J + Patram looks at the cited page"])
SYSTEM["find"] = {**SYSTEM["find"], "extra": ("translation",)}


def fetch() -> None:
    (FOLDER / "pdf").mkdir(parents=True, exist_ok=True)
    for s in json.loads((FOLDER / "sources.json").read_text(encoding="utf-8")):
        f = FOLDER / "pdf" / f"{s['id']}.pdf"
        if not f.exists():
            with urllib.request.urlopen(urllib.request.Request(s["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
                f.write_bytes(r.read())
        print(f"{f.stat().st_size:>9,} bytes  {f.name}  {s['from']}")


def count(split: str) -> None:
    rows = [json.loads(x) for x in (OUT / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()]
    marks = [score.mark(r, r["answer"], r["cited"]) for r in rows]
    yes, no = [m for m in marks if m["q"]["must"]], [m for m in marks if not m["q"]["must"]]
    print(f"### Circulars about trucks, set `{split}` ({len(rows)} questions, {sum(r['lang'] == 'hi' for r in rows)} in Hindi)\n")
    for name, part in (("English question", [m for m in yes if m["q"]["lang"] == "en"]), ("Hindi question", [m for m in yes if m["q"]["lang"] == "hi"]), ("all", yes)):
        print(f"- {name}: {sum(m['ok'] for m in part)} of {len(part)} right, {sum(m['ok'] and m['cite_ok'] for m in part)} with the right page, "
              f"{sum(m['answer'] is None for m in part)} wrongly 'not found'")
    print(f"- not in the documents: {sum(m['ok'] for m in no)} of {len(no)} rightly 'not found'")
    print(f"- wrong answers shown: {sum(m['answer'] is not None and not m['ok'] for m in marks)} of {len(marks)}\n")
    for m, r in zip(marks, rows):
        if not (m["ok"] and (m["cite_ok"] or not r["must"])):
            print(f"  {r['id']} {r['question']} -> {r['answer']} {r['cited']} ({r['why']})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--from-cache", action="store_true")
    ap.add_argument("--split", choices=["dev", "test"], default="test")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.fetch:
        return fetch()
    if not a.count:
        cache = Cache(FOLDER / "cache.jsonl")
        shelf = Shelf(pages_of(FOLDER), FOLDER / "pages", Patram(cache, online=not a.from_cache, per_minute=90), cache, online=not a.from_cache)
        kinds = ("md+el", "html", "json")
        r2.many(lambda x: shelf.read(*x), [(k, p) for p in shelf.pages for k in kinds], 8, "pages")
        r2.many(lambda p: shelf.labels(p, "translation"), shelf.pages, 8, "translations")
        shelf.cards
        ask = ShelfAnswerer(shelf, **SYSTEM)
        shelf.index(**SYSTEM["find"])
        qs = [q for q in json.loads((FOLDER / "questions.json").read_text(encoding="utf-8")) if q["split"] == a.split]
        got = r2.many(ask, qs, 6, "answers")
        OUT.mkdir(parents=True, exist_ok=True)
        with (OUT / f"{a.split}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for q, g in zip(qs, got):
                f.write(json.dumps({**q, "answer": g["answer"], "cited": g["cited"], "why": g["why"], "held": g.get("held"), "calculated": bool(g.get("engine")),
                                    "evidence": g["evidence"][:200] if g["answer"] else ""}, ensure_ascii=False) + "\n")
    count(a.split)


if __name__ == "__main__":
    main()

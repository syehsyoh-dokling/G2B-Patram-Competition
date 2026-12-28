"""Track 2, all in one script: read the pages, build the indexes, answer the questions, score, print the tables.

  python track2/run_track2.py --from-cache             # everything again from the saved raw answers, no model, about a minute
  python track2/run_track2.py                          # the same, asking Patram only for what is not saved yet (needs a key)
  python track2/run_track2.py --split dev              # the 25 development questions (used to choose prompts and settings)
  python track2/run_track2.py --reader mock            # pipeline test without a model; the numbers mean nothing

Writes results/<split>/{tables.md, answers.jsonl, summary.json}.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from t2 import reading, score  # noqa: E402
from t2.answer import Answerer  # noqa: E402
from t2.library import Bm25, Library  # noqa: E402
from t2.model import Cache, Mock, NotCached, Patram, file_id  # noqa: E402

DATA = HERE / "data"
LOOKS = {"clean": "clean print", "scan": "scan", "photo": "phone photo", "forward": "messaging app"}

# Settings chosen on the development questions (see README, "How the settings were chosen").
BASE = dict(how="ocr", chunk="page")
BEST = dict(how="md+el", chunk="page", title=True)
SYSTEMS = {
    "A. OCR text": dict(find=BASE, by="ocr"),
    "B. Patram Markdown text": dict(find=dict(BEST, how="md"), by="md"),
    "C. Patram HTML text": dict(find=dict(BEST, how="html"), by="html"),
    "D. Patram JSON text": dict(find=dict(BEST, how="json"), by="json"),
    "E. Patram Markdown + elements text": dict(find=BEST, by="md+el"),
    "F. Patram looks at 3 pages at once": dict(find=BEST, by="image"),
    "G. Patram looks at one page after the other": dict(find=BEST, by="image1"),
    "H. E + current version": dict(find=BEST, by="md+el", versions=True),
    "I. H + small steps, sums by code": dict(find=BEST, by="md+el", versions=True, steps=True),
    "J. I + checks in code": dict(find=BEST, by="md+el", versions=True, steps=True, gate=True),
    "K. J + Patram looks at the cited page": dict(find=BEST, by="md+el", versions=True, steps=True, gate=True, look=True),
}
PAIRS = ("AB", "BC", "BD", "BE", "EF", "EG", "EH", "HI", "IJ", "JK", "AJ", "AK")
TYPES = {"text": "text", "table": "table", "chart": "chart", "multi": "two pages", "version": "amended circular", "none": "not in the library"}


def load(split: str):
    docs = json.loads((DATA / "docs.json").read_text(encoding="utf-8"))
    qs = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
    fam = {d["id"]: d["family"] for d in docs}
    for q in qs:
        q["family"] = fam[q["pages"][0].rsplit("-", 1)[0]] if q["pages"] else ""
    return docs, [q for q in qs if q["split"] == split]


def many(fn, items, workers, name):
    """Run fn over the items; print progress; an item that fails is reported and does not stop the others."""
    done, bad, t0, out = 0, [], time.time(), [None] * len(items)

    def one(i):
        try:
            out[i] = fn(items[i])
        except NotCached:
            raise
        except Exception as e:  # noqa: BLE001 - network or server error for one item
            bad.append((items[i] if isinstance(items[i], str) else str(items[i])[:80], f"{type(e).__name__}: {str(e)[:120]}"))

    with ThreadPoolExecutor(workers) as pool:
        for _ in pool.map(one, range(len(items))):
            done += 1
            if done % 25 == 0 or done == len(items):
                print(f"  {name}: {done}/{len(items)}  {time.time() - t0:.0f} s", flush=True)
    for b in bad:
        print("  FAILED", *b, flush=True)
    if bad:
        raise SystemExit(f"{len(bad)} requests failed; run the same command again, finished answers are kept")
    return out


def pct(x):
    return f"{100 * x:.0f}"


def md_table(head: list[str], rows: list[list]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows]) + "\n"


def prepare(lib: Library, workers: int) -> None:
    """All readings of all pages, so that later steps only look things up."""
    many(lambda p: lib.read("ocr", p), lib.pages, 1, "classical OCR")
    for how in ("md", "html", "json"):
        many(lambda p, h=how: lib.read(h, p), lib.pages, workers, f"Patram {how}")
    many(lambda p: lib.read("md+el", p), lib.pages, workers, "tables and charts")
    many(lambda p: (lib.labels(p, "questions"), lib.labels(p, "hindi")), lib.pages, workers, "search labels")
    _ = lib.cards


def retrieval_tables(lib: Library, qs: list[dict]) -> tuple[str, dict]:
    known = [q for q in qs if q["must"]]
    unit = lambda r: score.cluster(r[0])
    out, rows, store = [], [], {}
    for how in reading.READINGS:
        for chunk in ("page", "piece"):
            for name, opt in (("the page alone", {}), ("+ document title", dict(title=True)),
                              ("+ title + likely questions", dict(title=True, extra=("questions",)))):
                if how == "ocr" and opt.get("extra"):
                    continue  # the baseline gets no help from Patram
                res = [(q, lib.search(lib.english(q), how, chunk, **opt)) for q in known]
                r = score.retrieval(res)
                lo, hi = score.bootstrap(res, lambda s: score.retrieval(s)["recall@3"], unit)
                store[f"{how}|{chunk}|{name}"] = r | dict(ci=[lo, hi])
                rows.append([how, "whole page" if chunk == "page" else "pieces", name, pct(r["hit@1"]), pct(r["recall@1"]),
                             f"{pct(r['recall@3'])} ({pct(lo)}-{pct(hi)})", f"{r['MRR']:.2f}"])
    out.append(f"### Finding the page ({len(known)} questions with an answer; Hindi questions translated by Patram)\n\n"
               + md_table(["reading", "index unit", "text in the index", "right page first", "recall@1", "recall@3 (95% interval)", "MRR"], rows))
    hi = [q for q in known if q["lang"] == "hi"]
    if hi:
        rows = []
        find = dict(BEST)
        for name, text, extra in (("Hindi question as typed", lambda q: q["question"], ()),
                                  ("Hindi question as typed, Hindi search words by Patram in the index", lambda q: q["question"], ("hindi",)),
                                  ("question translated to English by Patram", lib.english, ())):
            r = score.retrieval([(q, lib.search(text(q), **find, extra=extra)) for q in hi])
            store["hindi|" + name] = r
            rows.append([name, pct(r["hit@1"]), pct(r["recall@3"]), f"{r['MRR']:.2f}"])
        out.append(f"### Hindi questions over English pages ({len(hi)} questions)\n\n" + md_table(["way", "right page first", "recall@3", "MRR"], rows))
    rows = []
    for name, v in (("best index", False), ("best index + current version", True)):
        for t in ("version", None):
            sub = [q for q in known if t is None or q["type"] == t]
            res = []
            for q in sub:
                en = lib.english(q)
                r = lib.search(en, **BEST)
                res.append((q, lib.current(en, r) if v else r))
            r = score.retrieval(res)
            store[f"{name}|{t}"] = r
            rows.append([name, TYPES.get(t, "all"), len(sub), pct(r["hit@1"]), pct(r["recall@3"])])
    out.append("### Which version of a circular\n\n" + md_table(["way", "questions", "n", "right page first", "recall@3"], rows))
    return "\n".join(out), store


def answer_tables(done: dict[str, list[dict]]) -> tuple[str, dict]:
    unit, out, store = (lambda r: score.cluster(r["q"])), [], {}
    first = next(iter(done.values()))
    ny, nn = sum(bool(r["q"]["must"]) for r in first), sum(not r["q"]["must"] for r in first)
    rows = []
    for name, rs in done.items():
        s = score.rates(rs)
        cell = {}
        for k in ("answer accuracy", "right with right page", "right 'not found'", "silent errors", "all right"):
            lo, hi = score.bootstrap(rs, lambda x, k=k: score.rates(x).get(k), unit)
            cell[k] = f"{pct(s[k])} ({pct(lo)}-{pct(hi)})"
        secs = sorted(r["seconds"] for r in rs)
        store[name] = s | dict(cells=cell, seconds_median=secs[len(secs) // 2])
        rows.append([name, cell["answer accuracy"], cell["right with right page"], pct(s["citation accuracy"]), cell["right 'not found'"],
                     cell["silent errors"], cell["all right"], f"{secs[len(secs) // 2]:.1f}"])
    out.append(f"### Answers: per cent, with 95% intervals over documents ({ny} questions with an answer, {nn} without)\n\n"
               + md_table(["system", "right answer", "right answer and right page", "right page when answered", "right 'not found'",
                           "wrong or made-up answer given (all)", "all questions right", "seconds a question"], rows))
    rows = []
    kinds = [t for t in TYPES if any(r["q"]["type"] == t for r in first)]
    for name, rs in done.items():
        rows.append([name] + [f"{sum(r['ok'] for r in rs if r['q']['type'] == t)}/{sum(r['q']['type'] == t for r in rs)}" for t in kinds]
                    + [f"{sum(r['ok'] for r in rs if r['q']['lang'] == 'hi')}/{sum(r['q']['lang'] == 'hi' for r in rs)}"])
        store[name]["by type"] = dict(zip([*kinds, "Hindi"], rows[-1][1:]))
    out.append("### Right answers by type of question (Hindi questions are also counted in their type)\n\n"
               + md_table(["system", *[TYPES[t] for t in kinds], "Hindi"], rows))
    # paired differences: the same documents are drawn for both systems
    rows, names = [], list(done)
    at = {n[0]: i for i, n in enumerate(names)}
    for a, b in ((at[x], at[y]) for x, y in PAIRS):
        both = list(zip(done[names[a]], done[names[b]]))
        for k in ("all right", "silent errors"):
            diff = lambda s, k=k: score.rates([y for _, y in s])[k] - score.rates([x for x, _ in s])[k]
            lo, hi = score.bootstrap(both, diff, lambda r: score.cluster(r[0]["q"]))
            store[f"{names[a][0]}->{names[b][0]}|{k}"] = [diff(both), lo, hi]
            rows.append([f"{names[a][0]} → {names[b][0]}", k, f"{100 * diff(both):+.0f}", f"{100 * lo:+.0f} to {100 * hi:+.0f}"])
    out.append("### Paired differences between systems (points, 95% interval)\n\n" + md_table(["from → to", "measure", "difference", "interval"], rows))
    return "\n".join(out), store


def reading_table(lib: Library, cache: Cache) -> tuple[str, dict]:
    """Share of the printed words and numbers that each reading holds, and the time for a page."""
    from t2.words import numbers, words

    truth = json.loads((DATA / "truth.json").read_text(encoding="utf-8"))
    look = {p: d["look"] for d in lib.docs.values() for p in d["pages"]}
    secs: dict[str, list] = {}
    for r in cache.rows.values():
        n = r.get("note") or {}
        if n.get("kind") == "read":
            secs.setdefault(n["how"], []).append(r["seconds"])
        elif r["key"].startswith("ocr:"):
            secs.setdefault("ocr", []).append(r["seconds"])
    rows, store = [], {}
    for how in reading.READINGS:
        got = {}
        for p in lib.pages:
            t = reading.plain(how, lib.read(how, p))
            a, b = set(words(truth[p])), set(words(t))
            c, d = set(numbers(truth[p])), set(numbers(t))
            got[p] = (len(a & b) / len(a), len(c & d) / len(c))
        mean = lambda i, ps: sum(got[p][i] for p in ps) / len(ps)
        charts = [p for p in lib.pages if "chart" in {e["kind"] for e in reading.local(cache, "elements", lib.path(p), reading.find_elements, lib.online)["text"]}]
        s = secs.get(how if how != "md+el" else "md", [0])
        extra = (sum(secs.get("table", [])) + sum(secs.get("chart", []))) / len(lib.pages) if how == "md+el" else 0
        store[how] = dict(words=mean(0, lib.pages), numbers=mean(1, lib.pages), chart_numbers=mean(1, charts), seconds=sum(s) / len(s) + extra)
        rows.append([how, pct(store[how]["words"]), pct(store[how]["numbers"]), pct(store[how]["chart_numbers"])]
                    + [pct(mean(1, [p for p in lib.pages if look[p] == k])) for k in LOOKS] + [f"{store[how]['seconds']:.1f}"])
    return (f"### What each reading keeps of the page ({len(lib.pages)} pages, per cent of the printed words and numbers)\n\n"
            + md_table(["reading", "words", "numbers", f"numbers on the {len(charts)} chart pages", *[f"numbers: {v}" for v in LOOKS.values()],
                        "seconds a page"], rows)), store


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=["dev", "test"], default="test")
    ap.add_argument("--reader", choices=["patram", "mock"], default="patram")
    ap.add_argument("--from-cache", action="store_true", help="never call the model or the OCR engine")
    ap.add_argument("--read-only", action="store_true", help="only read the pages")
    ap.add_argument("--retrieval-only", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--per-minute", type=int, default=30)
    ap.add_argument("--cache", type=Path, default=DATA / "cache.jsonl")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--ties-reversed", action="store_true", help="pages with equal scores in the opposite order (a check of the results)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    docs, qs = load(a.split)
    Bm25.ties_reversed = a.ties_reversed
    if a.reader == "mock":
        cache = Cache(DATA / "does_not_exist.jsonl")
        cache.put = lambda row: cache.rows.setdefault(row["key"], row)  # keep nothing on disk
        truth = json.loads((DATA / "truth.json").read_text(encoding="utf-8"))
        model = Mock(truth, qs)
        for d in docs:
            for p in d["pages"]:
                i = file_id(DATA / "pages" / f"{p}.jpg")
                cache.rows[f"ocr:{i}"] = dict(key=f"ocr:{i}", text=truth[p], seconds=0)
                cache.rows[f"elements:{i}"] = dict(key=f"elements:{i}", text=[dict(kind="chart", box=[0, 0, 9, 9])] if p == "T20-1" else [], seconds=0)
    else:
        cache = Cache(a.cache)
        model = Patram(cache, online=not a.from_cache, per_minute=a.per_minute)
    lib = Library(docs, DATA / "pages", model, cache, online=not a.from_cache)
    t0 = time.time()
    prepare(lib, a.workers)
    if a.read_only:
        return print("model calls made:", model.calls)
    for q in qs:
        lib.english(q)
    parts, summary = [], {}
    for name, (text, store) in (("reading", reading_table(lib, cache)), ("retrieval", retrieval_tables(lib, qs))):
        parts.append(text)
        summary[name] = store
        print("\n" + text, flush=True)
    out = a.out or HERE / "results" / ((a.split if a.reader == "patram" else f"mock_{a.split}") + ("_ties_reversed" if a.ties_reversed else ""))
    out.mkdir(parents=True, exist_ok=True)
    if not a.retrieval_only:
        done = {}
        for name, cfg in SYSTEMS.items():
            sys_ = Answerer(lib, **cfg)
            sys_.lib.index(**cfg["find"])  # build once, before the threads
            plans = {q["id"]: sys_.plan(q) for q in qs}  # DuckDB is asked from one thread; the model calls run in parallel
            res = many(lambda q, s=sys_, plans=plans: s(q, plans[q["id"]]), qs, a.workers, name)
            done[name] = [score.mark(q, r["answer"], r["cited"]) | {k: r.get(k) for k in ("why", "held", "shown", "evidence", "seconds")}
                          for q, r in zip(qs, res)]
        text, store = answer_tables(done)
        parts.append(text)
        summary["answers"] = store
        print("\n" + text, flush=True)
        with (out / "answers.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for name, rs in done.items():
                for r in rs:
                    q = r.pop("q")
                    f.write(json.dumps(dict(system=name, id=q["id"], type=q["type"], lang=q["lang"], question=q["question"],
                                            gold=q["must"], gold_pages=q["pages"], **r), ensure_ascii=False) + "\n")
    title = "MOCK RUN, the numbers mean nothing\n\n" if a.reader == "mock" else ""
    (out / "tables.md").write_text(f"{title}## Track 2, {a.split} questions\n\n" + "\n".join(parts), encoding="utf-8", newline="\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"model calls made: {model.calls}; {time.time() - t0:.0f} s; written to {out}")


if __name__ == "__main__":
    main()

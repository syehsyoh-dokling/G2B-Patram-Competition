"""Public benchmark: a sample of ViDoRe V3, subset HR (reports of the European Union, English, CC BY 4.0).

  python track2/benchmark_vidore.py --plan                  # what would be fetched: files, sizes, licence. Fetches nothing
  python track2/benchmark_vidore.py --download --approved   # fetch it (only after the owner has agreed)
  python track2/benchmark_vidore.py --run                   # find the page: classical OCR against Patram
  python track2/benchmark_vidore.py --run --from-cache
  python track2/benchmark_vidore.py --answers --from-cache  # answer the questions whose reference answer code can check

Source: https://huggingface.co/datasets/vidore/vidore_v3_hr at a fixed commit. Questions and relevant pages were checked by people.
--run measures the finding of pages (nDCG@10, the benchmark's own measure, recall and first hit). The reference answers are free text, and most would need
a judge model. --answers therefore takes only the questions with a short reference answer (at most 40 words) that holds a number which is not in the
question; this rule was fixed before any answer was made. Right means: every such number is in the answer, and at most 3 others. Only questions whose relevant pages all lie inside the sample are used.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

REPO, COMMIT = "vidore/vidore_v3_hr", "0cdf0979f2c5a0fd3e335e6373b9da48a9fe3bc3"
LICENCE = "CC BY 4.0 (annotations: dataset card; documents: field `license` of documents_metadata, cc-by-4.0 for all 14)"
DOCS = {  # file name: (bytes, pages)
    "a_demographic_perspective_on_the_future_of_european-KJ0125152ENN": (2040150, 20),
    "employment_and_social_developments_in_europe-KE0125067ENN": (1809747, 25),
    "european_network_of_public_employment_services_annual-KE0124024ENN": (5987734, 31),
    "research_perspectives_on_the_future_of_work-KI0124087ENN": (762935, 38),
    "estimating_labour_market_transitions_and_skills_investment-KE0125066ENN": (3310414, 47),
}
TABLES = {"queries/test-00000-of-00001.parquet": 556978, "qrels/test-00000-of-00001.parquet": 79602}
CORPUS_ROWS = 1110
ROWS_API = "https://datasets-server.huggingface.co/rows?dataset=vidore%2Fvidore_v3_hr&config=corpus&split=test&offset={}&length=100"


def files() -> list[tuple[str, int]]:
    return [(f"pdfs/{d}.pdf", s) for d, (s, _) in DOCS.items()] + list(TABLES.items())


def plan() -> None:
    print(f"Source   https://huggingface.co/datasets/{REPO}  commit {COMMIT}\nLicence  {LICENCE}")
    print("Content  published EU reports; author names appear on title pages, no private personal data\n")
    for f, s in files():
        print(f"  {s / 1e6:6.2f} MB  {f}")
    n = sum(p for _, p in DOCS.values())
    print(f"  ------\n  {sum(s for _, s in files()) / 1e6:6.2f} MB  {len(files())} files, {len(DOCS)} documents, {n} pages")
    print(f"  plus the page numbers of the {CORPUS_ROWS} corpus rows from the dataset viewer API ({math.ceil(CORPUS_ROWS / 100)} small JSON answers, "
          "no images)")
    print("Not fetched: corpus/*.parquet (442 MB of page images); the pages are drawn from the PDF files with pypdfium2 instead.")
    print(f"Patram   about {n * 2} calls (Markdown + elements), one for each document title. Pages go to the hosted API.")


def rows_at(offset: int) -> list[dict]:
    for wait in (5, 15, 30, 60, 120, 0):  # the viewer is a shared free server and answers 503 at times
        try:
            return json.load(urllib.request.urlopen(ROWS_API.format(offset), timeout=45))["rows"]
        except (urllib.error.URLError, TimeoutError):
            if not wait:
                raise
            time.sleep(wait)


def download(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for f, size in files():
        out = root / f
        if out.exists() and out.stat().st_size == size:
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        data = urllib.request.urlopen(f"https://huggingface.co/datasets/{REPO}/resolve/{COMMIT}/{f}", timeout=300).read()
        if len(data) != size:
            raise SystemExit(f"{f}: {len(data)} bytes, expected {size}; stopped")
        out.write_bytes(data)
        print("saved", out.name)
    part = root / "corpus_ids.part.json"  # a second start continues here
    where = json.loads(part.read_text(encoding="utf-8")) if part.exists() else {}
    for o in range(len(where), CORPUS_ROWS, 100):
        where |= {r["row"]["corpus_id"]: [r["row"]["doc_id"], r["row"]["page_number_in_doc"]] for r in rows_at(o)}
        part.write_text(json.dumps(where), encoding="utf-8")
    if len(where) != CORPUS_ROWS:
        raise SystemExit(f"{len(where)} corpus rows, expected {CORPUS_ROWS}; stopped")
    (root / "corpus_ids.json").write_text(json.dumps(where) + "\n", encoding="utf-8", newline="\n")
    part.unlink()


def load(root: Path, wanted=None) -> tuple[list[dict], list[dict]]:
    """Documents and English questions of the sample. q['grade'] = {page: 1 or 2}."""
    import duckdb

    if not (root / "qrels").exists():
        sys.exit("The questions are not on this computer. First run: python track2/benchmark_vidore.py --download --approved")
    wanted = list(wanted or DOCS)
    where = json.loads((root / "corpus_ids.json").read_text(encoding="utf-8"))
    short = {d: f"H{i:02d}" for i, d in enumerate(wanted, 1)}
    npages: dict[str, int] = {}
    for d, p in where.values():
        npages[d] = max(npages.get(d, 0), p + 1)
    docs = [dict(id=short[d], family=short[d], name=d, look="clean", pages=[f"{short[d]}-{n}" for n in range(1, npages[d] + 1)]) for d in wanted]
    con = duckdb.connect()
    rel: dict[int, dict] = {}
    for qid, cid, s in con.execute("SELECT query_id, corpus_id, score FROM read_parquet(?)", [str(root / "qrels/test-00000-of-00001.parquet")]).fetchall():
        rel.setdefault(qid, {})[tuple(where[str(cid)])] = s
    out = []
    for qid, text, ans in con.execute("SELECT query_id, query, answer FROM read_parquet(?) WHERE language = 'english' ORDER BY query_id",
                                      [str(root / "queries/test-00000-of-00001.parquet")]).fetchall():
        r = rel.get(qid, {})
        if r and all(d in short for d, _ in r):
            grade = {f"{short[d]}-{p + 1}": s for (d, p), s in r.items()}
            out.append(dict(id=f"hr{qid}", question=text, answer=ans, lang="en", type="public", grade=grade, pages=list(grade), must=[["-"]],
                            family=next(iter(grade)).split("-")[0]))
    return docs, out


def draw_pages(root: Path, docs: list[dict]) -> Path:
    import pypdfium2 as pdfium

    out = root / "pages"
    out.mkdir(exist_ok=True)
    for d in docs:
        if all((out / f"{p}.jpg").exists() for p in d["pages"]):
            continue
        pdf = pdfium.PdfDocument(str(root / "pdfs" / f"{d['name']}.pdf"))
        if len(pdf) != len(d["pages"]):
            raise SystemExit(f"{d['name']}: {len(pdf)} pages in the PDF, {len(d['pages'])} in the corpus")
        for i, p in enumerate(d["pages"]):
            pdf[i].render(scale=150 / 72).to_pil().convert("RGB").save(out / f"{p}.jpg", quality=88)
    return out


def ndcg(grade: dict, ranked: list[str], k: int = 10) -> float:
    dcg = sum(grade.get(p, 0) / math.log2(i + 1) for i, p in enumerate(ranked[:k], 1))
    best = sum(g / math.log2(i + 1) for i, g in enumerate(sorted(grade.values(), reverse=True)[:k], 1))
    return dcg / best if best else 0.0


def measures(rows) -> dict:
    n = len(rows)
    return {"nDCG@10": sum(ndcg(q["grade"], r) for q, r in rows) / n, "right page first": sum(bool(r) and r[0] in q["grade"] for q, r in rows) / n,
            "a right page in the first 3": sum(bool(set(r[:3]) & set(q["grade"])) for q, r in rows) / n,
            "recall@10": sum(len(set(r[:10]) & set(q["grade"])) / len(q["grade"]) for q, r in rows) / n}


def run(root: Path, from_cache: bool, workers: int) -> None:
    from run_track2 import many, md_table
    from t2 import score
    from t2.library import Library
    from t2.model import Cache, Patram

    docs, qs = load(root)
    pages = draw_pages(root, docs)
    cache = Cache(root / "cache.jsonl")
    lib = Library(docs, pages, Patram(cache, online=not from_cache), cache, online=not from_cache)
    many(lambda p: lib.read("ocr", p), lib.pages, 1, "classical OCR")
    many(lambda p: lib.read("md+el", p), lib.pages, workers, "Patram Markdown + elements")
    rows, base = [], None
    for name, find in (("classical OCR, whole page", dict(how="ocr", chunk="page")), ("classical OCR, pieces + title", dict(how="ocr", chunk="piece", title=True)),
                       ("Patram Markdown, whole page", dict(how="md", chunk="page")), ("Patram Markdown, pieces + title", dict(how="md", chunk="piece", title=True)),
                       ("Patram Markdown + elements, pieces + title", dict(how="md+el", chunk="piece", title=True))):
        res = [(q, lib.search(q["question"], **find)) for q in qs]
        m = measures(res)
        lo, hi = score.bootstrap(res, lambda s: measures(s)["nDCG@10"], lambda r: r[0]["id"])
        base = base or res
        both = list(zip(base, res))
        d = score.bootstrap(both, lambda s: measures([y for _, y in s])["nDCG@10"] - measures([x for x, _ in s])["nDCG@10"], lambda r: r[0][0]["id"])
        rows.append([name, f"{m['nDCG@10']:.3f} ({lo:.3f}-{hi:.3f})", f"{d[0]:+.3f} to {d[1]:+.3f}"] + [f"{100 * v:.0f}" for k, v in m.items() if k != "nDCG@10"])
    text = (f"## ViDoRe V3 HR, sample of {len(docs)} documents, {len(lib.pages)} pages, {len(qs)} questions\n\n"
            + md_table(["index", "nDCG@10 (95% interval over questions)", "difference to the first row", "right page first", "a right page in the first 3", "recall@10"], rows))
    out = HERE / "results" / "vidore_hr"
    out.mkdir(parents=True, exist_ok=True)
    (out / "tables.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)


def answers(root: Path, from_cache: bool, workers: int) -> None:
    from run_track2 import many, md_table
    from t2 import score
    from t2.answer import Answerer
    from t2.library import Library
    from t2.model import Cache, Patram
    from t2.words import numbers, numbers_said

    docs, qs = load(root)
    asked = []
    for q in qs:
        key = [n for n in dict.fromkeys(numbers(q["answer"])) if n not in numbers(q["question"])]
        if key and len(q["answer"].split()) <= 40:
            asked.append(q | dict(key=key))
    cache = Cache(root / "cache.jsonl")
    lib = Library(docs, draw_pages(root, docs), Patram(cache, online=not from_cache, per_minute=90), cache, online=not from_cache)
    ocr, md, el = dict(how="ocr", chunk="page"), dict(how="md", chunk="page"), dict(how="md+el", chunk="page", title=True)
    ways = {"classical OCR text": dict(find=ocr, by="ocr"), "Patram Markdown": dict(find=md, by="md"), "Patram Markdown + elements": dict(find=el, by="md+el"),
            "Patram looks at the 3 page images": dict(find=md, by="image"), "Markdown + elements, with checks and a look at the cited page": dict(find=el, by="md+el", steps=True, gate=True, look=True)}
    rows, saved = [], []
    for name, cfg in ways.items():
        a = Answerer(lib, **cfg)
        lib.index(**cfg["find"])
        plans = [a.plan(q) for q in asked]
        got = many(lambda i: a(asked[i], plans[i]), list(range(len(asked))), workers, name)

        def ok(q, r):
            if r["answer"] is None:
                return False
            said = numbers_said(r["answer"])
            return set(q["key"]) <= said and len(set(numbers(r["answer"])) - set(q["key"]) - set(numbers(q["question"]))) <= 3
        marks = [(q, r, ok(q, r)) for q, r in zip(asked, got)]
        n, right = len(marks), sum(m[2] for m in marks)
        wrong = sum(r["answer"] is not None and not o for _, r, o in marks)
        lo, hi = score.bootstrap(marks, lambda x: sum(m[2] for m in x) / len(x), lambda m: m[0]["id"])
        rows.append([name, f"{right} of {n} ({100 * lo:.0f}-{100 * hi:.0f}%)", wrong, n - right - wrong,
                     f"{sum(bool(set(r['cited']) & set(q['grade'])) for q, r, _ in marks if r['answer'] is not None)} of {right + wrong}"])
        saved += [dict(way=name, id=q["id"], question=q["question"], reference=q["answer"], answer=r["answer"], ok=o, cited=r["cited"], pages=q["pages"]) for q, r, o in marks]
    text = (f"## ViDoRe V3 HR: answers to the {len(asked)} of {len(qs)} questions that code can check\n\n"
            + md_table(["the answer is made from", "right (95% interval)", "wrong or incomplete answer shown", "no answer", "cited page is a relevant one"], rows))
    out = HERE / "results" / "vidore_hr"
    (out / "answers.md").write_text(text, encoding="utf-8", newline="\n")
    (out / "answers.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in saved), encoding="utf-8", newline="\n")
    print(text)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--approved", action="store_true", help="the owner has agreed to the download")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--answers", action="store_true")
    ap.add_argument("--from-cache", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--root", type=Path, default=HERE / "benchmark" / "vidore_hr")
    a = ap.parse_args()
    if a.download and not a.approved:
        plan()
        sys.exit("\nNothing was fetched: add --approved after the owner has agreed.")
    if a.download:
        download(a.root)
    if a.run:
        run(a.root, a.from_cache, a.workers)
    if a.answers:
        answers(a.root, a.from_cache, a.workers)
    if not (a.run or a.download or a.answers):
        plan()


if __name__ == "__main__":
    main()

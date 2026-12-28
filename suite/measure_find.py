"""How fast and how sure is the quick search of the archive? No key and no model: the pages were read by Patram for measure_archive.py.

  python suite/measure_find.py

The price papers of the set "test" lie among 12,000 pages of the same kind, from other suppliers and for other goods. A question is what a person would type: supplier and article.
It counts as found if a price paper of that case is the first hit, or among the first five.
"""
from __future__ import annotations

import json
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track2"), str(ROOT)]
from suite import quickfind  # noqa: E402
from suite.documents import Store  # noqa: E402
from t2 import reading  # noqa: E402
from t2.model import Cache, Patram  # noqa: E402

NOISE = 3000  # documents of four pages


def main() -> None:
    home, rng = ROOT / "suite" / "archive_cases" / "test", random.Random(5)
    cases = [json.loads(x) for x in (home / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    cache = Cache(ROOT / "suite" / "archive_cases" / "cache.jsonl")
    m = Patram(cache, online=False)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        s = Store(Path(tmp))
        docs, asked = [], []
        for c in cases:
            for k, p in enumerate(c["papers"], 1):
                text = [reading.read_page("md+el", str(home / "pages" / f), m, cache, False) for f in p["pages"]]
                docs.append([x for n, t in enumerate(text, 1) for x in quickfind.of_page(n, "text", t)])
                if k == 1:
                    asked.append((f"{c['supplier']} {c['article']}", len(docs), c))
        first = len(docs)
        texts, firms, goods = docs[:first], [c["supplier"] for c in cases], [c["article"] for c in cases]
        for _ in range(NOISE):  # the same kind of papers from other suppliers for other goods
            firm, good = "".join(rng.choices(["ka", "ma", "ri", "su", "vel", "pur", "tan", "ga", "dhi", "no"], k=3)).title() + " " + rng.choice(["Traders", "Metals", "Industries", "Agencies", "Hardware", "Polymers", "Textiles", "Electricals"]), f"{rng.choice(goods).rsplit(' ', 1)[0]} {rng.randint(2, 99)}"
            pages = []
            for n in range(1, 5):
                for _, what, text, head in rng.choice(texts):
                    for a, b in [*((f, firm) for f in firms), *((g, good) for g in goods)]:
                        text, head = text.replace(a, b), head.replace(a, b)
                    pages.append((n, what, text, head))
            docs.append(pages)
        t = time.time()
        with s.db:  # one step, as a first filling of the archive
            for i, pieces in enumerate(docs, 1):
                s.db.execute("INSERT INTO documents (id, name, sha, state) VALUES (?,?,?,'ready')", (i, f"General/{i}.pdf", str(i)))
                quickfind.put(s.db.execute, s.rows, i, pieces)
        print(f"{first} price papers among {len(docs)} documents, {sum(max((p[0] for p in d), default=0) for d in docs)} pages; filled in {time.time() - t:.0f} s")
        took, top, five = [], 0, 0
        for q, doc, c in asked:
            t = time.perf_counter()
            hits = quickfind.find(s.rows, q)["hits"]
            took.append(1000 * (time.perf_counter() - t))
            good = lambda h: h["doc"] <= first and any(c["supplier"].split()[0].lower() in f"{x[3]} {x[2]}".lower() for x in docs[h["doc"] - 1])  # noqa: E731
            right = [h["doc"] == doc or good(h) and h["doc"] in range(doc, doc + len(c["papers"])) for h in hits[:5]]
            top, five = top + (right[:1] == [True]), five + any(right)
        took.sort()
        print(f"supplier and article typed: right document first {top} of {len(asked)}, among the first five {five} of {len(asked)}; half of the searches under {took[len(took) // 2]:.0f} ms, the slowest {took[-1]:.0f} ms")
        s.db.close()


if __name__ == "__main__":
    main()

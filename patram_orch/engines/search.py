"""Search engine for Track 2: BM25 over page transcriptions, written in plain DuckDB SQL.

Patram transcribes every page to Markdown once; this engine indexes those
transcriptions and returns the pages most likely to hold the answer. It needs
no DuckDB extension, so it runs offline and gives the same ranking every time.
"""
from __future__ import annotations

import re

import duckdb

_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class PageIndex:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.con = duckdb.connect()
        self.con.execute("CREATE TABLE postings (page VARCHAR, term VARCHAR)")
        self.con.execute("CREATE TABLE pages (page VARCHAR PRIMARY KEY, len INTEGER)")
        self.k1, self.b = k1, b

    def add(self, page_id: str, markdown: str) -> None:
        toks = tokens(markdown)
        self.con.execute("INSERT INTO pages VALUES (?, ?)", [page_id, len(toks)])
        self.con.executemany("INSERT INTO postings VALUES (?, ?)", [(page_id, t) for t in toks])

    def search(self, query: str, k: int = 3) -> list[tuple[str, float]]:
        q = sorted(set(tokens(query)))
        if not q:
            return []
        return self.con.execute(
            """
            WITH n AS (SELECT count(*) AS N, avg(len) AS avgdl FROM pages),
            tf AS (SELECT page, term, count(*) AS f FROM postings
                   WHERE list_contains(?, term) GROUP BY page, term),
            df AS (SELECT term, count(DISTINCT page) AS d FROM tf GROUP BY term)
            SELECT tf.page,
                   sum(ln(1 + (n.N - df.d + 0.5) / (df.d + 0.5))
                       * tf.f * (? + 1) / (tf.f + ? * (1 - ? + ? * p.len / n.avgdl))) AS score
            FROM tf JOIN df USING (term) JOIN pages p USING (page), n
            GROUP BY tf.page ORDER BY score DESC, tf.page LIMIT ?
            """,
            [q, self.k1, self.k1, self.b, self.b, k],
        ).fetchall()

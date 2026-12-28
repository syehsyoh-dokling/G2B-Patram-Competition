"""Quick search in the archive, while a person types. No model is asked: SQLite FTS5 (BM25) over pieces of pages.

Every page is cut into chunks (suite/chunks.py): each one is a stretch of the page's own text. It knows its document and page, so a hit names both,
and what is shown is the text of the page itself, begun and ended between two words.
Each piece is stored twice: as printed, and in the plain form of track2/t2/words.py, where 1,00,494.00 = 100494 and "prices" = "price".
"""
from __future__ import annotations

import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "track2"))
from suite import chunks  # noqa: E402
from t2.words import index_text  # noqa: E402

MARKS = ("\u0001", "\u0002")
TABLES = """
CREATE TABLE IF NOT EXISTS pieces (id INTEGER PRIMARY KEY, doc INTEGER, page INTEGER, what TEXT, head TEXT DEFAULT '', text TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS pieces_doc ON pieces (doc);
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(printed, plain, tokenize="unicode61 categories 'L* N* Co Mn Mc'");
CREATE VIRTUAL TABLE IF NOT EXISTS vocabulary USING fts5vocab(words, row);
"""
NOISE = set("the a an of for to in on at is was are and or which what where who how much many did does do find show me with from by".split())
PLATE = re.compile(r"\b([A-Za-z]{2})[ -]?(\d{1,2})[ -]?([A-Za-z]{1,3})[ -]?(\d{4})\b")


def prepare(db) -> bool:
    """Make the tables. -> True if an index of an older version was thrown away, so that it has to be filled again."""
    old = {r[1] for r in db.execute("PRAGMA table_info(pieces)")}
    again = bool(old) and "head" not in old
    if again:
        db.executescript("DROP TABLE IF EXISTS vocabulary; DROP TABLE IF EXISTS words; DROP TABLE pieces;")
    db.executescript(TABLES)
    return again


def of_page(page: int, what: str, reading: str) -> list[tuple[int, str, str, str]]:
    return [(page, what, c.text, c.head) for c in chunks.cut(reading)[1]]


def put(run, rows, doc: int, pieces: list[tuple]) -> None:
    """pieces: (page, what kind of piece, text, what stands above it). They take the place of the older pieces of this document."""
    for r in rows("SELECT id FROM pieces WHERE doc=?", (doc,)):
        run("DELETE FROM words WHERE rowid=?", (r["id"],))
    run("DELETE FROM pieces WHERE doc=?", (doc,))
    for page, what, text, *head in pieces:
        text, above = text.strip(), head[0] if head else ""
        if text:
            i = run("INSERT INTO pieces (doc, page, what, head, text) VALUES (?,?,?,?,?)", (doc, page, what, above, text)).lastrowid
            both = chunks.alike(f"{above} {text}".strip())
            run("INSERT INTO words (rowid, printed, plain) VALUES (?,?,?)", (i, both, index_text(both)))


def terms(query: str) -> list[str]:
    query = PLATE.sub(lambda m: "".join(m.groups()), query)  # MH 19 DA 2278
    return [t for t in re.findall(r"[\w\u0900-\u097f.,]+", query) if t.strip(".,_")][:12]


def _one(t: str, start: bool = True) -> str:
    """FTS5 for one word; start: also the beginning of a longer word, as while typing"""
    printed = [x for x in re.split(r"[^\w\u0900-\u097f]+", t) if x]
    plain = index_text(t).split()
    ways = [f'printed : "{" ".join(printed)}"' + (" *" if start else "")] if printed else []
    return "(" + " OR ".join(ways + [f'plain : "{x}"' for x in plain[:1]]) + ")"


def find(rows, query: str, folder: str = "", limit: int = 20, any_word: bool = False) -> dict:
    """-> hits (one for each document, with its best page) and, if a word was not found as written, how it was read.
    The words may stand on different pages of a document. Words that stand side by side, as they were typed, count more."""
    ts = terms(chunks.alike(query))
    if len(ts) > 1:
        ts = [t for t in ts if t.lower() not in NOISE] or ts
    if not ts:
        return {"hits": [], "read_as": None}
    like = folder.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "/%" if folder else "%"

    def ask(match: str) -> list[dict]:
        return rows("""SELECT p.id, p.doc, p.page, bm25(words, 3.0, 1.0) AS score FROM words JOIN pieces p ON p.id=words.rowid JOIN documents d ON d.id=p.doc
                       WHERE words MATCH ? AND d.name LIKE ? ESCAPE '\\' AND d.state NOT IN ('removed','replaced','gone') ORDER BY score LIMIT 20000""", (match, like))

    found, read_as = [ask(_one(t)) for t in ts], None
    if not any_word and not all(found):  # a typing mistake: the nearest word that the archive does hold
        better = []
        for t, f in zip(ts, found):
            near = [] if f else difflib.get_close_matches(t.lower(), [r["term"] for r in rows("SELECT term FROM vocabulary WHERE length(term) BETWEEN ? AND ?", (len(t) - 2, len(t) + 2))], 1, 0.75)
            better += near or [t]
        if better != ts:
            ts, read_as, found = better, " ".join(better), [f or ask(_one(t)) for t, f in zip(better, found)]
    pairs = [ask(f'printed : "{" ".join(p)}"') for a, b in zip(ts, ts[1:]) if len(p := [x for x in re.split(r"[^\w\u0900-\u097f]+", f"{a} {b}") if x]) > 1]

    docs: dict[int, dict] = {}
    for k, rs in enumerate(found + pairs):
        for r in rs:
            page = docs.setdefault(r["doc"], {}).setdefault(r["page"], {})
            if r["score"] < page.get(k, (0, 0))[0]:
                page[k] = (r["score"], r["id"])
    whole = {d for d, pages in docs.items() if len({k for p in pages.values() for k in p if k < len(ts)}) == len(ts)}
    out = []
    for d in whole if whole and not any_word else docs:
        pages = docs[d]
        points = {p: sum(s for s, _ in ks.values()) for p, ks in pages.items()}
        at = min(points, key=points.get)
        best = [min(ks[k][0] for ks in pages.values() if k in ks) for k in range(len(found) + len(pairs)) if any(k in ks for ks in pages.values())]
        out.append({"doc": d, "page": at, "pages": sorted((p for p in points if p), key=points.get), "score": points[at] + sum(best), "piece": min(pages[at].values())[1]})
    out = sorted(out, key=lambda h: h["score"])[:limit]
    for h in out:
        p = rows("SELECT head, text FROM pieces WHERE id=?", (h.pop("piece"),))[0]
        h |= {"text": chunks.show(p["text"], ts, marks=MARKS), "head": p["head"]}
    return {"hits": out, "read_as": read_as if out else None}

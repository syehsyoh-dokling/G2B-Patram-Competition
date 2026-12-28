"""Tables and charts that Patram read, as tables for the engine (engines/tables.py): Patram orders, DuckDB calculates, Patram answers.

Used for questions that need more than one cell: a sum, a difference, the largest, a share. A printed value is still answered the
normal way, because the text around a table can change it (half the fee, a limit). If no table fits, or a number in the calculation
is not confirmed by the second reading of the page, the normal way answers the question.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from . import reading
from .answer import Answerer
from .words import numbers

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engines import tables as T  # noqa: E402
from engines import cells as C  # noqa: E402
from engines.say import say  # noqa: E402

MORE = re.compile(r"\b(total|together|altogether|in all|all|sum|average|mean|difference|more|less|higher|lower|cheaper|dearer|faster|slower|longer|shorter|rise|rose|raised|risen|"
                  r"increase[ds]?|grow|grew|grown|fall|fell|fallen|drop(ped)?|go(ne)? up|went up|go(ne)? down|went down|most|least|fewest|highest|lowest|largest|smallest|biggest|longest|shortest|cheapest|"
                  r"share|percentage|per cent|percent|how many times|both|combined|compared?|than|number of|how many)\b", re.I)
KIND = [(r"\b(what|which) (share|percentage|percent|per cent)\b|\bin per ?cent\b", ("share", "value", "max", "min")), (r"\baverage (fee|number|price|cost|rent)\b", ("average", "value", "difference", "max", "min")),
        (r"\bhow (much|many) (\w+ )?(more|less|fewer|higher|lower|cheaper|longer)\b|\bdifference\b|\bby how much\b", ("difference",)), (r"\bhow many times\b", ("ratio",))]


def _heads(rows: list[list[str]]) -> tuple[list[str], list[list[str]]] | None:
    """Column names and data rows of a grid; lines that only repeat one caption are dropped, two lines of heads become one."""
    rows = [[re.sub(r"\s+", " ", c).strip(" *") for c in r] for r in rows if any(c.strip() for c in r)]
    while len(rows) > 2 and len(rows[0]) > 1 and len({c for c in rows[0] if c}) == 1:
        rows = rows[1:]
    if len(rows) < 2 or len(rows[0]) < 2:
        return None
    n, first = 1, rows[0]
    if len(rows) > 2 and (len(set(first)) < len(first)) and not any(T.number(c) is not None for c in rows[1][1:]):
        n = 2
    names = []
    for c in range(len(first)):
        up = first[c]
        if n == 2 and not up:  # Markdown leaves the cells under a wide head empty
            left = next((first[k] for k in range(c - 1, -1, -1) if first[k]), "")
            up = left if rows[1][c] else ""
        low = rows[1][c] if n == 2 and c < len(rows[1]) else ""
        names.append(" ".join(dict.fromkeys(x for x in (up, low) if x)) or f"column {c + 1}")
    if len(set(names)) < len(names):
        names = [f"{x} ({i + 1})" if names.count(x) > 1 else x for i, x in enumerate(names)]
    return names, [(r + [""] * len(names))[:len(names)] for r in rows[n:]]


def chart_table(text: str) -> tuple[str, list[str], list[list[str]]] | None:
    """The JSON that Patram makes of a chart -> title, columns, rows. It comes in a few shapes."""
    try:
        o = json.loads(reading.unfence(text))
    except json.JSONDecodeError:
        return None
    if not isinstance(o, dict):
        return None
    title = ", ".join(str(o[k]) for k in ("title", "subtitle") if o.get(k))
    x = o.get("x_axis") or o.get("xAxis") or {}
    cats, xname = (x.get("categories") or [], str(x.get("label") or "Category")) if isinstance(x, dict) else ([], "Category")
    y = o.get("y_axis") or o.get("yAxis") or {}
    yname = str(y.get("label") or "Value") if isinstance(y, dict) else "Value"
    flat = lambda d: isinstance(d, dict) and d and not any(isinstance(v, (dict, list)) for v in d.values())  # noqa: E731
    series = o.get("series") or o.get("datasets")
    if isinstance(series, list) and series and all(isinstance(s, dict) for s in series):
        cols, names = {}, []
        for s in series:
            name, data = str(s.get("name") or s.get("label") or yname), s.get("data") or s.get("values") or []
            names.append(name)
            if isinstance(data, dict):
                data = [data]
            for i, d in enumerate(data if isinstance(data, list) else []):
                if flat(d) and len(d) == 2 and any(isinstance(v, str) for v in d.values()):
                    k, v = sorted(d.values(), key=lambda z: not isinstance(z, str))
                    cols.setdefault(str(k), {})[name] = v
                elif flat(d):
                    for k, v in d.items():
                        cols.setdefault(str(k), {})[name] = v
                elif i < len(cats):
                    cols.setdefault(str(cats[i]), {})[name] = d
        if cols:
            return title, [xname, *names], [[k, *("" if v.get(n) is None else str(v[n]) for n in names)] for k, v in cols.items()]
    for k in ("data", "data_points", "dataPoints", "values", "points"):
        d = o.get(k)
        if isinstance(d, list) and d and all(flat(r) for r in d):
            keys = list(dict.fromkeys(c for r in d for c in r))
            names = [yname if c.lower() in ("value", "y") else c for c in keys]
            return title, names, [["" if r.get(c) is None else str(r[c]) for c in keys] for r in d]
        if isinstance(d, dict) and flat(d):
            return title, [xname, yname], [[str(a), str(b)] for a, b in d.items()]
        if isinstance(d, list) and len(d) == len(cats) and cats:
            return title, [xname, yname], [[str(a), str(b)] for a, b in zip(cats, d)]
    return None


def _running(lib) -> set[str]:
    """Short lines that stand on three or more pages: running heads, not titles of a table."""
    if not hasattr(lib, "running_heads"):
        seen: dict[str, set] = {}
        for p in lib.pages:
            for b in reading.blocks_md(lib.read("md+el", p)):
                if b[0] == "p" and len(b[1]) < 90:
                    seen.setdefault(b[1].lower(), set()).add(p)
        lib.running_heads = {x for x, ps in seen.items() if len(ps) > 2}
    return lib.running_heads


def tables_of(lib, page: str) -> list[T.Table]:
    """The tables and charts of one page; a table read twice is kept once, in the version from the enlarged cut-out."""
    out: list[T.Table] = []

    def add(title, names, rows):
        cells = {n for r in rows for c in r for n in numbers(str(c))}
        same = [t for t in out if cells and len(cells & {n for r in t.rows for c in r for n in numbers(str(c))}) >= 0.8 * len(cells)]
        for t in same:
            out.remove(t)
        out.append(T.Table(title, names, rows, page))

    head = ""
    for b in reading.blocks_md(lib.read("md+el", page)):
        if b[0] == "h":
            head = b[1] if "read again" not in b[1] else head
        elif b[0] == "p" and len(b[1]) < 90 and b[1].lower() not in _running(lib):
            head = b[1]
        elif b[0] == "t":
            got = _heads(b[2])
            if got:
                add(b[1] or head, *got)
    for e in reading.local(lib.cache, "elements", lib.path(page), reading.find_elements, lib.online)["text"]:
        if e["kind"] == "chart":
            raw = lib.model.ask([(lib.path(page), tuple(e["box"]))], reading.ELEMENT["chart"], 2000, note=dict(kind="read", how="chart", page=page))["text"]
            got = chart_table(raw)
            if got and got[2]:
                add(got[0], got[1], got[2])
    return out


YEAR = re.compile(r"\b(?:19|20)\d\d\b")
LIMIT = re.compile(r"\b(more than|above|over|at least|less than|below|under|at most|up to)\s+(?:rs\.?\s*)?(\d[\d,]*(?:\.\d+)?)", re.I)
SIGN = {"more than": ">", "above": ">", "over": ">", "at least": ">=", "less than": "<", "below": "<", "under": "<", "at most": "<=", "up to": "<="}
CHANGE = re.compile(r"\b(old|earlier|previous|before|rise|rose|raised|risen|increased?|go(ne)? up|went up|fell|reduced|lowered|cut|revised|new)\b", re.I)


def stems(s: str) -> set[str]:
    return {w[:4] if len(w) > 4 else w for w in T.norm(s).split()}


STOP = set("a an the of in on at to for by from with and or is are was were be been do does did has have had how many much more less than what which who where when that this it its "
           "their there all together total altogether average mean number sum difference between now present current currently per each every get gets got go goes went up down pay pays paid "
           "cost costs come came take takes most least highest lowest largest smallest longest shortest cheapest higher lower cheaper longer shorter fewer other others year years kind kinds "
           "under after before into over above below if as not can must may will would should times high low large small only any some rise rose raised fall fell grow grew increase old new one ones".split())
OF = re.compile(r"\b(?:average|mean|total|sum of(?: the| all)*) (?:number of )?(?:the )?([a-z]+)", re.I)


def covered(question: str, known: str) -> float:
    """How much of what the question is about stands in the tables and on their pages."""
    asked = {w[:4] if len(w) > 4 else w for w in T.norm(question).split() if w not in STOP and not w.isdigit()}
    return len(asked & stems(known)) / len(asked) if asked else 1.0


def mend(order: dict, question: str, tables: list[T.Table]) -> dict:
    """What the question itself settles is not left to Patram: a limit, the years, the table that holds the names, the older version."""
    o = {**order, "rows": C._list(order.get("rows")), "columns": C._list(order.get("columns"))}
    op, asked = o.get("op"), stems(question)
    if op == "count":
        m = LIMIT.search(question)
        if m:
            o |= {"if": SIGN[m.group(1).lower()] + m.group(2).replace(",", ""), "rows": []}
    if op in ("max", "min", "average"):  # rows that the question does not name are Patram's guess of the answer
        o["rows"] = [r for r in o["rows"] if stems(r) and len(stems(r) & asked) >= 0.5 * len(stems(r))]

    if op in ("difference", "ratio") and CHANGE.search(question) and len(o["columns"]) == 2 and len({C.unit(c) for c in o["columns"]}) == 2:
        o["columns"] = [max(o["columns"], key=lambda c: len(stems(re.sub(r"\(.*?\)", "", c)) & asked))]  # the fee was raised, not the fee and the days

    def holds(t: T.Table) -> bool:
        return all(C.find_rows(t, n) or C.find_columns(t, n) for n in o["rows"] + o["columns"])

    try:
        no = int(o.get("table") or 1)
        here = tables[no - 1]
    except (ValueError, TypeError, IndexError):
        no, here = 1, tables[0]
    if not holds(here):
        no = next((i for i, t in enumerate(tables, 1) if holds(t)), no)
        here = tables[no - 1]
    o["table"] = no
    if op in ("sum", "average") and not o["rows"]:  # a row that the question names is not left out of the order
        named = [str(r[0]) for r in here.rows if len(T.norm(r[0])) > 3 and T.number(r[0]) is None and not re.match(r"(grand )?total", T.norm(r[0])) and stems(r[0]) <= asked]
        if named and len(named) < len(here.rows) and not any(C.find_columns(here, n) for n in named):
            o["rows"] = list(dict.fromkeys(named))
    if op == "difference" and not o.get("minus_table"):
        rows = [n for n in o["rows"] + o["columns"] if C.find_rows(here, n)]
        cols = [n for n in o["rows"] + o["columns"] if not C.find_rows(here, n) and C.find_columns(here, n)]
        if len(rows) == 1 and len(cols) != 2:
            years = [c for y in dict.fromkeys(re.findall(r"20\d\d-\d\d", question)) for c in here.columns if y in c]
            if len(years) == 2:
                o |= {"rows": rows, "columns": years}
            elif CHANGE.search(question):
                same = [i for i, t in enumerate(tables, 1) if i != no and t.columns == here.columns and t.rows[0][0] == here.rows[0][0]]
                if same:
                    new, old = sorted((no, same[0]), key=lambda i: "OLD VERSION" in tables[i - 1].title)
                    o |= {"table": new, "minus_table": old}
    return o


class TableAnswerer(Answerer):
    """The normal way (system K) with the table engine in front of it."""

    def one(self, q: dict, en: str, ranked: list[str]) -> dict:
        r = self.by_engine(q, en, ranked) if MORE.search(en) else None
        return r or super().one(q, en, ranked)

    def by_engine(self, q: dict, en: str, ranked: list[str]) -> dict | None:
        shown = ranked[:self.k]
        if not shown:
            return None
        shown = list(dict.fromkeys(shown + self.lib.docs[self.lib.doc_of[shown[0]]]["pages"]))[:6]
        if CHANGE.search(en):  # to say what changed, the replaced document is needed too
            new = self.lib.doc_of[shown[0]]
            shown += [p for old, by in self.lib.newer.items() if by == new for p in self.lib.docs[old]["pages"] if p not in shown]
            shown += [p for p in (self.lib.docs[self.lib.newer[new]]["pages"] if new in self.lib.newer else []) if p not in shown]
        tables = []
        for p in shown:
            d = self.lib.doc_of[p]
            for t in tables_of(self.lib, p):
                card = self.lib.cards[d]
                old = " (OLD VERSION, replaced by a newer document)" if d in self.lib.newer else ""
                tables.append(T.Table(f"{card.get('title') or ''}, {card.get('document_number') or ''} of {card.get('date') or ''}{old}: {t.title}", t.columns, t.rows, p))
        tables = tables[:10]
        if not tables:
            return None
        secs = 0.0

        def ask(prompt: str, n: int) -> str:
            nonlocal secs
            x = self.lib.model.ask([], prompt, n, note=dict(kind="table", q=q["id"]))
            secs += x["seconds"]
            return x["text"]

        def check(order: dict) -> str | None:
            for pattern, ops in KIND:
                if re.search(pattern, en, re.I) and order.get("op") not in ops:
                    return f'the question asks for "op": "{ops[0]}"'
            if order.get("op") == "count" and not LIMIT.search(en):
                return "a number that is printed in the table is not counted"
            return None

        got, log = T.ask_engine(ask, en, tables, C.HOW, check=check, execute=lambda o, ts: C.run(mend(o, en, ts), ts))
        if got is None:
            return None
        used = [t for t in tables if t.source in got.source.split("|")]
        known = " ".join(f"{t.title} {' '.join(t.columns)} {' '.join(str(c) for r in t.rows for c in r)} {self.lib.read('md', t.source)}" for t in used)
        if not set(YEAR.findall(en)) <= set(YEAR.findall(known)) | {y for a, b in re.findall(r"\b(20)\d\d-(\d\d)\b", known) for y in [a + b]}:
            return None  # a year that is nowhere on the page
        about = [w for w in OF.findall(en) if w.lower() not in STOP]
        if covered(en, known) < 0.6 or not all(stems(w) <= stems(known) for w in about):
            return None  # the table is about something else
        for p, c in got.cells:  # each number must stand in at least two of the readings of the page, which are separate answers of Patram
            both = self.lib.read("md+el", p)
            whole = self.lib.read("md", p)
            seen = [whole, both[len(whole):], reading.plain("html", self.lib.read("html", p)), self.lib.read("json", p)]
            if sum(set(numbers(c)) <= set(numbers(x)) for x in seen) < 2:
                return None
        s = say(ask, f"Question: {en}\nAnswer the question in one short sentence, with the unit.", got.facts, got.must, allow=en, most_words=45)
        if s.by != "patram":
            return None  # no sentence fits the result: the normal way answers
        return dict(answer=s.text, cited=got.source.split("|"), evidence=" ".join(got.facts), why="", shown=shown, seconds=secs,
                    engine=got.order, by=s.by)

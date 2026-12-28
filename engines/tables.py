"""Table engine: Patram names the operation, DuckDB executes it.

Patram never writes SQL and never calculates. It returns a small JSON order (which table, which column, which rows, which
operation). Every name in the order is looked up in the table first; what does not exist goes back to Patram with the reason.
Values reach DuckDB only as parameters.

  {"table": 1, "op": "difference", "a": {"column": "Fee (Rs)", "where": {"Course": "Bakery"}}, "b": {"column": ..., "where": {...}}}
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

import duckdb

OPS = ("value", "sum", "average", "count", "max", "min", "difference", "ratio", "share")
_MONTH = r"jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
_COMPARE = {">=": ">=", "<=": "<=", ">": ">", "<": "<", "!=": "<>"}


class OrderError(ValueError):
    """The order cannot be executed; the text says why, in words Patram can act on."""


def norm(s) -> str:
    return re.sub(r"[^a-z0-9.%\u0900-\u097f]+", " ", str(s).lower()).strip()


def number(cell) -> float | None:
    """The one number of a cell: '1,20,000', 'Rs 45', '90 per cent', '12 weeks'. None for text, dates, times and ranges."""
    if isinstance(cell, (int, float)) and not isinstance(cell, bool):
        return float(cell)
    s = str(cell or "").strip()
    if re.search(rf"\b({_MONTH})[a-z]*\b|\d[:/]\d|\b[ap]\.?m\b|\d{{4}}-\d\d", s, re.I):
        return None
    found = re.findall(r"-?\d[\d,]*(?:\.\d+)?", s)
    if len(found) != 1 or not re.match(r"^\s*(rs\.?|inr|₹)?\s*-?\d", s, re.I):
        return None
    return float(found[0].replace(",", ""))


def show(v: float) -> str:
    """1234567.5 -> 1,234,567.5; no more than two decimals."""
    return f"{round(v, 2):,.2f}".rstrip("0").rstrip(".")


@dataclass
class Table:
    title: str
    columns: list[str]
    rows: list[list]
    source: str = ""  # page or register the table comes from
    alias: dict = field(default_factory=dict)  # other names of a column, in small letters
    about: str = ""   # for a long table: what Patram is shown instead of all rows

    def text(self, most: int = 40) -> str:
        if self.about:
            return f"{self.title}\n{self.about}"
        body = "\n".join(" | ".join("" if c is None else str(c) for c in r) for r in self.rows[:most])
        more = f"\n... {len(self.rows) - most} more rows" if len(self.rows) > most else ""
        return f"{self.title}\ncolumns: {' | '.join(self.columns)}\n{body}{more}"


@dataclass
class Result:
    value: float | str
    facts: list[str]           # what the engine did and found, one sentence each: the only thing Patram may speak about
    must: list[str]            # what the answer has to contain
    source: str = ""
    order: dict = field(default_factory=dict)
    detail: list[str] = field(default_factory=list)  # for the person who checks; Patram does not see it


def _pick(name, options: list[str], what: str, alias: dict | None = None) -> int:
    n = norm((alias or {}).get(norm(name), name))
    hits = [i for i, o in enumerate(options) if norm(o) == n]
    if not hits:
        hits = [i for i, o in enumerate(options) if n and (n in norm(o) or (norm(o) and norm(o) in n))]
    if len(hits) != 1:
        raise OrderError(f'{what} "{name}" {"does not exist" if not hits else "is not unique"}. There are: {"; ".join(dict.fromkeys(map(str, options)))}')
    return hits[0]


class _Db:
    """One table in DuckDB: columns t0, t1, ... as text and n0, n1, ... as numbers."""

    def __init__(self, t: Table):
        self.t, k = t, len(t.columns)
        self.con = duckdb.connect()
        self.con.execute("CREATE TABLE t (i INTEGER, " + ", ".join(f"t{c} VARCHAR, n{c} DOUBLE, k{c} VARCHAR" for c in range(k)) + ")")
        rows = [[i, *(x for c in (list(r) + [None] * k)[:k] for x in (None if c is None else str(c), number(c), norm(c if c is not None else "")))]
                for i, r in enumerate(t.rows)]
        if rows:
            self.con.executemany(f"INSERT INTO t VALUES ({', '.join('?' * (1 + 3 * k))})", rows)

    def where(self, w: dict) -> tuple[str, list, list[str]]:
        sql, args, said = [], [], []
        if not isinstance(w, dict):
            raise OrderError('"where" must be an object like {"column name": "value"}')
        for col, want in w.items():
            c = _pick(col, self.t.columns, "The column", self.t.alias)
            if isinstance(want, list) and want and all(re.match(r"\s*(>=|<=|!=|>|<)", str(x)) for x in want):  # a range
                for x in want:
                    more = self.where({self.t.columns[c]: x})
                    sql.append(more[0])
                    args += more[1]
                    said += more[2]
                continue
            if isinstance(want, list):
                keys = [norm(self._cell(c, x)) for x in want]
                sql.append(f"k{c} IN ({', '.join('?' * len(keys))})")
                args += keys
                said.append(f"{self.t.columns[c]} is one of {', '.join(map(str, want))}")
                continue
            m = re.match(r"^\s*(>=|<=|!=|>|<)\s*(.+)$", str(want))
            if m and number(m.group(2)) is not None:
                sql.append(f"n{c} {_COMPARE[m.group(1)]} ?")
                args.append(number(m.group(2)))
                said.append(f"{self.t.columns[c]} {m.group(1)} {m.group(2)}")
            elif m and m.group(1) == "!=":
                sql.append(f"k{c} <> ?")
                args.append(norm(self._cell(c, m.group(2))))
                said.append(f"{self.t.columns[c]} is not {m.group(2)}")
            elif re.fullmatch(r"\d{4}-\d\d", str(want)) and any(re.fullmatch(r"\d{4}-\d\d-\d\d", str(r[c])) for r in self.t.rows):  # a month in a column of days
                sql.append(f"left(t{c}, 7) = ?")
                args.append(str(want))
                said.append(f"{self.t.columns[c]} in {want}")
            elif m and re.match(r"\d{4}-\d\d", m.group(2)):  # ISO dates and months sort as text
                sql.append(f"left(t{c}, {len(m.group(2))}) {_COMPARE[m.group(1)]} ?")
                args.append(m.group(2))
                said.append(f"{self.t.columns[c]} {m.group(1)} {m.group(2)}")
            else:
                cell = self._cell(c, want)
                sql.append(f"k{c} = ?")
                args.append(norm(cell))
                said.append(f"{self.t.columns[c]} is {cell}")
        return " AND ".join(sql) or "TRUE", args, said

    def _cell(self, c: int, want) -> str:
        cells = list(dict.fromkeys("" if r[c] is None else str(r[c]) for r in self.t.rows if c < len(r)))
        n = number(want)
        if n is not None:
            same = [x for x in cells if number(x) == n]
            if len(same) == 1:
                return same[0]
        return cells[_pick(want, cells, f'In column "{self.t.columns[c]}", the value')]

    def select(self, part: dict, numeric: bool, empty: bool = False) -> tuple[int, list[tuple], list[str]]:
        """column index, rows (label, text, number) and the conditions in words."""
        if not isinstance(part, dict) or not part.get("column"):
            raise OrderError('Each selection needs a "column"')
        c = _pick(part["column"], self.t.columns, "The column", self.t.alias)
        w, args, said = self.where(part.get("where") or {})
        got = self.con.execute(f"SELECT i, t{c}, n{c} FROM t WHERE {w} ORDER BY i", args).fetchall()
        if not got and not empty:
            raise OrderError(f"No row fits the condition {' and '.join(said)}")
        if numeric and any(v is None for _, _, v in got):
            bad = next(x for _, x, v in got if v is None)
            raise OrderError(f'The column "{self.t.columns[c]}" holds "{bad}", which is not a number. Number columns: {"; ".join(n for k, n in enumerate(self.t.columns) if any(number(r[k]) is not None for r in self.t.rows if k < len(r)))}')
        return c, got, said


def parts(t: Table, i: int, but: int) -> list[str]:
    """Name of a row: its first text cells, at most two; without text the first cell."""
    r = t.rows[i]
    return [str(x) for k, x in enumerate(r) if k != but and x not in (None, "") and number(x) is None][:2] or [str(r[0])]


def label(t: Table, i: int, but: int) -> str:
    return ", ".join(parts(t, i, but))


def run(order: dict, tables: list[Table], zero: bool = False) -> Result:
    """zero: the sum or count of no rows is 0 (a register that is complete), instead of an order to be corrected."""
    if not isinstance(order, dict):
        raise OrderError("The order must be one JSON object")
    op = str(order.get("op") or "").lower()
    if op not in OPS:
        raise OrderError(f'"op" must be one of {", ".join(OPS)}')
    try:
        t = tables[int(order.get("table") or 1) - 1]
        if int(order.get("table") or 1) < 1:
            raise IndexError
    except (IndexError, ValueError, TypeError):
        raise OrderError(f'"table" must be a number from 1 to {len(tables)}') from None
    db, a = _Db(t), order.get("a") or {k: order[k] for k in ("column", "where", "by") if order.get(k)}
    if op == "count":
        a = dict(a, column=a.get("column") or t.columns[0])
    if op == "sum" and isinstance(order.get("columns"), list) and len(order["columns"]) > 1:  # rent + deposit of one hall
        got = [(t.columns[c], sum(v for _, _, v in rows), said) for c, rows, said in (db.select({"column": x, "where": a.get("where")}, True) for x in order["columns"])]
        if len({n for n, _, _ in got}) < len(got):
            raise OrderError("The same column is named twice")
        v = db.con.execute(f"SELECT {' + '.join('?' * len(got))}", [x for _, x, _ in got]).fetchone()[0]
        cond = f" where {' and '.join(got[0][2])}" if got[0][2] else ""
        return Result(v, [f"{n}{cond}: {show(x)}." for n, x, _ in got] + [f"Together: {show(v)}."], [show(v)], t.source, order)
    if op in ("max", "min") and a.get("by"):  # group first: the supplier with the largest sum of purchases
        g, c = _pick(a["by"], t.columns, "The column", t.alias), _pick(a.get("column"), t.columns, "The column", t.alias)
        if all(number(r[c]) is None for r in t.rows) and any(number(r[g]) is not None for r in t.rows):
            g, c = c, g  # the two names in the wrong places
        w, args, said = db.where(a.get("where") or {})
        got = db.con.execute(f"SELECT min(t{g}), sum(n{c}) FROM t WHERE {w} AND n{c} IS NOT NULL GROUP BY k{g} ORDER BY 2 {'DESC' if op == 'max' else 'ASC'}, 1", args).fetchall()
        if not got:
            raise OrderError("No row fits the condition")
        best = [x for x in got if abs(x[1] - got[0][1]) < 0.005]
        cond = f" where {' and '.join(said)}" if said else ""
        facts = [f"{t.columns[c]} was added up for each {t.columns[g]}{cond}.",
                 f"The {'largest' if op == 'max' else 'smallest'} sum is {show(got[0][1])}, for {' and '.join(x[0] for x in best)}."]
        return Result(best[0][0] if len(best) == 1 else ", ".join(x[0] for x in best), facts, [x[0] for x in best], t.source, order)
    c, got, said = db.select(a, op not in ("value", "count"), zero and op in ("sum", "count", "share"))
    name, cond = t.columns[c], f" where {' and '.join(said)}" if said else ""
    vals = [v for _, _, v in got]
    if op == "value":
        if len(got) > 12:
            raise OrderError(f"{len(got)} rows fit; add a condition or choose sum, average, count, max or min")
        cells = [(label(t, i, c), x) for i, x, _ in got]
        facts = [f"{name} for {who}: {x}." for who, x in cells]
        v = cells[0][1] if len(cells) == 1 else ", ".join(str(x) for _, x in cells)
        return Result(v, facts, [str(x) for _, x in cells], t.source, order)
    if op == "count":
        return Result(float(len(got)), [f"Rows{cond}: {len(got)}.", *([f"They are: {'; '.join(label(t, i, -1) for i, _, _ in got)}."] if len(got) <= 12 else [])],
                      [str(len(got))], t.source, order)
    if op == "sum" and not got:
        return Result(0.0, [f"There is no row{cond}, so the sum of {name} is 0."], ["0"], t.source, order)
    if op in ("sum", "average"):
        ids = [i for i, _, _ in got]
        v = db.con.execute(f"SELECT {'sum' if op == 'sum' else 'avg'}(n{c}) FROM t WHERE i IN ({', '.join('?' * len(ids))})", ids).fetchone()[0]
        summed = f": {' + '.join(show(x) for x in vals)}" if len(vals) <= 8 else ""
        return Result(v, [f"{'Sum' if op == 'sum' else 'Average'} of {name}{cond}: {show(v)}."], [show(v)], t.source, order, [f"{len(vals)} rows{summed}"])
    if op in ("max", "min"):
        top = max(vals) if op == "max" else min(vals)
        who = [label(t, i, c) for i, _, v in got if v == top]
        return Result(top if order.get("want") == "value" else ", ".join(who),
                      [f"The {'largest' if op == 'max' else 'smallest'} {name}{cond} is {show(top)}, for {' and '.join(who)}."],
                      list(dict.fromkeys(x for i, _, v in got if v == top for x in parts(t, i, c)))[:4], t.source, order)
    if op == "share":
        b = order.get("b") or {"column": a["column"]}
        _, all_, said_b = db.select(b, True)
        part, whole = sum(vals), sum(v for _, _, v in all_)
        if not whole:
            raise OrderError("The whole is zero")
        v = db.con.execute("SELECT ? / ? * 100", [part, whole]).fetchone()[0]
        return Result(v, [f"{name}{cond}: {show(part)}.", f"{name} of all rows{' where ' + ' and '.join(said_b) if said_b else ''}: {show(whole)}.",
                          f"Share: {show(v)} per cent."], [show(v)], t.source, order)
    # difference and ratio: two selections, each one number (a sum if several rows fit)
    b = order.get("b")
    if not b:
        raise OrderError(f'"{op}" needs two selections, "a" and "b"')
    t2, db2 = t, db
    if order.get("table_b"):
        try:
            t2 = tables[int(order["table_b"]) - 1]
        except (IndexError, ValueError, TypeError):
            raise OrderError(f'"table_b" must be a number from 1 to {len(tables)}') from None
        db2 = _Db(t2)
    cb, gb, sb = db2.select(b, True)
    x, y = sum(vals), sum(v for _, _, v in gb)
    if (c, [i for i, _, _ in got], id(t)) == (cb, [i for i, _, _ in gb], id(t2)):
        raise OrderError('"a" and "b" select the same cells')
    if op == "ratio" and not y:
        raise OrderError("Division by zero")
    v = db.con.execute("SELECT ? - ?" if op == "difference" else "SELECT ? / ?", [x, y]).fetchone()[0]
    facts = [f"{name}{cond}: {show(x)}.", f"{t2.columns[cb]}{' where ' + ' and '.join(sb) if sb else ''}: {show(y)}."]
    if op == "difference":
        facts.append(f"The first is {show(abs(v))} {'more' if v > 0 else 'less'} than the second." if round(v, 6) else "Both are the same.")
        return Result(v, facts, [show(abs(v))] if round(v, 6) else [], t.source, order)
    return Result(v, [*facts, f"The first is {show(v)} times the second."], [show(v)], t.source, order)


HOW = """Return one JSON object, an order for a table program. You do not calculate; the program does.
"table": number of the table. "op": value, sum, average, count, max, min, difference, ratio or share. "column": the column with the numbers.
"where": conditions, column and value copied exactly from the table; leave it out if all rows count.
Leave out rows such as "Total" when you add up.
Examples for another table (columns Shop | City | Workers | Rent):
Rent of Rose Shop? {"table": 1, "op": "value", "column": "Rent", "where": {"Shop": "Rose Shop"}}
How many workers are there in all? {"table": 1, "op": "sum", "column": "Workers"}
What is the average rent in Delhi? {"table": 1, "op": "average", "column": "Rent", "where": {"City": "Delhi"}}
How many shops have more than 5 workers? {"table": 1, "op": "count", "where": {"Workers": ">5"}}
Which shop pays the most rent? {"table": 1, "op": "max", "column": "Rent"}
How much more rent does Rose Shop pay than Lily Shop? {"table": 1, "op": "difference", "a": {"column": "Rent", "where": {"Shop": "Rose Shop"}}, "b": {"column": "Rent", "where": {"Shop": "Lily Shop"}}}
What percentage of all workers are in Delhi? {"table": 1, "op": "share", "column": "Workers", "where": {"City": "Delhi"}}
How old is the owner of Rose Shop? {"op": null}   (no column holds it)"""


def parse_order(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def ask_engine(ask, question: str, tables: list[Table], how: str = HOW, check=None, zero: bool = False, tries: int = 3, execute=None) -> tuple[Result | None, list[dict]]:
    """Patram writes the order, the engine executes it or sends it back.
    ask(prompt, max_tokens) -> text. check(order) -> what is missing in the order although the question names it."""
    shown = "\n\n".join(f"Table {i}: {t.text()}" for i, t in enumerate(tables, 1))
    base = f"{shown}\n\n{how}\n\nQuestion: {question}\nOrder (JSON only):"
    prompt, log = base, []
    for _ in range(tries):
        raw = ask(prompt, 300)
        order = parse_order(raw)
        if order is not None and "op" in order and order["op"] is None:
            log.append({"order": order, "error": "Patram says that no table answers this"})
            return None, log
        try:
            if order is None:
                raise OrderError("The answer was not one JSON object")
            wrong = check(order) if check else None
            if wrong:
                raise OrderError(wrong)
            r = execute(order, tables) if execute else run(order, tables, zero)
            log.append({"order": order, "error": None})
            return r, log
        except OrderError as e:
            log.append({"order": order, "error": str(e)})
            prompt = f"{base} {json.dumps(order, ensure_ascii=False)}\nThe program refused this order: {e}\nCorrected order (JSON only):"
    return None, log

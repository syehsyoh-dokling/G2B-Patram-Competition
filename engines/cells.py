"""The table engine for tables on a page: Patram names rows, columns and an operation; DuckDB calculates over those cells.

  {"table": 1, "op": "difference", "rows": ["Seat rent"], "columns": ["Single room", "Dormitory"]}

A 7B model often puts a row name where a column name belongs. So the slot does not matter: code looks every name up among the columns and
the rows of the table and refuses what is in neither. The cells are loaded into DuckDB as (row, column, number) and calculated there.
"""
from __future__ import annotations

import re

import duckdb

from .tables import OrderError, Result, Table, norm, number, show

OPS = ("sum", "average", "count", "max", "min", "difference", "ratio", "share")
HOW = """Return one JSON object, an order for a table program. You do not calculate; the program does.
"table": number of the table. "op": sum, average, count, max, min, difference, ratio or share.
"rows" and "columns": the names of the rows and columns that are needed, copied from the table. Leave "rows" out if all rows count.
Examples for another table (Shop | City | Workers | Rent | Tax, rows Rose, Lily, Mango):
How much more rent does Rose pay than Lily? {"table": 1, "op": "difference", "rows": ["Rose", "Lily"], "columns": ["Rent"]}
How much higher is the rent of Rose than its tax? {"table": 1, "op": "difference", "rows": ["Rose"], "columns": ["Rent", "Tax"]}
How much did the rent of Rose rise from the old list (table 2) to the new list (table 1)? {"table": 1, "minus_table": 2, "op": "difference", "rows": ["Rose"], "columns": ["Rent"]}
What does Rose pay in all, rent and tax? {"table": 1, "op": "sum", "rows": ["Rose"], "columns": ["Rent", "Tax"]}
How many workers are there in all shops? {"table": 1, "op": "sum", "columns": ["Workers"]}
What is the average rent? {"table": 1, "op": "average", "columns": ["Rent"]}
Which shop has the most workers? {"table": 1, "op": "max", "columns": ["Workers"]}
How many shops have more than 5 workers? {"table": 1, "op": "count", "columns": ["Workers"], "if": ">5"}
What percentage of all workers are at Rose? {"table": 1, "op": "share", "rows": ["Rose"], "columns": ["Workers"]}
How many times as high is the rent of Rose as that of Lily? {"table": 1, "op": "ratio", "rows": ["Rose", "Lily"], "columns": ["Rent"]}
How old is the owner of Rose? {"op": null}   (no table holds it)"""


def _list(x) -> list[str]:
    if x is None:
        return []
    if isinstance(x, dict):
        return [str(v) for v in x.values() if not isinstance(v, (dict, list))]
    return [str(v) for v in x if v not in (None, "")] if isinstance(x, list) else [str(x)]


def row_name(t: Table, i: int) -> str:
    """The cells of a row that name it: those before its first number, at least the first one."""
    r, out = t.rows[i], []
    for k, c in enumerate(r):
        if k and number(c) is not None:
            break
        if str(c).strip():
            out.append(str(c))
    return ", ".join(out[:2]) or str(r[0])


def _words(s: str) -> list[str]:
    return norm(s).split()


def find_columns(t: Table, name: str) -> list[int]:
    n = norm(name)
    full = [i for i, c in enumerate(t.columns) if norm(c) == n]
    part = full or [i for i, c in enumerate(t.columns) if n and set(_words(name)) <= set(_words(c))]
    return part


def find_rows(t: Table, name: str) -> list[int]:
    n = norm(name)
    names = [[norm(c) for c in r] for r in t.rows]
    full = [i for i, r in enumerate(names) if n in r or norm(row_name(t, i)) == n]
    if not full and " | " in name:  # several cells of a row, copied with the line between them
        return [i for i, r in enumerate(names) if all(norm(x) in r for x in name.split("|"))]
    short = lambda a, b: len(a) >= 3 and len(b) >= 3 and " " not in a + b and (a.startswith(b) or b.startswith(a)) and a.isalpha() and b.isalpha()  # noqa: E731
    return (full or [i for i in range(len(t.rows)) if n and set(_words(name)) <= set(_words(row_name(t, i)))]
            or [i for i, r in enumerate(names) if short(n, r[0])])  # January, Jan


def _lists(t: Table) -> str:
    return f"Rows: {'; '.join(dict.fromkeys(row_name(t, i) for i in range(len(t.rows))))}. Columns: {'; '.join(t.columns)}"


def pick(t: Table, order: dict) -> tuple[list[list[int]], list[int]]:
    """Row groups (one for each name) and columns that the order means."""
    rows, cols, wide = [], [], []
    for name in _list(order.get("rows")) + _list(order.get("columns")):
        if norm(name) in ("all", "all rows", "total of all rows"):
            continue
        c, r = find_columns(t, name), find_rows(t, name)
        if name in _list(order.get("rows")) and r:
            rows.append(r)
        elif len(c) == 1:
            cols += [c[0]] if c[0] not in cols else []
        elif c and not r:
            wide.append((name, c))
        elif r:
            rows.append(r)
        else:
            raise OrderError(f'"{name}" is neither a row nor a column of table {order.get("table") or 1}. {_lists(t)}')
    for name, c in wide:  # the head of several columns: fine if a more exact name was given too
        if not set(c) & set(cols):
            if len(c) == 2 and order.get("op") in ("difference", "ratio") or order.get("op") == "sum":
                cols += c
            else:
                raise OrderError(f'"{name}" stands over several columns: {"; ".join(t.columns[i] for i in c)}. Name one of them')
    numeric = [k for k in range(1, len(t.columns)) if sum(number(r[k]) is not None for r in t.rows) > len(t.rows) / 2]
    if not cols:
        if len(numeric) != 1:
            raise OrderError(f'"columns" is missing. Number columns: {"; ".join(t.columns[k] for k in numeric)}')
        cols = numeric
    if len(cols) > 1 and any(k not in numeric for k in cols):  # the name of the first column given along with the number column
        cols = [k for k in cols if k in numeric] or cols
    return rows, cols


def unit(column: str) -> str | None:
    """'Fee (Rs)' -> 'rs'"""
    m = re.search(r"\(([^)]*)\)", column)
    return norm(m.group(1)) if m else None


def _load(t: Table):
    con = duckdb.connect()
    con.execute("CREATE TABLE cells (r INTEGER, c INTEGER, v DOUBLE)")
    data = [(i, k, number(x)) for i, r in enumerate(t.rows) for k, x in enumerate(r) if number(x) is not None]
    if data:
        con.executemany("INSERT INTO cells VALUES (?, ?, ?)", data)
    return con


def run(order: dict, tables: list[Table]) -> Result:
    if not isinstance(order, dict):
        raise OrderError("The order must be one JSON object")
    op = str(order.get("op") or "").lower()
    if op not in OPS:
        raise OrderError(f'"op" must be one of {", ".join(OPS)}')

    def table(key):
        try:
            n = int(order.get(key) or 1)
            if n < 1:
                raise IndexError
            return tables[n - 1]
        except (IndexError, ValueError, TypeError):
            raise OrderError(f'"{key}" must be a number from 1 to {len(tables)}') from None

    t = table("table")
    rows, cols = pick(t, order)
    con, src = _load(t), [t.source]
    used: list[tuple[str, str]] = []  # (page, cell) of every number that enters

    def cell(tb: Table, i: int, k: int) -> float:
        v = number(tb.rows[i][k])
        if v is None:
            raise OrderError(f'{row_name(tb, i)}, {tb.columns[k]} is "{tb.rows[i][k]}", which is not a number')
        used.append((tb.source, str(tb.rows[i][k])))
        return v

    def one(g: list[int], what: str) -> int:
        if len(g) != 1:
            raise OrderError(f'"{what}" fits {len(g)} rows: {"; ".join(row_name(t, i) for i in g)}. Name one')
        return g[0]

    def done(value, facts, must) -> Result:
        r = Result(value, facts, must, "|".join(dict.fromkeys(src)), order)
        r.cells = used
        return r

    if op in ("difference", "ratio"):
        if order.get("minus_table") and order["minus_table"] != (order.get("table") or 1):
            t2 = table("minus_table")
            rows2, cols2 = pick(t2, order)
            if len(cols) != 1 or len(cols2) != 1 or len(rows) != 1 or len(rows2) != 1:
                raise OrderError("To compare two tables, name one row and one column")
            pair = [(t, one(rows[0], "rows"), cols[0]), (t2, rows2[0][0], cols2[0])]
            src.append(t2.source)
        elif len(cols) == 2 and len(rows) == 1:
            i = one(rows[0], "rows")
            u = [unit(t.columns[k]) for k in cols]
            if all(u) and u[0] != u[1]:
                raise OrderError(f'"{t.columns[cols[0]]}" and "{t.columns[cols[1]]}" have different units and cannot be compared. Name one column')
            pair = [(t, i, cols[0]), (t, i, cols[1])]
        elif len(rows) == 2 and len(cols) == 1:
            pair = [(t, one(g, "rows"), cols[0]) for g in rows]
        else:
            raise OrderError(f'"{op}" needs exactly two cells: two rows and one column, or one row and two columns. {_lists(t)}')
        x, y = (cell(*p) for p in pair)
        if op == "ratio" and not y:
            raise OrderError("Division by zero")
        v = con.execute("SELECT ? - ?" if op == "difference" else "SELECT ? / ?", [x, y]).fetchone()[0]
        old = [" in the older document" if len(src) > 1 and k else " in the newer document" if len(src) > 1 else "" for k in (0, 1)]
        facts = [f"{row_name(tb, i)}, {tb.columns[k]}{o}: {show(z)}." for (tb, i, k), z, o in zip(pair, (x, y), old)]
        facts.append(f"The first is {show(abs(v))} {'higher' if v > 0 else 'lower'} than the second." if op == "difference" else f"The first is {show(v)} times the second.")
        return done(v, facts, [show(abs(v))])

    chosen = [i for g in rows for i in g] or [i for i in range(len(t.rows)) if op in ("max", "min", "count", "sum", "average", "share") and not re.match(r"(grand )?total\b", norm(t.rows[i][0]))]
    chosen = list(dict.fromkeys(chosen))
    cond = str(order.get("if") or "").strip()
    if op == "count":
        m = re.match(r"^(>=|<=|>|<|=)?\s*(-?[\d,]*\.?\d+)$", cond)
        if cond and not m:
            raise OrderError('"if" must look like ">5"')
        if not cond:
            return done(float(len(chosen)), [f"Number of rows: {len(chosen)}.", f"They are: {'; '.join(row_name(t, i) for i in chosen)}."], [str(len(chosen))])
        if len(cols) != 1:
            raise OrderError("Name one column to count in")
        for i in chosen:
            cell(t, i, cols[0])
        got = [i for (i,) in con.execute(f"SELECT r FROM cells WHERE c = ? AND v {m.group(1) or '='} ? ORDER BY r", [cols[0], number(m.group(2))]).fetchall() if i in chosen]
        return done(float(len(got)), [f"Rows with {t.columns[cols[0]]} {cond}: {len(got)}."] + ([f"They are: {'; '.join(row_name(t, i) for i in got)}."] if got else []), [str(len(got))])
    if op in ("max", "min"):
        fn = "DESC" if op == "max" else "ASC"
        word = "largest" if op == "max" else "smallest"
        if len(rows) == 1 and len(rows[0]) == 1 and len(cols) != 1:  # which column is the largest in this row
            i, ks = rows[0][0], cols if len(cols) > 1 else [k for k in range(1, len(t.columns)) if number(t.rows[i][k]) is not None]
            for k in ks:
                cell(t, i, k)
            got = con.execute(f"SELECT c, v FROM cells WHERE r = ? AND c IN ({', '.join('?' * len(ks))}) ORDER BY v {fn}, c", [i, *ks]).fetchall()
            who = [t.columns[k] for k, v in got if v == got[0][1]]
        else:
            if len(cols) != 1:
                raise OrderError("Name one column to compare")
            if len(rows) == 1 and len(rows[0]) == 1:
                chosen = list(range(len(t.rows)))  # Patram gave its own guess as the row: all rows are compared
            for i in chosen:
                cell(t, i, cols[0])
            got = [x for x in con.execute(f"SELECT r, v FROM cells WHERE c = ? ORDER BY v {fn}, r", [cols[0]]).fetchall() if x[0] in chosen]
            who = [row_name(t, i) for i, v in got if v == got[0][1]]
        top = got[0][1]
        return done(", ".join(who), [f"The {word} {t.columns[cols[0]] if len(cols) == 1 else 'value'} is {show(top)}, for {' and '.join(who)}."],
                    [w for x in who for w in x.split(", ")[-1:]][:3])
    vals = [(i, k, cell(t, i, k)) for i in chosen for k in cols]
    if not vals:
        raise OrderError("No cell fits")
    where = f"r IN ({', '.join('?' * len(chosen))}) AND c IN ({', '.join('?' * len(cols))})"
    args = [*chosen, *cols]
    names = " and ".join(t.columns[k] for k in cols)
    said = "; ".join(f"{row_name(t, i)}{', ' + t.columns[k] if len(cols) > 1 else ''}: {show(v)}" for i, k, v in vals) if len(vals) <= 8 else f"{len(vals)} values"
    if op == "share":
        if not rows or len(cols) != 1:
            raise OrderError('"share" needs the rows of the part and one column')
        every = [i for i in range(len(t.rows)) if not re.match(r"(grand )?total\b", norm(t.rows[i][0]))]
        whole = sum(cell(t, i, cols[0]) for i in every)
        if not whole:
            raise OrderError("The whole is zero")
        part = con.execute(f"SELECT sum(v) FROM cells WHERE {where}", args).fetchone()[0]
        v = con.execute("SELECT ? / ? * 100", [part, whole]).fetchone()[0]
        return done(v, [f"{names} for {'; '.join(row_name(t, i) for i in chosen)}: {show(part)}.", f"{names} of all rows: {show(whole)}.", f"Share: {v:.1f} per cent."], [f"{v:.1f}"])
    v = con.execute(f"SELECT {'sum' if op == 'sum' else 'avg'}(v) FROM cells WHERE {where}", args).fetchone()[0]
    return done(v, [f"{names}: {said}.", f"{'Together' if op == 'sum' else 'Average'}: {show(v)}."], [show(v)])

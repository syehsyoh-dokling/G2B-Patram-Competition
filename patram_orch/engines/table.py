"""Table engine: the table Patram read is loaded into DuckDB and queried with SQL.

Column and row names are checked against the table first, and values go in as
query parameters, so the model's text never becomes SQL.
"""
from __future__ import annotations

import re

import duckdb

from ..contract import EngineResult, ReadOut


class EngineError(ValueError):
    pass


_NUM = re.compile(r"^\(?-?[\d,]*\.?\d+\)?%?$")


def parse_number(cell: str | None) -> float | None:
    """'1,234' -> 1234, '(56)' -> -56 (accounting negative), '12%' -> 12, '-' -> None."""
    if cell is None:
        return None
    c = cell.strip().replace("$", "").replace("₹", "").replace(" ", "")
    if c in ("", "-", "—", "–", "n/a", "N/A"):
        return None
    if not _NUM.match(c):
        return None
    neg = c.startswith("(") and c.endswith(")")
    c = c.strip("()").rstrip("%").replace(",", "")
    v = float(c)
    return -v if neg else v


def _match(name: str, options: list[str]) -> str:
    norm = lambda s: re.sub(r"\s+", " ", s).strip().lower()
    hits = [o for o in options if norm(o) == norm(name)]
    if len(hits) != 1:
        raise EngineError(f"{name!r} matches {len(hits)} of {options}")
    return hits[0]


def run(read: ReadOut) -> EngineResult:
    if not read.table or not read.aggregate:
        raise EngineError("table task without a table or an aggregate")
    headers = list(read.table[0].keys())
    label_col = headers[0]
    col = _match(read.aggregate.column, headers[1:])
    labels = [r.get(label_col, "") for r in read.table]
    wanted = [_match(r, labels) for r in read.aggregate.rows] if read.aggregate.rows else labels

    con = duckdb.connect()
    con.execute("CREATE TABLE t (idx INTEGER, label VARCHAR, v DOUBLE)")
    rows = []
    for i, r in enumerate(read.table):
        rows.append((i, r.get(label_col, ""), parse_number(r.get(col))))
    con.executemany("INSERT INTO t VALUES (?, ?, ?)", rows)

    # Keep the order the question gives (matters for diff, pct_change, ratio).
    sel = con.execute(
        "SELECT label, v FROM t WHERE list_contains(?, label) ORDER BY list_position(?, label)",
        [wanted, wanted],
    ).fetchall()
    if any(v is None for _, v in sel):
        raise EngineError(f"non-numeric cell in {col!r} for rows {[l for l, v in sel if v is None]}")
    if not sel:
        raise EngineError("no rows selected")
    vals = [v for _, v in sel]
    op = read.aggregate.op
    if op in ("diff", "pct_change", "ratio") and len(vals) != 2:
        raise EngineError(f"{op} needs exactly 2 rows, got {len(vals)}")

    sql = {
        "sum": "SELECT sum(v) FROM s",
        "avg": "SELECT avg(v) FROM s",
        "min": "SELECT min(v) FROM s",
        "max": "SELECT max(v) FROM s",
        "count": "SELECT count(v) FROM s",
        "diff": "SELECT (SELECT v FROM s WHERE o=1) - (SELECT v FROM s WHERE o=2)",
        "pct_change": "SELECT ((SELECT v FROM s WHERE o=1) - (SELECT v FROM s WHERE o=2)) / (SELECT v FROM s WHERE o=2) * 100",
        "ratio": "SELECT (SELECT v FROM s WHERE o=1) / (SELECT v FROM s WHERE o=2)",
    }[op]
    con.execute("CREATE TABLE s (o INTEGER, v DOUBLE)")
    con.executemany("INSERT INTO s VALUES (?, ?)", [(i + 1, v) for i, v in enumerate(vals)])
    (value,) = con.execute(sql).fetchone()
    if value is None:
        raise EngineError("query returned no value")

    steps = [f"column {col!r}, rows {[l for l, _ in sel]}", f"values {vals}", f"{op} -> {value}"]
    # Cross-check the same result in plain Python, so a SQL mistake cannot pass silently.
    py = {"sum": sum(vals), "avg": sum(vals) / len(vals), "min": min(vals), "max": max(vals),
          "count": float(len(vals))}.get(op)
    if op == "diff":
        py = vals[0] - vals[1]
    elif op == "pct_change":
        py = (vals[0] - vals[1]) / vals[1] * 100
    elif op == "ratio":
        py = vals[0] / vals[1]
    return EngineResult(
        engine="duckdb",
        value=float(value),
        unit="percent" if op == "pct_change" else None,
        steps=steps,
        constraints=["sql_result == python_result"],
        constraint_values={"sql_result": float(value), "python_result": float(py)},
    )

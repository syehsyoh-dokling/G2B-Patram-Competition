"""The Playground's own words and arithmetic, written again in Python, so that a workflow can be tried through the API as it will run there.

Read on 27 December 2026 from the log of a run (the question that Patram got) and from the behaviour of the Check block. What matters most:

  a value that was not read is unknown, and a comparison with it is unknown too. "false && unknown" is false, "true || unknown" is true, anything else unknown.
  So one look without an answer made a formula unknown, although the two other looks agreed. first(a, b) gives the first value that was read.
  a check whose formula is unknown is marked for a person, whatever its severity.
  two values are the same if their numbers or dates are the same; codes are compared without spaces, dashes, dots and slashes.

Only our own workflow files are worked out here. Functions that they do not use are left out.
"""
from __future__ import annotations

import math
import re
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rules as gst  # noqa: E402

KIND = {"str": "text", "code": "a code written with no spaces", "date": "a date written DD/MM/YYYY", "num": "a number",
        "money": "an amount as a plain number, with no currency sign or commas", "bool": "true or false"}
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")


def question(block: dict) -> str:
    fields = ", ".join(f"{f['key']} ({KIND[f['kind']]}{'; ' + f['hint'] if f['hint'] else ''})" for f in block["fields"])
    return ("Read these fields from the page and reply with JSON only, using exactly these keys: " + fields +
            ". Use null for anything that is not on the page.")


# ---------- values ----------
def empty(v) -> bool:
    return v is None or isinstance(v, str) and not v.strip()


def value(v, kind: str):
    """A value of Patram's answer as the Playground keeps it."""
    if empty(v) or isinstance(v, (list, dict)):
        return None
    if kind == "bool":
        return v if isinstance(v, bool) else str(v).strip().lower() == "true"
    if kind in ("num", "money"):
        return number(v)
    if kind == "code":
        return re.sub(r"[\s-]+", "", str(v)).upper()
    return str(v).strip()


def day(v) -> int | None:
    t = str(v or "").strip()
    try:
        if m := re.fullmatch(r"(\d{1,2})([/.-])(\d{1,2})\2(\d{4})", t):
            return date(int(m[4]), int(m[3]), int(m[1])).toordinal()
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t):
            return date(int(m[1]), int(m[2]), int(m[3])).toordinal()
        if m := re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?[\s-]+([A-Za-z]{3,9})\.?,?[\s-]+(\d{4})", t):
            n = next((k for k, x in enumerate(MONTHS, 1) if x.startswith(re.sub("^sept$", "sep", m[2].lower()))), None)
            return date(int(m[3]), n, int(m[1])).toordinal() if n else None
    except ValueError:
        pass
    return None


def number(v, loose: bool = False) -> float | None:
    if isinstance(v, bool) or empty(v):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if (d := day(v)) is not None:
        return float(d)
    t = re.sub(r"\s*(inr|rs\.?|₹)$", "", re.sub(r"^\s*(inr|rs\.?|₹)\s*", "", str(v).strip(), flags=re.I), flags=re.I)
    m = re.fullmatch(r"\(?-?\d[\d,]*(\.\d+)?\s*%?\)?", t) or (re.search(r"-?\d[\d,]*(\.\d+)?", t) if loose else None)
    return float(re.sub(r"[^\d.-]", "", m[0])) if m else None


def same(a, b) -> bool:
    x, y = number(a), number(b)
    if x is not None and y is not None:
        return abs(x - y) < 0.005
    coded = lambda v: isinstance(v, str) and number(v) is None and any(re.search(r"\d", t) and re.search(r"[A-Za-z\-./]", t.rstrip(",.;:)")) for t in v.split())  # noqa: E731
    if coded(a) or coded(b):
        bare = lambda v: re.sub(r"[\s\-./]+", "", str(v).upper())  # noqa: E731
        return bare(a) != "" and bare(a) == bare(b)
    plain = lambda v: re.sub(r"\s+", " ", str(v).lower() if not isinstance(v, bool) else str(v).lower()).strip()  # noqa: E731
    return plain(a) == plain(b)


def true(v) -> bool:
    return v is True or isinstance(v, (int, float)) and not isinstance(v, bool) and v != 0 or isinstance(v, str) and v.strip().lower() in ("true", "yes")


# ---------- formulas ----------
TOKEN = re.compile(r"""\s*(?:(\d+(?:\.\d+)?)|("[^"]*"|'[^']*')|([A-Za-z_@][A-Za-z0-9_@]*(?:\.[A-Za-z0-9_]+)*)|(<=|>=|==|!=|&&|\|\||[-+*/(),<>!]))""")
LEVELS = [("||",), ("&&",), ("<", "<=", ">", ">=", "==", "!="), ("+", "-"), ("*", "/")]


@lru_cache(maxsize=4096)
def parse(calc: str):
    """The formula as nested tuples."""
    toks, at = [], 0
    while calc[at:].strip() if at > len(calc) - 40 else True:
        m = TOKEN.match(calc, at)
        if not m:
            raise ValueError(f"cannot be read at {calc[at:at + 20]!r}")
        toks.append((m.lastindex, m[m.lastindex]))
        at = m.end()
    pos = 0

    def level(n: int):
        nonlocal pos
        if n == len(LEVELS):
            return atom()
        left = level(n + 1)
        while pos < len(toks) and toks[pos][0] == 4 and toks[pos][1] in LEVELS[n]:
            op = toks[pos][1]
            pos += 1
            left = ("op", op, left, level(n + 1))
        return left

    def atom():
        nonlocal pos
        kind, t = toks[pos]
        pos += 1
        if t == "(" and kind == 4:
            out = level(0)
            pos += 1
            return out
        if kind == 4:
            return ("call", "not", (atom(),)) if t == "!" else ("op", "-", ("is", 0.0), atom())
        if kind == 1:
            return ("is", float(t))
        if kind == 2:
            return ("is", t[1:-1])
        if t.lower() in ("true", "false", "null"):
            return ("is", {"true": True, "false": False, "null": None}[t.lower()])
        if pos < len(toks) and toks[pos] == (4, "("):
            pos += 1
            args = []
            while toks[pos] != (4, ")"):
                args.append(level(0))
                if toks[pos] == (4, ","):
                    pos += 1
            pos += 1
            return ("call", t.lower(), tuple(args))
        return ("get", t)

    out = level(0)
    assert pos == len(toks), calc[:60]
    return out


def call(name: str, a: list):
    v = a[0] if a else None
    if name == "if":
        return None if v is None else a[1] if true(v) else a[2]
    if name == "not":
        return None if v is None else not true(v)
    if name == "first":
        return next((x for x in a if not empty(x)), None)
    if name == "has":
        return not empty(v) and any(str(w).lower() in str(v).lower() for w in a[1:] if not empty(w))
    if name == "days":
        x, y = day(a[0]), day(a[1])
        return None if x is None or y is None else float(y - x)
    if empty(v):
        return None
    if name in ("abs", "ceil"):
        x = number(v, True)
        return None if x is None else float(abs(x) if name == "abs" else math.ceil(x))
    if name == "mid":
        t, k = re.sub(r"\s+", "", str(v)), max(1, int(a[1]))
        return t[k - 1:k - 1 + int(a[2])]
    if name == "digits":
        return re.sub(r"\D+", "", str(v))
    if name == "upper":
        return str(v).upper()
    if name == "valid":
        return gst.gstin_ok(re.sub(r"[\s-]", "", str(v)).upper())
    raise ValueError(f"function {name} is not known here")


def evaluate(calc: str, values: dict):
    done: dict = {}

    def go(n):
        if n[0] == "is":
            return n[1]
        if n in done:
            return done[n]
        if n[0] == "get":
            v = values.get(n[1])
            out = None if isinstance(v, str) and v == "" else v
        elif n[0] == "call":
            out = call(n[1], [go(x) for x in n[2]])
        else:
            op, a, b = n[1], go(n[2]), go(n[3])
            if op == "&&":
                out = False if any(x is not None and not true(x) for x in (a, b)) else None if a is None or b is None else True
            elif op == "||":
                out = True if true(a) or true(b) else None if a is None or b is None else False
            elif a is None or b is None:
                out = None
            elif op in ("==", "!="):
                out = same(a, b) == (op == "==")
            else:
                x, y = number(a, True), number(b, True)
                if x is None or y is None or op == "/" and y == 0:
                    out = None
                else:
                    out = {"+": lambda: x + y, "-": lambda: x - y, "*": lambda: x * y, "/": lambda: x / y, "<": lambda: x < y, "<=": lambda: x <= y,
                           ">": lambda: x > y, ">=": lambda: x >= y}[op]()
        done[n] = out
        return out
    return go(parse(calc))


def run_checks(flow: dict, values: dict) -> dict:
    out, values = {"failed": [], "flagged": []}, dict(values)
    for b in flow["blocks"]:
        for r in b.get("rules", []):
            got = evaluate(r["calc"], values)
            if "key" in r:
                values[f"{b['id']}.{r['key']}"] = got
            if r["op"] == "present":
                good, unknown = not empty(got), False
            else:
                good, unknown = not empty(got) and same(got, r["value"]), empty(got)
            if not good:
                out["failed" if r["severity"] == "fail" and not unknown else "flagged"].append(r["label"])
    out["outcome"] = "HOLD" if out["failed"] else "PERSON" if out["flagged"] else "GO"
    return out

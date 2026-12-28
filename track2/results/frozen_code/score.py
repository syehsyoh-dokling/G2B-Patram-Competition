"""Scoring against the gold answers. Fixed before the first run on the test questions."""
from __future__ import annotations

import random
import re

from .words import dates, numbers, words

NOT_FOUND = "not found"


def alternative_ok(alt: str, answer: str) -> bool:
    """Is this accepted alternative in the answer? Dates by day and month, numbers by value, text by whole words."""
    gold_dates = dates(alt)
    if gold_dates:
        return gold_dates <= dates(answer)
    if re.fullmatch(r"[\d,.:]+", alt):
        return set(numbers(alt.replace(":", "."))) <= set(numbers(answer.replace(":", ".")))
    a, b = words(alt, keep_stop=True), words(answer, keep_stop=True)
    return any(b[i:i + len(a)] == a for i in range(len(b) - len(a) + 1))


def correct(q: dict, answer: str | None) -> bool:
    """A question outside the corpus is right only if nothing is answered. Otherwise every group needs one accepted alternative,
    and an answer that throws in many other numbers is wrong (it lists the table instead of answering)."""
    if not q["must"]:
        return answer is None
    if answer is None:
        return False
    if not all(any(alternative_ok(a, answer) for a in g) for g in q["must"]):
        return False
    known = set(numbers(" ".join(a for g in q["must"] for a in g))) | set(numbers(q["question"]))
    return len(set(numbers(answer)) - known) <= 3


def rates(rows: list[dict]) -> dict:
    """rows: one per question, with q, answer, cited (page ids), and ranked (page ids)."""
    out = {}
    yes = [r for r in rows if r["q"]["must"]]
    no = [r for r in rows if not r["q"]["must"]]
    if yes:
        out["answer accuracy"] = sum(r["ok"] for r in yes) / len(yes)
        out["right with right page"] = sum(r["ok"] and r["cite_ok"] for r in yes) / len(yes)
        said = [r for r in yes if r["answer"] is not None]
        out["citation accuracy"] = sum(r["cite_ok"] for r in said) / len(said) if said else 0.0
        out["wrongly 'not found'"] = sum(r["answer"] is None for r in yes) / len(yes)
    if no:
        out["right 'not found'"] = sum(r["answer"] is None for r in no) / len(no)
        out["made-up answers"] = sum(r["answer"] is not None for r in no) / len(no)
    out["silent errors"] = sum(r["answer"] is not None and not r["ok"] for r in rows) / len(rows)
    out["all right"] = sum(r["ok"] for r in rows) / len(rows)
    return out


def mark(q: dict, answer: str | None, cited: list[str]) -> dict:
    """cite_ok: at least one cited page is a gold page and no cited page is from another document."""
    gold = set(q["pages"])
    docs = {p.rsplit("-", 1)[0] for p in gold}
    cite_ok = bool(gold & set(cited)) and all(p.rsplit("-", 1)[0] in docs for p in cited)
    return dict(q=q, answer=answer, cited=cited, ok=correct(q, answer), cite_ok=cite_ok)


def retrieval(rows: list[tuple[dict, list[str]]]) -> dict:
    """rows: (question, ranked pages). For a question that needs two pages, recall is the share of them found."""
    n = len(rows)
    rec = lambda k: sum(len(set(q["pages"]) & set(r[:k])) / len(set(q["pages"])) for q, r in rows) / n
    first = lambda q, r: next((1 / i for i, p in enumerate(r, 1) if p in q["pages"]), 0.0)
    return {"hit@1": sum(bool(r) and r[0] in q["pages"] for q, r in rows) / n, "recall@1": rec(1), "recall@3": rec(3),
            "MRR": sum(first(q, r) for q, r in rows) / n}


def cluster(q: dict) -> str:
    """The unit that is drawn again in the bootstrap: the document family of the gold page; a question without one stands alone."""
    return q["family"] if q["pages"] else q["id"]


def bootstrap(rows: list, stat, unit, n: int = 2000, seed: int = 7) -> tuple[float, float]:
    """95% interval of stat(rows) when whole documents are drawn with replacement."""
    groups: dict[str, list] = {}
    for r in rows:
        groups.setdefault(unit(r), []).append(r)
    keys, rng, vals = sorted(groups), random.Random(seed), []
    for _ in range(n):
        s = [r for k in rng.choices(keys, k=len(keys)) for r in groups[k]]
        v = stat(s)
        if v is not None:
            vals.append(v)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]

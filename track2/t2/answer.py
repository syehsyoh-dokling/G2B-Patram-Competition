"""Answer a question from the pages that were found, cite the page, and let code decide whether the answer may be given."""
from __future__ import annotations

import ast
import operator
import re

from . import reading
from .library import Library, loads
from .words import _WORDS, hindi_numbers, number, numbers, numbers_said, word_pairs, words

RULE = ('Return JSON: {"answer": "...", "pages": [1], "evidence": "..."}. "answer" is short, with its unit. "pages" lists the numbers of '
        'the pages that give it. "evidence" is copied word for word from those pages. If the pages do not give the answer, return '
        '{"answer": null, "pages": [], "evidence": null}.')
# the same with room for a sum: Patram names the numbers, code does the arithmetic
RULE_SUM = ('Return JSON: {"answer": "...", "calculation": null, "pages": [1], "evidence": "..."}. "answer" is short, with its unit. "pages" lists '
            'the numbers of the pages that give it. "evidence" is copied word for word from those pages. If a rule on a page changes the '
            'printed amount for this question (half, double, a percentage, a limit), do not work it out: write the formula with the printed '
            'numbers in "calculation", for example "800 * 25 / 100". If the pages do not give the answer, return '
            '{"answer": null, "calculation": null, "pages": [], "evidence": null}.')
_TWO = re.compile(r",?\s+and\s+(?=((by|within|at|for|during|in|on|from|to)\s+)?(how|what|when|which|who|where)\b)", re.I)
LOOK = '{q}\nAnswer in a few words from this page only. If the page does not give the answer, write "not on this page".'
_NONE = re.compile(r"^\W*(null|none|n/?a|not (found|given|stated|mentioned|available|specified|on th).*|.*\b(does|do) not (give|state|mention|say|contain|provide|"
                   r"specify).*|(no|i can.?t) (answer|information).*)?\W*$", re.I | re.S)
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def prompt(question: str, texts: list[str] | None, n: int, rule: str = RULE) -> str:
    if texts is None:
        shown = f"The {n} images are pages 1 to {n}. Answer from these pages only." if n > 1 else "The image is page 1. Answer from this page only."
        return f"{shown}\nQuestion: {question}\n{rule}"
    body = "\n\n".join(f"=== Page {i} ===\n{t}" for i, t in enumerate(texts, 1))
    return f"{body}\n\nAnswer from these pages only.\nQuestion: {question}\n{rule}"


def calculate(text) -> tuple[float, list[str]] | None:
    """Value and numbers of a formula made of numbers and + - * / ( ) only; None if it is anything else or has no operator."""
    t = re.sub(r"(?<=\d),(?=\d)", "", str(text or "")).replace("×", "*").replace("%", "/100")
    t = re.sub(r"(?i)\brs\.?\s*", "", t).split("=")[0].strip()
    used: list[str] = []

    def ev(n):
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            used.append(number(f"{n.value}"))
            return n.value
        raise ValueError

    try:
        v = ev(ast.parse(t, mode="eval").body)
    except (ValueError, SyntaxError, ZeroDivisionError):
        return None
    return (v, used) if len(used) > 1 else None


def parse(text: str, pages: list[str]) -> dict:
    """answer (None = not found), cited pages, evidence, and the numbers behind a calculation."""
    o = loads(text)
    if not isinstance(o, dict):
        t = text.strip().strip('"')
        return dict(answer=None if _NONE.match(t) else t, cited=[], evidence="")
    a = o.get("answer")
    if isinstance(a, (list, dict)):
        a = "; ".join(f"{k}: {v}" for k, v in a.items()) if isinstance(a, dict) else ", ".join(map(str, a))
    a = None if a is None or _NONE.match(str(a)) else str(a)
    nums = [int(x) for x in re.findall(r"\d+", str(o.get("pages") or o.get("page") or ""))]
    ev = o.get("evidence")
    ev = " ".join(map(str, ev)) if isinstance(ev, list) else str(ev or "")
    out = dict(answer=a, cited=[], evidence=ev)
    c = calculate(o.get("calculation"))
    if c:
        unit = "Rs " if re.search(r"(?i)\brs\b|₹|rupee", f"{a} {ev}") else ""
        out |= dict(answer=f"{unit}{c[0]:,.2f}".removesuffix(".00"), used=c[1], formula=str(o["calculation"]))
    if out["answer"]:
        out["cited"] = [pages[i - 1] for i in dict.fromkeys(nums) if 1 <= i <= len(pages)]
    return out


def quoted_on(evidence: str, text: str) -> float:
    """Share of the quoted words that stand on a page."""
    ev, have = words(evidence, keep_stop=True), set(words(text, keep_stop=True))
    return sum(w in have for w in ev) / len(ev) if ev else 0.0


def repair_citation(r: dict, page_text: dict[str, str]) -> dict:
    """Patram sometimes quotes the right line but names the wrong page number. If the quote is not on the cited page and stands on
    exactly one other page that was shown, code cites that one."""
    if r["answer"] and r["evidence"] and max((quoted_on(r["evidence"], page_text[p]) for p in r["cited"]), default=0) < 0.8:
        full = [p for p, t in page_text.items() if quoted_on(r["evidence"], t) >= 0.95]
        if len(full) == 1:
            return r | dict(cited=full)
        if re.search("[\u0900-\u097f]", r["evidence"]):  # Hindi is spelled in several ways, so the page that clearly fits best counts
            best = sorted(((quoted_on(r["evidence"], t), p) for p, t in page_text.items()), reverse=True)
            if best[0][0] >= 0.8 and (len(best) == 1 or best[1][0] < best[0][0] - 0.2):
                return r | dict(cited=[best[0][1]])
    return r


def check(question: str, r: dict, page_text: dict[str, str]) -> str:
    """'' if the answer may be given, else the reason why not. page_text: everything read from each shown page."""
    if r["answer"] is None:
        return "Patram found no answer"
    if not r["cited"]:
        return "no page was cited"
    text = " ".join(page_text[p] for p in r["cited"])
    ev = words(r["evidence"], keep_stop=True)
    if not ev:
        return "no evidence was quoted"
    have = set(words(" ".join(page_text.values()) if r.get("used") else text, keep_stop=True))
    if sum(w in have for w in ev) < 0.8 * len(ev):
        return "the quoted words are not on the cited page"
    if r.get("used"):
        printed = numbers_said(" ".join(page_text.values())) | numbers_said(question) | {"100"}
        bad = [n for n in r["used"] if n not in printed]
        return f"the number {bad[0]} in the calculation is not on the page" if bad else ""
    on_page = numbers_said(text) | numbers_said(question)
    for n in numbers(r["answer"]):
        if n not in on_page:
            return f"the number {n} is not on the cited page"
    if not numbers(r["answer"]):
        aw = set(words(r["answer"]))
        said = numbers_said(r["answer"])
        if said and said & on_page and re.search("[\u0900-\u097f]", text):
            return ""  # "twenty four hours" for a Hindi page with the Hindi word for 24
        if aw and not aw & have and not aw <= {"yes", "no", "not"}:
            return "the answer is not on the page"
    return ""


def agree(a: str, b: str) -> bool:
    """Do two answers say the same? Numbers decide if there are any, else the words."""
    digits = lambda t: set(numbers(t)) | {_WORDS[w] for w in re.findall(r"[a-z]+", t.lower()) if w in _WORDS} | word_pairs(t) | hindi_numbers(t)
    na, nb = digits(a), digits(b)
    if na and nb:
        return na <= nb or nb <= na
    wa, wb = set(words(a, keep_stop=True)), set(words(b, keep_stop=True))
    return bool(wa & wb) and len(wa & wb) >= 0.5 * min(len(wa), len(wb))


class Answerer:
    """by    'image' (Patram looks at the pages, all at once), 'image1' (one after the other until one answers) or a reading
             ('ocr', 'md', ...: Patram gets only the text)
    versions  prefer the circular now in force        steps  two-part questions are split, sums are done by code
    gate      checks in code                          look   the answer must be seen again on the image of the cited page"""

    def __init__(self, lib: Library, find: dict, by: str, k: int = 3, versions=False, steps=False, gate=False, look=False):
        self.lib, self.find, self.by, self.k = lib, find, by, k
        self.versions, self.steps, self.gate, self.look = versions, steps, gate, look

    def pages(self, en: str) -> list[str]:
        ranked = self.lib.search(en, **self.find)
        return self.lib.current(en, ranked) if self.versions else ranked

    def parts(self, q: dict) -> list[str]:
        """The question in English, cut in two where a second question begins ('..., and how long is it?'). The second part keeps the
        first one behind it, because it often says only 'it'. (Asked to split, Patram changed the questions, so code does it.)"""
        en = self.lib.english(q)
        cut = _TWO.search(en) if self.steps else None
        if not cut:
            return [en]
        one, two = en[:cut.start()].rstrip(" ,?") + "?", en[cut.end():]
        return [one, f"{two[0].upper()}{two[1:]} (This follows the question: {one})"]

    def plan(self, q: dict) -> list[tuple[str, list[str]]]:
        return [(en, self.pages(en)) for en in self.parts(q)]

    def __call__(self, q: dict, plan=None) -> dict:
        plan = plan or self.plan(q)
        done = [self.one(q, en, ranked) for en, ranked in plan]
        if len(done) == 1:
            return done[0]
        lost = [f"{en} ({r['why'] or 'not found'})" for (en, _), r in zip(plan, done) if r["answer"] is None]
        join = lambda k: list(dict.fromkeys(p for r in done for p in r[k]))
        return dict(answer=None if lost else "; ".join(r["answer"] for r in done), cited=[] if lost else join("cited"), shown=join("shown"),
                    evidence=" ... ".join(r["evidence"] for r in done), why="; ".join(lost), seconds=sum(r["seconds"] for r in done),
                    held="; ".join(str(r["answer"] or r.get("held")) for r in done) if lost else None)

    def one(self, q: dict, en: str, ranked: list[str]) -> dict:
        shown = ranked[:self.k]
        if self.steps and shown:  # the rule that changes a fee is often on the next page: add the rest of the first document, up to 6 pages
            shown = list(dict.fromkeys(shown + self.lib.docs[self.lib.doc_of[shown[0]]]["pages"]))[:6]
        m, note = self.lib.model, dict(kind="answer", q=q["id"], by=self.by)
        if not shown:
            return dict(answer=None, cited=[], evidence="", why="nothing was found", shown=[], seconds=0.0)
        rule = RULE_SUM if self.steps else RULE
        if self.by == "image1":
            secs = 0.0
            for p in shown:
                x = m.ask([self.lib.path(p)], prompt(en, None, 1, rule), 400, note=note | dict(pages=[p]))
                secs += x["seconds"]
                r = parse(x["text"], [p])
                if r["answer"] is not None:
                    r["cited"] = [p]
                    break
        else:
            texts = None if self.by == "image" else [reading.unfence(self.lib.read(self.by, p)) for p in shown]
            x = m.ask([self.lib.path(p) for p in shown] if texts is None else [], prompt(en, texts, len(shown), rule), 400, note=note | dict(pages=shown))
            secs, r = x["seconds"], parse(x["text"], shown)
        r |= dict(why="", shown=shown, seconds=secs)
        if self.gate:
            text = {p: "\n".join(reading.plain(h, self.lib.read(h, p)) for h in ("md+el", "html")) for p in shown}
            r = repair_citation(r, text)
            r["why"] = check(en, r, text)
        if self.look and not r["why"] and not r.get("used"):
            seen = []
            for p in r["cited"][:2]:
                v = m.ask([self.lib.path(p)], LOOK.format(q=en), 80, note=dict(kind="look", q=q["id"], mock=r["answer"]))
                r["seconds"] += v["seconds"]
                seen.append(v["text"].strip())
            if not any(agree(r["answer"], s) for s in seen if not _NONE.match(s)):
                r["why"] = f"looking at the page itself, Patram says: {' / '.join(seen)[:120]}"
        if r["why"]:
            r |= dict(held=r["answer"], answer=None, cited=[])
        return r

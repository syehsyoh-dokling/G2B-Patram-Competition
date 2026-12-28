"""System M: L (table engine, checks, a look at the cited page) with five repairs for what went wrong in the main test.

  Hindi        A question in Hindi is asked in several ways: translated, in the asker's own words with the meaning of each word, and written again by Patram with
               the words of the pages that were found. Two searches look for the pages. An answer is given only if at least three of the six ways agree (code compares).
  two things   "What is the fee and the monthly charge ...?" is asked as two questions, not only "..., and how long is it?".
  a rule       Patram is asked about each sentence on the same document that can change an amount (doubled, half, 15 per cent more, at most 2 hectares): does it
               hold here? It must say so twice, in two wordings, and code works out the amount from printed numbers.
  third reader  When the text and the picture of the page give different answers, Patram reads the page a third time, from its JSON reading. It is given if this third voice
               agrees with the text.
  corrections  A corrigendum corrects a circular; it does not replace it, whatever the document card says.

The modules measured before (answer.py, library.py, table_engine.py, shelf.py) are unchanged.
"""
from __future__ import annotations

import re
import threading
from concurrent.futures import ThreadPoolExecutor

from . import answer as A
from . import reading
from .library import Bm25, loads
from .shelf import ShelfAnswerer
from .table_engine import TableAnswerer
from .words import index_text, number, numbers

WORDS = "Write the English meaning of each word of this question, in the same order, separated by commas. Write nothing else.\n{}"
SIMPLE = "A citizen asks an office this question in Hindi. Write it in simple English. Keep every name, unit and number. Write only the question.\n{}"
IN_HINDI = "Translate this page to Hindi. Keep every number.\n\n{}"
CONTEXT = ("{pages}\n\nA citizen asks about these pages in Hindi. Write the question in English with the words that these pages use. Write only the question.\n"
           "Hindi question: {q}\nWord by word: {w}")
NEED = 3  # of six ways
CORRECTION = re.compile(r"corrig|errat|addend|correction|शुद्धि", re.I)
AND_THE = re.compile(r"^((?:what|how much|how many|which) (?:is|are|was|were)) (the .+?),? and (the .+?)\?$", re.I)
CHANGES = re.compile(r"\b(doubled?|twice|half|halved|per ?cent (?:more|less|higher|lower|extra|of)|limited to|not more than|at most|up to|maximum|reduced|free|extra|additional|"
                     r"times the|one[- ](?:half|third|quarter|fourth))\b", re.I)
APPLIES = ('Question: {q}\nPrinted amount: {a}\nRule on the same document: "{r}"\nDoes this rule change the amount for exactly the case in the question? '
           'Return JSON: {{"applies": true or false, "calculation": "..."}}. "calculation" is a formula with the printed numbers, for example "800 * 2" or '
           '"800 * 25 / 100", or null.')
CASE = 'Rule: "{r}"\nCase: {q}\nDoes the case fulfil the condition of the rule? Answer yes or no.'


def formula(text) -> tuple[float, list[str]] | None:
    """answer.calculate, also for '17,000 Rs/ha * 2 ha'."""
    t = re.sub(r"[^\W\d_]+\.?(?:/[^\W\d_]+\.?)*", " ", str(text or "")) if re.search(r"\d", str(text or "")) else text
    return A.calculate(text) or A.calculate(t)


def printed(n: str, have: set[str]) -> bool:
    """Is a number of a formula on the pages? 1.15 is, if 15 per cent is; 2 is, if something is doubled (numbers_said)."""
    if n in have:
        return True
    x = float(n)
    return any(number(f"{v:.6f}") in have for v in ((x - 1) * 100, (1 - x) * 100, x * 100) if 0 < v <= 100)


def link(cards: dict[str, dict], lib) -> None:
    """A corrigendum does not replace what it corrects."""
    for old, new in list(lib.newer.items()):
        c = cards[new]
        if CORRECTION.search(f"{c.get('title') or ''} {c.get('document_number') or ''}"):
            del lib.newer[old]
            lib.fixes.setdefault(old, []).append(new)


def vote(answers: list[str | None], need: int = NEED) -> int | None:
    """Which answer do at least `need` of the ways give? -> its place, or None"""
    n = [sum(a is not None and b is not None and A.agree(a, b) for b in answers) for a in answers]
    best = max(range(len(n)), key=lambda i: (n[i], -i), default=None)
    return best if best is not None and n[best] >= need else None


class CarefulAnswerer(TableAnswerer):
    """The same interface as the other answerers. `base` answers when nothing here applies."""

    hindi_finds = (("words",), ("simple", "words", "hindi pages"))
    rules = True

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        link(self.lib.cards, self.lib)
        self._hindi, self._one = None, threading.Lock()  # DuckDB takes one search at a time

    # ------------------------------------------------------------ two things in one question
    def parts(self, q: dict) -> list[str]:
        out = super().parts(q)
        m = AND_THE.match(out[0]) if len(out) == 1 and self.steps else None
        if not m or len(m[3].split()) < 3 or re.search(r"\b(between|both|sum|total|difference|together|combined|in all)\b", out[0], re.I):
            return out
        one = f"{m[1]} {m[2]}?"
        return [one, f"{m[1]} {m[3]}? (This follows the question: {one})"]

    # ------------------------------------------------------------ Hindi
    def ways(self, q: dict) -> dict[str, str]:
        ask = lambda t, how: self.lib.model.ask([], t.format(q["question"]), 120, note=dict(kind="translate", how=how, q=q["id"]))["text"].strip()  # noqa: E731
        with ThreadPoolExecutor(3) as pool:
            a, b, c = pool.submit(self.lib.english, q), pool.submit(ask, WORDS, "words"), pool.submit(ask, SIMPLE, "simple")
            return dict(plain=a.result(), words=b.result(), simple=c.result())

    def in_hindi(self, page: str) -> str:
        """The page in Hindi. It only helps to find the page; nothing is answered from it."""
        t = reading.plain("md", self.lib.read("md", page))
        if len(re.findall("[\u0900-\u097f]", t)) > 200:
            return t
        return self.lib.model.ask([], IN_HINDI.format(t), 3000, note=dict(kind="page in Hindi", page=page))["text"]

    def hindi_index(self) -> Bm25:
        if self._hindi is None:
            with ThreadPoolExecutor(6) as pool:
                texts = list(pool.map(self.in_hindi, self.lib.pages))
            ix = Bm25()
            for p, x in zip(self.lib.pages, texts):
                ix.add(p, x)
            self._hindi = ix
        return self._hindi

    def found(self, q: dict, say: dict[str, str], names: tuple) -> list[str]:
        with self._one:
            return self._found(q, say, names)

    def _found(self, q: dict, say: dict[str, str], names: tuple) -> list[str]:
        s: dict[str, float] = {}
        for n in names:
            ranked = [p for p, _ in self.hindi_index().search(index_text(q["question"]), 30)] if n == "hindi pages" else self.lib.search(say[n], **{**self.find, "k": 30})
            for i, p in enumerate(ranked):
                s[p] = s.get(p, 0) + 1 / (20 + i)
        return self.lib.current(say["plain"], sorted(s, key=lambda p: (-s[p], p))[:10])

    def plan(self, q: dict) -> list[tuple[str, list[str]]]:
        if q.get("lang") != "hi":
            return super().plan(q)
        say = self.ways(q)
        return [(say, [self.found(q, say, names) for names in self.hindi_finds])]

    def __call__(self, q: dict, plan=None) -> dict:
        plan = plan or self.plan(q)
        if q.get("lang") != "hi":
            return super().__call__(q, plan)
        say, finds = plan[0]
        return self.by_vote(q, say, finds)

    def by_vote(self, q: dict, say: dict[str, str], finds: list[list[str]]) -> dict:
        def one(job):
            ranked, how = job
            t = say["plain"]
            if how == "own words":
                t = f"{q['question']} (word by word: {say['words']})"
            elif how == "words of the pages" and ranked:
                pages = "\n\n".join(reading.plain("md", self.lib.read("md", p))[:2500] for p in ranked[:3])
                t = self.lib.model.ask([], CONTEXT.format(pages=pages, q=q["question"], w=say["words"]), 120, note=dict(kind="translate", how="context", q=q["id"]))["text"].strip()
            r = self.plainly(q, t, ranked)
            return r | dict(asked=t)

        with ThreadPoolExecutor(6) as pool:
            got = list(pool.map(one, [(f, h) for f in finds for h in ("translated", "own words", "words of the pages")]))
        i = vote([r["answer"] for r in got])
        secs = max(r["seconds"] for r in got)
        said = [r["answer"] for r in got]
        if i is None:
            return dict(answer=None, cited=[], evidence="", shown=got[0]["shown"], seconds=secs, held=next((a for a in said if a), None), votes=said,
                        why="fewer than three of six ways of asking gave the same answer" if any(said) else "Patram found no answer")
        return got[i] | dict(seconds=secs, votes=said)

    def plainly(self, q: dict, text: str, ranked: list[str]) -> dict:
        """One question to the text of the pages, with the checks in code: system J."""
        return A.Answerer.one(_Without(self), q, text, ranked)

    # ------------------------------------------------------------ English
    def one(self, q: dict, en: str, ranked: list[str]) -> dict:
        r = super().one(q, en, ranked)
        if r["answer"] is None and r.get("why", "").startswith(("the number", "the quoted")) or r["answer"] is None and r.get("held"):
            r = self.sum_again(q, en, ranked, r)
        if r["answer"] is None and r.get("held") and r["why"].startswith("looking at"):
            r = self.third(q, en, r)
        if r["answer"] and r.get("used") and not r.get("rule"):
            r = self.own_words(q, en, r)
        if self.rules and r["answer"] and not r.get("used") and not r.get("engine"):
            r = self.by_rule(q, en, r)
        return r

    def third(self, q: dict, en: str, r: dict) -> dict:
        """The text said one thing and the picture another. The JSON reading of the same document is the third voice."""
        first = r["held"]
        page = next((p for p in r["shown"] if A.quoted_on(r["evidence"], self.lib.read("md+el", p)) >= 0.8), None)
        if page is None:
            return r
        x = self.lib.model.ask([], A.prompt(en, [reading.plain("json", self.lib.read("json", page))], 1), 300, note=dict(kind="third", q=q["id"]))
        a = A.parse(x["text"], [page])
        a["cited"] = [page]
        r["seconds"] += x["seconds"]
        text = {page: "\n".join(reading.plain(h, self.lib.read(h, page)) for h in ("md+el", "html", "json"))}
        if a["answer"] is None or A.check(en, a, text):
            return r
        if A.agree(a["answer"], first):
            return r | dict(answer=first, cited=[page], why="", held=None, third=a["answer"])
        return r

    def raw(self, q: dict, en: str, shown: list[str]) -> tuple[dict, dict]:
        """The saved answer of Patram behind a result -> (as JSON, as it came)"""
        texts = [reading.unfence(self.lib.read(self.by, p)) for p in shown]
        x = self.lib.model.ask([], A.prompt(en, texts, len(shown), A.RULE_SUM), 400, note=dict(kind="answer", q=q["id"], by=self.by, pages=shown))
        o = loads(x["text"])
        return (o if isinstance(o, dict) else {}), x

    def own_words(self, q: dict, en: str, r: dict) -> dict:
        """Patram copied a printed amount as its answer and added a formula that has nothing to do with it: the printed amount counts."""
        o, _ = self.raw(q, en, r["shown"])
        said = numbers(str(o.get("answer") or ""))
        if len(said) == 1 and said[0] not in r["used"] and said[0] in numbers(str(o.get("evidence") or "")):
            r = {k: v for k, v in r.items() if k not in ("used", "formula")} | dict(answer=str(o["answer"]))
        return r

    def sum_again(self, q: dict, en: str, ranked: list[str], r: dict) -> dict:
        """The same saved answer once more, with a wider eye for formulas: '12,000 * 1.15', '17,000 Rs/ha * 2 ha'."""
        shown = r["shown"]
        o, _ = self.raw(q, en, shown)
        c = formula(o.get("calculation"))
        if not c or len(c[1]) < 2:
            return r
        text = {p: "\n".join(reading.plain(h, self.lib.read(h, p)) for h in ("md+el", "html")) for p in shown}
        have = A.numbers_said(" ".join(text.values())) | A.numbers_said(en) | {"100"}
        ev = str(o.get("evidence") or "")
        if not all(printed(n, have) for n in c[1]) or A.quoted_on(ev, " ".join(text.values())) < 0.8:
            return r
        return self.amount(c, ev, text, o.get("answer")) | dict(shown=shown, seconds=r["seconds"])

    @staticmethod
    def amount(c, evidence: str, text: dict[str, str], said="") -> dict:
        unit = "Rs " if re.search(r"(?i)\brs\b|₹|rupee", f"{said} {evidence} {' '.join(text.values())}") else ""
        cited = [p for p, t in text.items() if set(c[1]) & set(numbers(t))]
        return dict(answer=f"{unit}{c[0]:,.2f}".removesuffix(".00"), used=c[1], formula=" ".join(c[1]), cited=cited[:2], evidence=evidence, why="", held=None)

    def by_rule(self, q: dict, en: str, r: dict) -> dict:
        nums = numbers(r["answer"])
        if len(nums) != 1 or not r["cited"] or re.match(r"(when|how (long|many|soon|early|late|often)|(by|on|in|during|at|within|for|from)? ?(what|which|how many) (date|day|month|year|time|hour|week)s?)\b", en, re.I):
            return r
        doc = self.lib.doc_of[r["cited"][0]]
        pages = self.lib.docs[doc]["pages"]
        text = {p: reading.plain("md", self.lib.read("md", p)) for p in pages}
        rules = [(p, s.strip()) for p, t in text.items() for ln in t.splitlines() if not ln.strip().startswith(("|", "#")) for s in re.split(r"(?<=[a-z\d)]{2}[.;])\s+", ln)
                 if CHANGES.search(s) and 25 < len(s) < 300 and nums[0] not in numbers(s)]
        for p, s in rules[:6]:
            ask = lambda t, n: self.lib.model.ask([], t, n, note=dict(kind="rule", q=q["id"]))  # noqa: E731
            x = ask(APPLIES.format(q=en, a=r["answer"], r=s), 120)
            o = loads(x["text"])
            c = formula(o.get("calculation")) if isinstance(o, dict) and o.get("applies") is True else None
            r["seconds"] += x["seconds"]
            if not c or nums[0] not in c[1] or abs(c[0] - float(nums[0])) < 1e-9:
                continue
            have = A.numbers_said(s) | {nums[0], "100"}
            if not all(printed(n, have) for n in c[1]):
                continue
            y = ask(CASE.format(q=en, r=s), 10)
            r["seconds"] += y["seconds"]
            if not re.match(r"\W*yes", y["text"], re.I):
                continue
            unit = "Rs " if re.search(r"(?i)\brs\b|₹|rupee", f"{r['answer']} {' '.join(text.values())}") else ""
            return r | dict(answer=f"{unit}{c[0]:,.2f}".removesuffix(".00"), used=c[1], formula=str(o["calculation"]), cited=list(dict.fromkeys([*r["cited"], p])),
                            evidence=f"{r['evidence']} ... {s}", rule=s)
        return r


class CarefulShelfAnswerer(CarefulAnswerer, ShelfAnswerer):
    """The same for a shelf of one's own documents, where pages may be Hindi. If the ways of asking do not agree, the older way for Hindi pages is tried."""

    def by_vote(self, q: dict, say: dict[str, str], finds: list[list[str]]) -> dict:
        r = super().by_vote(q, say, finds)
        if r["answer"] is not None or not any(self.lib.hindi(p) for f in finds for p in f[:self.k]):
            return r
        old = [(en, self.pages(en)) for en in A.Answerer.parts(self, q)]
        x = A.Answerer.__call__(_As(self, ShelfAnswerer), q, old)
        return x if x["answer"] is not None else r | dict(seconds=r["seconds"] + x["seconds"])


class _As:
    """The same answerer, seen as one of its parents."""

    def __init__(self, a, kind):
        self.a, self.kind = a, kind

    def one(self, *args):
        return self.kind.one(self.a, *args)


class _Without:
    """An answerer with the same library and settings, without the look at the page."""

    def __init__(self, a):
        self.__dict__ |= a.__dict__
        self.look = False


__all__ = ["CarefulAnswerer", "CarefulShelfAnswerer", "formula", "printed", "vote", "index_text"]

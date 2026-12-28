"""System M: L (table engine, checks, a look at the cited page) with repairs for what went wrong in earlier tests.

  Hindi        A question in Hindi is asked in several ways: translated, in the asker's own words with the meaning of each word, and written again by Patram with
               the words of the pages that were found. Two searches look for the pages. An answer is given only if at least three of the six ways agree (code compares),
               or if two agree and system L, which also looks at the picture of the page, gives the same.
  two things   "What is the fee and the monthly charge ...?" is asked as two questions, not only "..., and how long is it?".
  a rule       Patram is asked about each sentence on the same document that can change an amount (doubled, half, 15 per cent more, at most 2 hectares): does it
               hold here? It must say so twice, in two wordings. Code reads the change from the words of the rule ("25 per cent more" is 1.25) and works out the amount.
  third reader  When the text and the picture of the page give different answers, Patram reads the page a third time, from its JSON reading. It is given if this third voice
               agrees with the text.
  corrections  A corrigendum corrects a circular; it does not replace it, whatever the document card says. If the answer comes from words that it changes
               ("for 'Rs 100', read 'Rs 150'"), code puts in the new words.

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
SHARE = re.compile(r"\d+(\.\d+)? ?(%|per ?cent)", re.I)
PRICE = re.compile(r"\b(costs?|pays?|paid|price|fees?|charges?|charged|fare|rent)\b", re.I)
NO_PRICE = re.compile(r"%|\b(per ?cent\w*|share|part|proportion|rate|interest|discount|rebate|advance|subsidy|more|less|higher|lower|extra)\b", re.I)
CORRECTION = re.compile(r"corrig|errat|addend|correction|शुद्धि", re.I)
AND_THE = re.compile(r"^((?:what|how much|how many|which) (?:is|are|was|were)) (the .+?),? and (the .+?)\?$", re.I)
CHANGES = re.compile(r"\b(doubled?|twice|half|halved|per ?cent (?:more|less|higher|lower|extra|of)|limited to|not more than|at most|up to|maximum|reduced|free|extra|additional|"
                     r"times the|(?:two|three|four|six|\d+) (?:months?|weeks?|days?|years?)['’]|one[- ](?:half|third|quarter|fourth))\b|(?:\d ?%|months?['’] )", re.I)
APPLIES = ('Question: {q}\nPrinted amount: {a}\nRule on the same document: "{r}"\nDoes this rule change the amount for exactly the case in the question? '
           'Return JSON: {{"applies": true or false, "calculation": "..."}}. "calculation" is a formula with the printed numbers, for example "800 * 2" or '
           '"800 * 25 / 100", or null.')
CASE = 'Rule: "{r}"\nCase: {q}\nDoes the case fulfil the condition of the rule? Answer yes or no.'


_N = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "twelve": 12, "ten": 10}
_PC = r"(\d+(?:\.\d+)?) ?(?:per ?cent|%)"
_UNIT = r"\b(two|three|four|five|six|ten|twelve|\d+) (?:months?|weeks?|days?|years?)['’]"
READ = re.compile(r"\bfor\b[^'‘“\"]{0,80}['‘“\"]([^'’”\"]{1,80})['’”\"],?\s*(?:please )?(?:read|substitute)\s*['‘“\"]([^'’”\"]{1,80})['’”\"]", re.I)


def factor(rule: str) -> tuple[float, str] | None:
    """The change that a sentence makes to an amount, read by code: (1.25, "") for "is paid 25 per cent more". The second value is the thing that a rule defines from another
    amount ("A deposit of three months' rent": deposit). None if the sentence has no such change, or more than one."""
    got: list[tuple[float, str]] = []
    r = re.sub(r"\s+", " ", rule)
    for m in re.finditer(_PC, r, re.I):
        n, after, before = float(m[1]) / 100, r[m.end():m.end() + 40].lower(), r[max(0, m.start() - 40):m.start()].lower()
        if re.match(r"\W*(more|higher|extra|additional|above|on top)", after) or re.search(r"(increased|raised|goes up|rises?) by $|(extra|additional|surcharge)( \w+)? of $", before):
            got.append((1 + n, ""))
        elif re.match(r"\W*(less|lower|off|cheaper|below|discount|rebate|reduction)", after) or re.search(r"(reduced|lowered|cut|falls?) by $|(discount|rebate|reduction) of $", before):
            got.append((1 - n, ""))
        elif re.match(r"\W*of\b", after):
            got.append((n, r[:m.start()]))
    for m in re.finditer(_UNIT, r, re.I):
        got.append((float(_N.get(m[1].lower()) or m[1]), r[:m.start()]))
    for m in re.finditer(r"\b(?:one|a)[- ](third|quarter|fourth|fifth) of (?!an? (?:hour|day|year))", r, re.I):
        got.append((1 / {"third": 3, "quarter": 4, "fourth": 4, "fifth": 5}[m[1].lower()], ""))
    for m in re.finditer(r"\b(three|four|five|six|ten|\d+) times (?:as|the|higher|more)\b", r, re.I):
        got.append((float(_N.get(m[1].lower()) or m[1]), ""))
    if re.search(r"\b(doubled?|twice)\b", r, re.I):
        got.append((2.0, ""))
    if re.search(r"\b(half|halved)\b", r, re.I) and not re.search(r"half (an? )?(hour|day)|half-?(hour|day|year)", r, re.I):
        got.append((0.5, ""))
    return got[0] if len(got) == 1 else None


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
        if i is None and vote(said, 2) is not None:  # two ways agree: the older way, with its look at the picture, may be the third voice
            kind = ShelfAnswerer if isinstance(self, ShelfAnswerer) else TableAnswerer
            with self._one:
                ranked = self.pages(say["plain"])
            x = kind.one(self, q, say["plain"], ranked)
            secs += x["seconds"]
            if x["answer"] is not None and sum(a is not None and A.agree(a, x["answer"]) for a in said) >= 2:
                return x | dict(seconds=secs, votes=said)
        if i is None:
            return dict(answer=None, cited=[], evidence="", shown=got[0]["shown"], seconds=secs, held=next((a for a in said if a), None), votes=said,
                        why="fewer than three of six ways of asking gave the same answer" if any(said) else "Patram found no answer")
        r = got[i] | dict(seconds=secs, votes=said)
        return self.by_rule(q, r["asked"], self.corrected(r)) if self.rules and not r.get("used") else r

    def plainly(self, q: dict, text: str, ranked: list[str]) -> dict:
        """One question to the text of the pages, with the checks in code: system J."""
        return A.Answerer.one(_Without(self), q, text, ranked)

    # ------------------------------------------------------------ English
    def one(self, q: dict, en: str, ranked: list[str]) -> dict:
        r = super().one(q, en, ranked)
        if r["answer"] and r.get("engine") and re.match(r"(which|who|where)\b(?! (date|day|month|year|number|page))", en, re.I) and re.fullmatch(r"\W*(Rs)?[\d,. ]+", r["answer"]):
            r = A.Answerer.one(self, q, en, ranked)  # "which kind of ...?" is not answered by a number
        if r["answer"] and SHARE.fullmatch(r["answer"].strip()) and PRICE.search(en) and not NO_PRICE.search(en):
            return r | dict(answer=None, cited=[], held=r["answer"], why="a percentage is no answer to a question for an amount")
        if r["answer"] is None and r.get("why", "").startswith(("the number", "the quoted")) or r["answer"] is None and r.get("held"):
            r = self.sum_again(q, en, ranked, r)
        if r["answer"] is None and r.get("held") and r["why"].startswith("looking at"):
            r = self.third(q, en, r)
        if r["answer"] and r.get("used") and not r.get("rule"):
            r = self.own_words(q, en, r)
        r = self.printed_after_all(q, en, r)
        if self.rules and not r.get("engine"):
            r = self.by_rule(q, en, self.corrected(r))
        return r

    def source(self, r: dict) -> str | None:
        """The page an answer comes from, also of an answer that was held back."""
        if r["cited"]:
            return r["cited"][0]
        return next((p for p in r["shown"] if A.quoted_on(r["evidence"], self.lib.read("md+el", p)) >= 0.8), None) if r.get("evidence") else None

    def printed_after_all(self, q: dict, en: str, r: dict) -> dict:
        """Held back only because of a formula with a number that is nowhere: "45 days" stands in the quoted words, "30 * 1.5" was Patram's own idea."""
        if r["answer"] is not None or not r["why"].startswith("the number") or not r.get("used"):
            return r
        o, _ = self.raw(q, en, r["shown"])
        a, ev = str(o.get("answer") or ""), str(o.get("evidence") or "")
        page = next((p for p in r["shown"] if A.quoted_on(ev, self.lib.read("md+el", p)) >= 0.95), None)
        if page and len(numbers(a)) == 1 and numbers(a)[0] in numbers(ev) and numbers(a)[0] not in r["used"]:
            return {k: v for k, v in r.items() if k not in ("used", "formula")} | dict(answer=a, cited=[page], evidence=ev, why="", held=None)
        return r

    def corrected(self, r: dict) -> dict:
        """The answer stands in words that a corrigendum changes: code gives the new words."""
        if r["answer"] is None or not r["cited"] or r.get("used"):
            return r
        doc, n = self.lib.doc_of[r["cited"][0]], numbers(r["answer"])
        flat = lambda s: re.sub(r"\s+", " ", s).lower()  # noqa: E731
        text = flat(" ".join(reading.plain("md", self.lib.read("md", p)) for p in self.lib.docs[doc]["pages"]))
        for p in (p for d in self.lib.fixes.get(doc, []) for p in self.lib.docs[d]["pages"]):
            for old, new in READ.findall(reading.plain("md", self.lib.read("md", p))):
                if n and n == numbers(old) and flat(old) in flat(r["evidence"]) and text.count(flat(old)) == 1 and numbers(new):
                    return r | dict(answer=re.search(r"(?:Rs\.? ?|₹ ?)?\d.*", new)[0], cited=[p, *r["cited"]], evidence=f"{r['evidence']} ... for '{old}', read '{new}'", correction=[old, new])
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
        """Does a sentence on the same document change the printed amount for this question? Patram judges, code calculates."""
        page, held = self.source(r), r["answer"] is None
        said = r["answer"] or r.get("held")
        if held and said and not r.get("used") and r["why"].startswith("the number") and len(numbers(said)) == 1:  # the rule was cited, the amount stands on another page
            doc = {self.lib.doc_of[p] for p in r["shown"][:1]}
            on = [p for p in r["shown"] if self.lib.doc_of[p] in doc and numbers(said)[0] in numbers(reading.plain("md+el", self.lib.read("md+el", p)))]
            page = on[0] if len(on) == 1 else None
        elif held and not r["why"].startswith("looking at the page itself, Patram says: not on"):
            page = None
        if page is None or not said:
            return r
        if re.match(r"(when|how (long|many|soon|early|late|often)|(by|on|in|during|at|within|for|from)? ?(what|which|how many) (date|day|month|year|time|hour|week|per ?cent)\w*)\b", en, re.I):
            return r
        doc = self.lib.doc_of[page]
        text = {p: reading.plain("md", self.lib.read("md", p)) for p in self.lib.docs[doc]["pages"]}
        rules = [(p, s.strip()) for p, x in text.items() for ln in x.splitlines() if not ln.strip().startswith(("|", "#")) for s in re.split(r"(?<=[a-z\d)]{2}[.;])\s+", ln)
                 if CHANGES.search(s) and 25 < len(s) < 300]
        asked = {w for w in index_text(en).split()}
        for p, s in rules[:8]:
            ns = A.numbers_said(s) if r.get("used") else numbers(s)
            base = [n for n in (r.get("used") or numbers(said)) if n not in ns and not (r.get("used") and n in A.numbers_said(en) | {"100", "2", "0.5"})]
            if len(set(base)) != 1 or not r.get("used") and len(numbers(said)) != 1:
                continue
            f = factor(s)
            if f and f[1] and not asked & set(index_text(f[1]).split()):
                continue  # "a deposit of three months' rent" says nothing about a question for the rent
            ask = lambda x, n: self.lib.model.ask([], x, n, note=dict(kind="rule", q=q["id"]))  # noqa: E731
            if f and re.search(_PC, s, re.I) and set(numbers(s)) & set(r.get("used") or ()) - set(numbers(en)):
                c = float(base[0]) * f[0]  # Patram itself used this percentage. "40 per cent less" is 0.6 of the amount, whatever it wrote
                return r | dict(answer=("Rs " if r["answer"].startswith("Rs") else "") + f"{c:,.2f}".removesuffix(".00"), used=[base[0], number(f"{f[0]:.6f}")], formula=f"{base[0]} * {f[0]:g}",
                                cited=list(dict.fromkeys([page, *r["cited"], p])), evidence=f"{r['evidence']} ... {s}", rule=s) if not held else r
            x = ask(APPLIES.format(q=en, a=f"Rs {base[0]}" if r.get("used") else said, r=s), 120)
            o = loads(x["text"])
            r["seconds"] += x["seconds"]
            if not isinstance(o, dict) or o.get("applies") is not True:
                continue
            c = (float(base[0]) * f[0], [base[0], number(f"{f[0]:.6f}")]) if f else None if held or r.get("used") else formula(o.get("calculation"))
            if not c or base[0] not in c[1] or abs(c[0] - float(base[0])) < 1e-9:
                continue
            if not f and not all(printed(n, A.numbers_said(s) | {base[0], "100"}) for n in c[1]):
                continue
            y = ask(CASE.format(q=en, r=s), 10)
            r["seconds"] += y["seconds"]
            if not re.match(r"\W*yes", y["text"], re.I):
                continue
            unit = "Rs " if re.search(r"(?i)\brs\b|₹|rupee", f"{said} {' '.join(text.values())}") else ""
            return r | dict(answer=f"{unit}{c[0]:,.2f}".removesuffix(".00"), used=c[1], formula=" * ".join(c[1]) if f else str(o["calculation"]), cited=list(dict.fromkeys([page, *r["cited"], p])),
                            evidence=f"{r['evidence']} ... {s}", rule=s, why="", held=None)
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

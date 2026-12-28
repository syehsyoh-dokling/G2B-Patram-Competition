"""System R: M, and for every question about an amount the rules of the document are worked through one by one.

  1  Code collects each sentence of the document that changes an amount, and reads the change from its words: "35 per cent less" is x 0.65, "Rs 40 less" is - 40,
     "free of charge" is 0.
  2  Patram reads the printed amount from the pages WITHOUT these sentences, so that it cannot mix a rule into the price. It is asked four times
     (two wordings, two readings of the pages); two answers must agree.
  3  Patram judges each rule alone, asked in five ways: does it hold for this case? Code counts the votes and looks which words of the rule's condition stand in
     the question. Patram's votes alone are weak: on pairs from earlier sets the best single wording found 23 of 24 rules that hold, but also took 11 that do not.
  4  Code works out the amount. If the votes on a rule are divided and the rule would change the answer, no amount is given; the rule is shown to the person.

Questions that do not ask for an amount, and documents without such rules, are answered by M as before. careful.py is unchanged.
"""
from __future__ import annotations

import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import answer as A
from . import reading
from .careful import CarefulAnswerer, CarefulShelfAnswerer, factor
from .library import loads
from .words import index_text, numbers

_RS = r"(?:Rs\.?|₹|INR) ?(\d[\d,]*(?:\.\d+)?)"
_MORE = r"(?:more|extra|additional(?:ly)?|added|on top|higher)"
_LESS = r"(?:less|cheaper|off|lower)"
FREE = re.compile(r"\b(free of (?:charge|cost)|(?:travel|enter|get in|cross|park|stay)s? free|(?:is|are) free\b(?! (?:from|on|between))|pays? nothing|without pay(?:ing|ment)|(?:pays?|is|are charged) no (?:fee|charge|fare)|"
                  r"exempt(?:ed)?|no (?:fee|charge|fare) is (?:paid|taken|charged))\b", re.I)
AMOUNT = re.compile(r"\b(cost|costs|pay|pays|paid|price|prices|fee|fees|charge|charges|charged|fare|fares|rent|hire|deposit|amount|how much)\b", re.I)
NOT_AMOUNT = re.compile(r"^\W*(when|where|who\b(?! pays)|which (?:day|date|month)|on (?:what|which)|(?:at|until|from|by) what time|how (?:long|many|soon|often|heavy|old|far)|"
                        r"(?:for|after|within|in) how many|what (?:share|part|percentage|per ?cent|discount|rebate|reduction))\b", re.I)
DIFFERENCE = re.compile(r"\b(how much (?:more|less|extra|cheaper|dearer|higher|lower)|by how much|difference|surcharge|extra|additional|taken off|(?:go|goes|went|gone) (?:up|down))\b", re.I)
SENTENCE = re.compile(r"(?<=[a-z\d)%]{2}[.;])\s+")


def changes(rule: str) -> tuple[str, float, str] | None:
    """What a sentence does to an amount: ('*', 0.65, ''), ('+', 25, ''), ('-', 40, ''), ('=', 0, ''). None if it does nothing, or if code cannot tell."""
    r = re.sub(r"\s+", " ", rule)
    got: list[tuple[str, float, str]] = []
    val = lambda s: float(s.replace(",", ""))  # noqa: E731
    m = re.search(r"\b(one|two|three|\d+)? ?and a half times\b", r, re.I)
    if m:
        got.append(("*", {"one": 1, "two": 2, "three": 3}.get((m[1] or "one").lower(), 1) + 0.5, ""))
    elif m := re.search(r"\b(\d+\.\d+) times\b", r, re.I):
        got.append(("*", val(m[1]), ""))
    else:
        f = factor(r)
        if f:
            got.append(("*", *f))
    for m in re.finditer(_RS, r):
        before, after = r[max(0, m.start() - 45):m.start()].lower(), r[m.end():m.end() + 45].lower()
        if re.match(rf"(?: (?:are|is))? ?\b{_MORE}\b", after) or re.search(rf"\b(?:extra|additional|surcharge(?: of)?|supplement(?: of)?|(?:raised|increased|higher) by) $", before):
            got.append(("+", val(m[1]), ""))
        elif re.match(rf"(?: (?:are|is))? ?\b(?:{_LESS}|taken off|deducted)\b", after) or re.search(r"\b(?:(?:reduced|lowered|cut) by|(?:discount|rebate|reduction) of) $", before):
            got.append(("-", val(m[1]), ""))
    if FREE.search(r) and not got:
        got.append(("=", 0.0, ""))
    return got[0] if len(got) == 1 else None


def apply(base: float, ops: list[tuple[str, float, str]]) -> float | None:
    """The amount after the rules that hold. Two rules of different kinds have no order that the document gives, so nothing is worked out."""
    if any(o[0] == "=" for o in ops):
        return 0.0
    if len(ops) > 1 and {o[0] for o in ops} != {"*"} and {o[0] for o in ops} & {"*"}:
        return None
    for kind, x, _ in ops:
        base = base * x if kind == "*" else base + x if kind == "+" else base - x
    return base


VOTES = {  # each asked alone; the last yes or no counts
    "case": ('Rule: "{r}"\nCase: {q}\nDoes the case fulfil the condition of the rule? Answer yes or no.', 10),
    "change": ('Rule: "{r}"\nQuestion: {q}\nDoes this rule change the amount that is asked for? Answer yes or no.', 10),
    "clerk": ('You are a clerk. A citizen asks: "{q}"\nThe regulations contain this sentence: "{r}"\nWould you use this sentence to work out the amount for this citizen? '
              'Compare the person, the thing and the time. Write one short reason, then on a new line YES or NO.', 90),
    "why": ('Rule: "{r}"\nQuestion: {q}\nWrite in one sentence why the rule holds or does not hold for this question. End with "Holds: yes" or "Holds: no".', 90),
    "steps": ('Rule: "{r}"\nQuestion: {q}\nFirst write for whom, for what thing and when the rule holds. Then write who, what thing and when the question is about. Then decide whether the rule '
              'holds for the question. Return JSON: {{"rule_who": "...", "rule_thing": "...", "rule_when": "...", "question_who": "...", "question_thing": "...", "question_when": "...", "holds": true or false}}.', 250),
}


EVERYDAY = set("pay pays paid cost costs charge charged charges price prices fee fees rent per cent more less higher lower half quarter third fifth twice doubled double times free get gets discount rebate "
               "increased increase extra one two three high cheaper is are the a an of for to on in at and or that who which it if every they their show buy sold asked same with than from by after before between "
               "until under above year years old day days month months what does did much how many".split())
ORDER = {"second", "third", "fourth", "fifth", "further"}


def condition(text: str) -> set[str]:
    """The words that say for whom, for what and when; words about money and small words are left out."""
    def stem(w: str) -> str:
        if w.endswith("ies"):
            return w[:-3] + "y"
        if w.endswith("men"):
            return w[:-3] + "man"
        return re.sub(r"(ren|ing|ed|es|s|en)$", "", w)
    return {stem(w) for w in re.findall(r"[a-z]+(?:-[a-z]+)?", text.lower()) if w not in EVERYDAY and len(w) > 2}


TIMED = re.compile(r"\b(?:after|before|from|until|between|within|more than|less than|over|under|above|below|up to|at least|than) (?:the )?(\d[\d.,:]*)(?! ?(?:per ?cent|%|times))", re.I)
TIME_WORD = re.compile(r"\d|\b(?:january|february|march|april|may|june|july|august|september|october|november|december|(?:mon|tues|wednes|thurs|fri|satur|sun)day|night|midnight|noon|morning|evening|late|"
                       r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(?:four|fif|six|seven|eigh|nin|ten|eleven|twelf|\w+teen|\w+tie)th)\b", re.I)


def verdict(rule: str, question: str, votes: set[str]) -> str:
    """'holds', 'open' or 'no'. Three of five votes are enough. The vote "steps", which says yes too easily, is enough only if half of the condition's words stand in the question."""
    want, have = condition(rule), condition(question)
    share = len(want & have) / len(want) if want else 0
    if len(votes) >= 3:
        return "holds"
    if TIMED.search(rule) and not TIME_WORD.search(question):
        return "no"  # "after the 10th of the month": the question names no time and no number, so it asks for the normal case
    if "steps" in votes and share >= 0.5 and not (want & ORDER) - have:
        return "holds"
    return "open" if len(votes) == 2 or "steps" in votes and share >= 0.34 else "no"

FIRST = ("case", "change", "steps")


def yes(name: str, text: str) -> bool:
    if name == "steps":
        o = loads(text)
        return isinstance(o, dict) and o.get("holds") is True
    w = re.findall(r"\b(yes|no)\b", text.lower())
    return bool(w) and w[-1] == "yes"


PRINTED_TOTAL = re.compile(r"\b(grand total|(?:invoice|bill) total|total (?:amount |value )?(?:of|on|for) (?:the |this )?(?:tax )?(?:invoice|bill|receipt))\b", re.I)


class _Rules:
    """To be put before CarefulAnswerer or CarefulShelfAnswerer."""

    verdict = staticmethod(verdict)  # system V (second.py) puts a stricter one here

    def by_engine(self, q: dict, en: str, ranked: list[str]) -> dict | None:
        """The total of a bill is printed on it, with tax. The table engine would add up the lines before tax. (Added after the run on fresh4; no question of the test sets asks for this.)"""
        return None if PRINTED_TOTAL.search(en) else super().by_engine(q, en, ranked)

    def rules_of(self, doc: str) -> list[tuple[str, str, tuple]]:
        """(page, sentence, change) for every sentence outside the tables that changes an amount."""
        out = []
        for p in self.lib.docs[doc]["pages"]:
            for ln in reading.plain("md", self.lib.read("md", p)).splitlines():
                if not ln.strip().startswith(("|", "#")):
                    out += [(p, s.strip(), c) for s in SENTENCE.split(ln) if 20 < len(s) < 300 and (c := changes(s))]
        return out

    def without(self, how: str, page: str, rules: list) -> str:
        t = reading.unfence(self.lib.read(how, page))
        for _, s, _ in rules:
            words = [re.escape(w) for w in s.split()]
            t = re.sub(r"\s+".join(words), " ", t)
        return t

    def base(self, q: dict, en: str, doc: str, rules: list) -> dict | None:
        """The printed amount, from the pages without the rules. Asked with the question and with only the thing in it, each from two readings of the pages: two of the four must agree,
        and no other amount may have as many voices. -> answer, page, seconds"""
        pages = self.lib.docs[doc]["pages"][:6]
        thing = self.lib.model.ask([], THING.format(q=en), 40, note=dict(kind="thing", q=q["id"]))
        text = {p: "\n".join(reading.plain(h, self.lib.read(h, p)) for h in ("md+el", "html", "json")) for p in pages}

        def one(job) -> dict:
            ask, how = job
            x = self.lib.model.ask([], A.prompt(ask, [self.without(how, p, rules) for p in pages], len(pages), PLAIN), 300, note=dict(kind="base", q=q["id"], by=how))
            r = A.repair_citation(A.parse(x["text"], pages) | dict(seconds=x["seconds"]), text)
            n = set(numbers(r["answer"] or ""))
            return r | dict(n=n.pop() if len(n) == 1 and not A.check(ask, r, text) else None)
        asks = (en, f"What is the normal printed price of: {thing['text'].strip().strip('.')}?")
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(one, [(t, how) for t in asks for how in ("md+el", "json")]))
        count = Counter(r["n"] for r in got if r["n"] is not None).most_common(2)
        if not count or count[0][1] < 2 or len(count) == 2 and count[1][1] == count[0][1]:
            return None
        return next(r for r in got if r["n"] == count[0][0]) | dict(seconds=thing["seconds"] + max(r["seconds"] for r in got))

    def judged(self, q: dict, en: str, rules: list) -> tuple[list[set[str]], float]:
        """The ways of asking that say "it holds", for each rule. Three ways are asked first; the other two only where these leave it open."""
        said: list[set[str]] = [set() for _ in rules]
        secs = 0.0

        def one(job):
            prompt, size = VOTES[job[1]]
            x = self.lib.model.ask([], prompt.format(r=rules[job[0]][1], q=en), size, note=dict(kind="rule vote", how=job[1], q=q["id"]))
            return yes(job[1], x["text"]), x["seconds"]
        for ways in (FIRST, tuple(w for w in VOTES if w not in FIRST)):
            jobs = [(i, w) for i, (_, rule, _) in enumerate(rules) if ways is FIRST or said[i] and self.verdict(rule, en, said[i]) != "holds" for w in ways]
            with ThreadPoolExecutor(6) as pool:
                got = list(pool.map(one, jobs))
            for (i, w), (y, _) in zip(jobs, got):
                if y:
                    said[i].add(w)
            secs += max((t for _, t in got), default=0.0)
        return said, secs

    def __call__(self, q: dict, plan=None) -> dict:
        r = super().__call__(q, plan)
        return self.by_the_rules(q, r)

    def by_the_rules(self, q: dict, r: dict) -> dict:
        en = r.get("asked") or self.lib.english(q)
        if NOT_AMOUNT.match(en) or not AMOUNT.search(en) or DIFFERENCE.search(en) or len(set(numbers(r["answer"] or ""))) > 1:
            return r  # also not a question for a difference, nor one with two things in the answer
        page = self.source(r) or next(iter(r.get("shown") or []), None)
        if page is None:
            return r
        doc = self.lib.doc_of[page]
        rules = [x for x in self.rules_of(doc) if not (x[2][2] and not set(index_text(en).split()) & set(index_text(x[2][2]).split()))][:10]
        defines = [x for x in rules if x[2][2]]  # "a deposit of three nights' price": the amount asked for is defined by the rule; M knows how
        if not rules or defines or re.search(r"%|per ?cent", r["answer"] or ""):
            return r  # the last: the question was for the percentage itself
        said, secs = self.judged(q, en, rules)
        says = [self.verdict(x[1], en, v) for x, v in zip(rules, said)]
        on = [x for x, k in zip(rules, says) if k == "holds"]
        split = [x for x, k in zip(rules, says) if k == "open"]
        used = self.used_by_m(r, rules)
        if used and not on:  # M, which asks in another way, worked with this rule: it is open, not "no"
            split = [used, *(x for x in split if x is not used)]
        note = dict(votes_on_rules=[len(v) for v in said], seconds=r["seconds"] + secs)
        free = [x for x in on if x[2][0] == "="]
        if free and not re.search(r"\b(cost|pa(?:y|id)|price|fee|charge|fare|rent|ticket)", en, re.I):
            return r | note  # "how much luggage is free?" does not ask for money
        if free and not split:
            p, s, _ = free[0]
            return r | note | dict(answer="Rs 0 (free of charge)", cited=[p], evidence=s, why="", held=None, rule=s, used=["0"])
        b = self.base(q, en, doc, rules)
        if b is None and r["answer"] and not r.get("used") and not r.get("rule") and len(set(numbers(r["answer"]))) == 1 and self.lib.doc_of[(r["cited"] or [page])[0]] == doc:
            b = dict(answer=r["answer"], cited=r["cited"], evidence=r["evidence"], seconds=0.0)  # M copied a printed amount and used no rule
        if b is None:
            if r["answer"] is None or not on and not split or used and [x[1] for x in on or split] == [used[1]]:
                return r | note
            return r | note | dict(answer=None, cited=[], held=r["answer"], why="a rule may change this amount", doubt=(on or split)[0][1])
        note["seconds"] += b["seconds"]
        price = float(numbers(b["answer"])[0])
        amount = apply(price, [x[2] for x in on])
        other = [apply(price, [x[2] for x in on] + [y[2]]) for y in split]
        if amount is None or any(o is None or abs(o - amount) > 1e-9 for o in other):
            m = numbers(r["answer"] or "")
            fits = [v for v in (amount, *other) if v is not None and len(m) == 1 and abs(v - float(m[0])) < 0.005]
            if fits and self.trust_m:  # M, which works in another way, has one of the possible amounts: it decides
                return r | note
            return r | note | dict(answer=None, cited=[], held=r["answer"], why="it is not sure whether a rule holds for this case", doubt=(split or on)[0][1])
        if not on:
            return r | note | dict(answer=b["answer"], cited=b["cited"], evidence=b["evidence"], why="", held=None) if self.replace(r, price, b, en) else r | note
        unit = "Rs " if re.search(r"(?i)\brs\b|₹|rupee", " ".join(reading.plain("md", self.lib.read("md", p)) for p in self.lib.docs[doc]["pages"])) else ""
        return r | note | dict(answer=f"{unit}{amount:,.2f}".removesuffix(".00"), used=[numbers(b["answer"])[0]], formula=" and ".join(f"{k} {x:g}" for k, x, _ in (o[2] for o in on)),
                               cited=list(dict.fromkeys([*b["cited"], *(o[0] for o in on)])), evidence=" ... ".join([b["evidence"], *(o[1] for o in on)]), rule=on[0][1], why="", held=None)

    trust_m = True

    @staticmethod
    def used_by_m(r: dict, rules: list) -> tuple | None:
        """The rule with which system M worked out its answer: the one whose change leads from a number M used to its answer."""
        said = numbers(r["answer"] or "")
        if len(said) != 1 or not (r.get("used") or r.get("rule")):
            return None
        for x in rules:
            if r.get("rule") == x[1] or any((v := apply(float(n), [x[2]])) is not None and abs(v - float(said[0])) < 0.005 for n in r.get("used") or ()):
                return x
        return None

    def replace(self, r: dict, price: float, b: dict, en: str) -> bool:
        """No rule holds. M said nothing although every word of the question is on the page, or M calculated: the printed amount counts."""
        n = numbers(r["answer"] or "")
        if r["answer"] is None:
            page = condition(" ".join(reading.plain("md+el", self.lib.read("md+el", p)) for p in b["cited"]))
            return condition(en) <= page  # a beautician course that is on no page stays "not found"
        return bool(r.get("used") or r.get("rule")) and (len(n) != 1 or abs(float(n[0]) - price) > 0.005)


PLAIN = ('Return JSON: {"answer": "...", "pages": [1], "evidence": "..."}. "answer" is the amount that is PRINTED on a page for the thing in the question, with its unit. Do not calculate anything and do not '
         'think about special cases or reductions. "pages" lists the numbers of the pages that give it. "evidence" is copied word for word from those pages. The question may name a special person, day or condition that '
         'the page does not name; then give the normal printed amount for the thing. If no page gives an amount for this thing, return '
         '{"answer": null, "pages": [], "evidence": null}.')

THING = ('A clerk looks up a price list for this question: "{q}"\nWhich row of the price list is needed? Name only the thing with its size, kind, zone or time, without the special person, day or condition. '
         'Answer in a few words.')


class RulesAnswerer(_Rules, CarefulAnswerer):
    pass


class RulesShelfAnswerer(_Rules, CarefulShelfAnswerer):
    pass


__all__ = ["RulesAnswerer", "RulesShelfAnswerer", "changes", "apply", "verdict"]

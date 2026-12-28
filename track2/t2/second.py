"""System V: R with two repairs for what was still wrong in the fourth new set.

  1  Conditions are compared by code (compare). "Between 10 pm and 5 am" does not hold at noon, "less than 2 hectares" does not hold for 9, "July to September" does not hold in May.
     And a rule for "registered clubs" is not used if the question names no club. Patram's votes decide only what code cannot compare.
  2  A second reader. Patram reads the whole document once more and works in written steps: the thing, the printed row, the rules, the answer. If it says the same as R, the answer is
     given. If not, three more short questions are asked about the same pages, and code counts:
       nobody says what R said                                -> no answer is given, or the other answer if at least three of the four other voices agree
       R found nothing, but the second reader did              -> its answer is given only if a short question gives the same, and one more voice does not object
     An amount that R worked out with a rule counts as confirmed if the others name the printed amount it started from: they were asked for a quote, not for a calculation.

  3  Small checks: a calculation must fit the words of its rule; "How heavy" is not answered with a price; for a question in Hindi the weekday, the month and numbers with a unit are taken
     from the Hindi words, because the translation sometimes changes them (Sunday became Saturday).
  4  A question in Hindi also goes the way of an English one, with a better translation: Patram sees the titles and table rows of the documents, and code gives it the meaning of everyday
     words, the day and the hour (hindi_words.py).

The systems R (rules.py) and M (careful.py) still work as before.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from . import answer as A
from . import hindi_words
from . import reading
from . import rules as R
from .careful import CarefulAnswerer, CarefulShelfAnswerer
from .words import numbers

# ------------------------------------------------------------------ 1. conditions, compared by code
_N = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
_NTH = {w: i for i, w in enumerate("zeroth first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split())}
_MONTH = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}
_DAY = {d: i for i, d in enumerate("monday tuesday wednesday thursday friday saturday sunday".split(), 1)}
_NUM = rf"(\d[\d,]*(?:\.\d+)?|{'|'.join(_N)})"
_CLOCK = r"(\d{1,2}(?:[.:]\d\d)? ?(?:a\.?m\b\.?|p\.?m\b\.?|o'?clock(?: in the (?:morning|afternoon|evening)| at night)?)|noon|midday|midnight|\d{1,2}:\d\d\b)"
_UNIT = {"year": r"years?(?: old| of age)?", "kg": r"(?:kg|kilos?|kilograms?)", "ha": r"(?:hectares?|ha)", "acre": r"acres?", "km": r"(?:km|kilomet(?:er|re)s?)", "l": r"lit(?:er|re)s?",
         "day": r"(?:working )?days?", "hour": r"hours?", "month": r"months?", "night": r"nights?", "person": r"(?:persons?|people|members|guests|passengers|pupils|students|visitors)",
         "copy": r"(?:copies|pages|sheets)", "piece": r"(?:pieces|items|samples|bags|books|units|plants|tickets)", "m2": r"(?:sq(?:uare)? ?m(?:et(?:er|re)s?)?)", "tonne": r"(?:tonnes?|tons?)"}
_OVER, _UNDER = r"(?:more than|over|above|exceeding|beyond|older than)", r"(?:less than|under|below|fewer than|younger than)"


def _n(s: str) -> float:
    return float(_N[s.lower()]) if s.lower() in _N else float(s.replace(",", ""))


def _clock(s: str) -> float:
    s = s.lower().strip()
    if s in ("noon", "midday"):
        return 12.0
    if s == "midnight":
        return 24.0
    h, _, m = re.match(r"(\d{1,2})(?:[.:](\d\d))?", s)[0].replace(":", ".").partition(".")
    h = int(h) % 24
    if re.search(r"p\.?m|afternoon|evening|night", s) and h < 12:
        h += 12
    elif re.search(r"a\.?m|morning", s) and h == 12:
        h = 0
    return h + int(m or 0) / 60


def _ranges(rule: str) -> list[tuple[str, float, float, bool, bool]]:
    """(dimension, from, to, from included, to included) for the conditions that code can read."""
    t, out, inf = re.sub(r"\s+", " ", rule), [], float("inf")
    if m := re.search(rf"\b(?:between|from) {_CLOCK} (?:and|to|until|till) {_CLOCK}", t, re.I):
        out.append(("clock", _clock(m[1]), _clock(m[2]), True, True))
    elif m := re.search(rf"\b(?:after|from) {_CLOCK}", t, re.I):
        out.append(("clock", _clock(m[1]), 24.0 + 5, False, True))  # "after 8 pm" also holds at 1 at night
    elif m := re.search(rf"\b(?:before|until|till|up to) {_CLOCK}", t, re.I):
        out.append(("clock", 0.0, _clock(m[1]), True, False))
    names = "|".join(_MONTH)
    if m := re.search(rf"\b({names}) (?:to|until|till|and|through|-) ({names})\b", t, re.I):
        out.append(("month", _MONTH[m[1].lower()], _MONTH[m[2].lower()], True, True))
    elif m := re.search(rf"\bin ({names})\b", t, re.I):
        out.append(("month", _MONTH[m[1].lower()], _MONTH[m[1].lower()], True, True))
    names = "|".join(_DAY)
    if m := re.search(rf"\b({names})s? (?:to|and|or) ({names})s?\b", t, re.I):
        out.append(("weekday", _DAY[m[1].lower()], _DAY[m[2].lower()], True, True))
    elif m := re.search(rf"\bon (?:a |an )?({names})s?\b", t, re.I):
        out.append(("weekday", _DAY[m[1].lower()], _DAY[m[1].lower()], True, True))
    if m := re.search(rf"\bafter the ({'|'.join(_NTH)}) (day|night|month|year|hour)\b", t, re.I):
        out.append((m[2].lower() + " nth", _NTH[m[1].lower()], inf, False, True))
    elif m := re.search(rf"\bfrom the ({'|'.join(_NTH)}) (day|night|month|year|hour)\b", t, re.I):
        out.append((m[2].lower() + " nth", _NTH[m[1].lower()], inf, True, True))
    if m := re.search(r"\bafter the (\d{1,2})(?:st|nd|rd|th)(?: day)?(?: of (?:the|each|every) month)?\b", t, re.I):
        out.append(("date", float(m[1]), inf, False, True))
    known = "|".join(_UNIT.values())
    if (m := re.search(rf"\b({_OVER}|{_UNDER}) {_NUM} (?!(?:{known}|per|times|rupees)\b)([a-z]{{4,}})", t, re.I)):  # "more than 50 saplings"
        out.append((f"noun {m[3].lower().rstrip('s')}", _n(m[2]), inf, False, True) if re.fullmatch(_OVER, m[1], re.I) else (f"noun {m[3].lower().rstrip('s')}", 0.0, _n(m[2]), True, False))
    for unit, w in _UNIT.items():
        if m := re.search(rf"\b(?:from|between|aged) {_NUM} (?:to|and) {_NUM} {w}\b", t, re.I):
            out.append((unit, _n(m[1]), _n(m[2]), True, True))
        elif m := re.search(rf"\b{_OVER} {_NUM} {w}\b", t, re.I):
            out.append((unit, _n(m[1]), inf, False, True))
        elif m := re.search(rf"\b{_UNDER} {_NUM} {w}\b", t, re.I):
            out.append((unit, 0.0, _n(m[1]), True, False))
        elif m := re.search(rf"\b(?:up to|at most|not more than|within) {_NUM} {w}\b", t, re.I):
            out.append((unit, 0.0, _n(m[1]), True, True))
        elif m := re.search(rf"\b(?:at least|not less than) {_NUM} {w}\b|\b{_NUM} {w} (?:or|and) (?:more|over|older)\b", t, re.I):
            out.append((unit, _n(m[1] or m[2]), inf, True, True))
    return out


def _said(question: str, kind: str) -> float | None:
    """What the question says in this dimension. None: nothing, or more than one thing."""
    t = re.sub(r"\s+", " ", question)
    if kind == "clock":
        got = [_clock(x) for x in re.findall(_CLOCK, t, re.I)]
    elif kind in ("month", "weekday"):
        table = _MONTH if kind == "month" else _DAY
        got = [table[x.lower()] for x in re.findall(rf"\b({'|'.join(k if k != 'may' else 'May' for k in table)})s?\b", t if kind == "month" else t, 0 if kind == "nothing" else re.I)
               if x.lower() != "may" or re.search(r"\b(?:in|of|during|for|until|since|till|from) May\b", t)]
    elif kind.endswith(" nth"):
        got = [float(_NTH[x.lower()]) for x in re.findall(rf"\b({'|'.join(_NTH)}) {kind[:-4]}\b", t, re.I)] + [float(x) for x in re.findall(rf"\b(\d+)(?:st|nd|rd|th) {kind[:-4]}\b", t, re.I)]
    elif kind.startswith("noun "):
        got = [_n(x) for x in re.findall(rf"\b{_NUM} (?:[a-z]+ )?{re.escape(kind[5:])}s?\b", t, re.I)]
    elif kind == "date":
        got = [float(x) for x in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)\b", t)]
    else:
        got = [_n(x) for x in re.findall(rf"\b{_NUM}[ -]{_UNIT[kind]}\b", t, re.I)]
        if kind == "year" and not got:  # "a girl of 12", "aged 70", "a 70-year-old"
            got = [float(x) for x in re.findall(r"\b(?:man|woman|person|boy|girl|child|pupil|student|citizen|lady|farmer|teacher|visitor|mother|father|grandmother|grandfather) (?:of|aged|who is) (\d{1,3})\b(?! ?(?:kg|km|hectare|per))", t, re.I)]
        if kind == "day" and not got and re.search(r"\b(?:the )?(?:next|following|same) day\b|\btomorrow\b", t, re.I):
            got = [0.0 if re.search(r"\bsame day\b", t, re.I) else 1.0]
    if len(set(got)) > 1 and kind not in ("clock", "month", "weekday", "date"):
        got = [x for x in got if x != 1]  # "what does one sapling cost for a farmer who buys 80 saplings"
    return got[0] if len(set(got)) == 1 else None


_AGE = re.compile(r"\b(?:old|elderly|senior|pensioner|young|baby|infant|grand(?:father|mother))\b", re.I)


def compare(rule: str, question: str) -> bool | None:
    """Does the case fulfil the condition? None if the rule has no condition that code can read, or if the question says nothing about it."""
    seen = []
    for kind, lo, hi, a, b in _ranges(rule):
        x = _said(question, kind)
        if x is None:
            continue
        if kind == "clock" and x <= 5 and hi > 24:
            x += 24
        inside = lambda v: (lo <= v if a else lo < v) and (v <= hi if b else v < hi)  # noqa: B023,E731
        if lo > hi:  # over midnight, over the turn of the year or the week
            turn = {"clock": 24, "month": 12, "weekday": 7}.get(kind, 0)
            seen.append(x >= lo or x <= hi or x % turn <= hi if turn else False)
        else:
            seen.append(inside(x))
    return None if not seen else all(seen)


VERB = re.compile(r"\b(?:pays?|loses?|cancels?|brings?|gets?|buys?|receives?|travels?|enters?|use|uses|cross|crosses|stays?|parks?|is|are|have|has|may|must|do|does|need|needs)\b", re.I)
_LOOSE = set("person people citizen resident applicant visitor customer everybody anybody somebody family household group member home house place case day good item thing thos that".split())
SAME = [{"pupil", "student", "child", "boy", "girl", "school"}, {"disabl", "disability", "handicapp", "wheelchair", "blind"}, {"woman", "lady", "girl", "wife", "mother", "widow"},
        {"senior", "pensioner", "elderly", "old", "grandfather", "grandmother"}, {"soldier", "army", "serviceman", "veteran"}, {"farmer", "grower", "peasant"},
        {"charity", "charitie", "ngo", "charitable"}, {"shop", "shopkeeper", "trader", "merchant", "business", "dealer", "seller"}, {"hospital", "clinic"}, {"truck", "lorry"},
        {"poor", "poverty", "bpl"}, {"wedding", "marriage"}, {"builder", "contractor"}, {"tourist", "foreigner", "traveller"}, {"employee", "staff", "worker"}]


def who(rule: str) -> set[str]:
    """The words that say for whom or for what the rule is: what stands before the first verb. Empty if that is not clear."""
    m = VERB.search(rule)
    head = rule[:m.start()] if m else ""
    head = re.split(r",", head)[-1] if re.match(r"\W*(?:for|in|on|from|after|before|at|if|when)\b", head, re.I) else head
    return {w for w in R.condition(head) if w not in _LOOSE and w not in _MONTH and w not in _DAY}


def meant(rule: str, question: str) -> bool:
    """Does the question name one of those for whom the rule is? True also if the rule names nobody in particular."""
    want, have = who(rule), R.condition(question) | {w.lower() for w in re.findall(r"[A-Za-z]+", question)}
    return not want or bool(want & have) or any(want & s and have & s for s in SAME) or any(len(w) > 4 and any(h.startswith(w[:5]) for h in have) for w in want)


def verdict(rule: str, question: str, votes: set[str]) -> str:
    """'holds', 'open' or 'no', as in rules.py, but what code can compare is not left to the votes."""
    says = compare(rule, question)
    if says is False:
        return "no"
    by_votes = R.verdict(rule, question, votes)
    if says is None and _ranges(rule) and not (_AGE.search(question) and any(k == "year" for k, *_ in _ranges(rule))):
        return "open" if len(votes) >= 3 else "no"  # the rule names an hour, an age or a number, and the question says nothing about it: the normal case
    if meant(rule, question):
        return "holds" if says is True and votes else by_votes
    if len(votes) < 3:
        return "no"
    return "holds" if says is True else "open"  # many votes for a rule about somebody the question does not name: a person must look


# ------------------------------------------------------------------ 2. the second reader
STEPS = """{pages}

A citizen asks: "{q}"

Work in these steps, each on its own line and short:
THING: the thing, person, size and time the question is about.
PRINTED: the row or sentence of the pages that names this thing, copied word for word, with its page number. If no row or sentence names this thing itself, write "none"; a similar thing is not enough.
RULES: every sentence of the same document that could change this answer. For each one its condition, then whether the question fulfils it: compare the person, the thing, the hour, the date and the number. A condition that the question does not mention is not fulfilled.
SUM: only if a rule holds, the calculation.
ANSWER: the final answer in a few words with its unit, or "not found" if PRINTED is none."""

SHORT = '{pages}\n\nQuestion: {q}\nAnswer in a few words from these pages. If they do not say it, answer "not found".'
VOICES = {  # name: (words, which reading of the pages)
    "short": (SHORT, "md+el"),
    "short, JSON": (SHORT, "json"),
    "quote": ('{pages}\n\nQuestion: {q}\nCopy the one row or sentence of the pages that answers this question, with the heading of its column. Then write on a new line ANSWER: and the answer in a few words, '
              'or ANSWER: not found.', "md+el"),
}
JUDGE = ('{pages}\n\nQuestion: {q}\nA colleague answered: {a}\nColleagues often take the price of a similar thing, miss a rule, or use a rule that is for someone else. Did this happen here? Write one sentence, '
         'then on a new line MISTAKE or CORRECT.')
RIGHT = ('{pages}\n\nQuestion: {q}\nProposed answer: {a}\nCheck the proposed answer against the pages. Compare the thing, the person, the time and the amount. Write one sentence with the reason, then on a new line '
         'RIGHT or WRONG.')


def last(text: str, always: bool = True) -> str | None:
    """What stands behind the last ANSWER:, or None for "not found"."""
    m = re.findall(r"(?m)^\W*ANSWER\W*:?\W*(.*)$", text)
    a = m[-1].strip(" *\"") if m else "" if always else text.strip()
    return None if not a or re.search(r"not found|^none\b", a, re.I) else a


def same(a: str | None, b: str | None) -> bool:
    if a is None or b is None:
        return False
    no = [re.match(r"\W*(?:no\b|not (?:allowed|permitted|possible)\b|नहीं)", x, re.I) for x in (a, b)]
    return bool(all(no)) or A.agree(a, b)  # "No" and "not allowed"


_TIME = re.compile(r"^(?!.*(?:\bRs\b|₹|रुप)).*(?:\d{1,2}[.:]\d\d|\b\d{1,2} ?(?:a\.?m|p\.?m|o'?clock|बजे)|noon|midnight)", re.I | re.S)


class _Second(R._Rules):
    """To be put before CarefulAnswerer or CarefulShelfAnswerer."""

    verdict = staticmethod(verdict)

    def ask2(self, q: dict, how: str, text: str, size: int) -> dict:
        return self.lib.model.ask([], text, size, note=dict(kind="second", how=how, q=q["id"]))

    def whole(self, pages: list[str], how: str) -> str:
        return "\n\n".join(f"--- page {n} ---\n{reading.unfence(self.lib.read(how, p))}" for n, p in enumerate(pages, 1))

    def by_engine(self, q: dict, en: str, ranked: list[str]) -> dict | None:
        r = super().by_engine(q, en, ranked)
        wrong_kind = r and re.match(r"\W*how (?:heavy|old|far|long|soon)\b", en, re.I) and re.search(r"\bRs\b|₹|\b(?:fee|price|charge|fare|rent)\b", str(r["answer"]), re.I)
        return None if wrong_kind else r

    def by_the_rules(self, q: dict, r: dict) -> dict:
        if q.get("lang") == "hi":
            en = r.get("asked") or self.lib.english(q)
            if (better := hindi_words.corrected(q["question"], en)) != en:
                r = r | dict(asked=better)
        r = super().by_the_rules(q, r)
        change, n = R.changes(r["rule"]) if r.get("rule") else None, numbers(r["answer"] or "")
        if change and not change[2] and len(n) == 1 and r.get("used"):
            fits = [R.apply(float(u), [change]) for u in r["used"] if re.fullmatch(r"[\d.]+", u)]
            if " and " not in str(r.get("formula") or "") and not any(abs(v - float(n[0])) < 0.01 for v in fits):
                return r | dict(answer=None, cited=[], held=r["answer"], why="the calculation does not fit the words of the rule", doubt=r["rule"])
        return r

    def __call__(self, q: dict, plan=None) -> dict:
        r = super().__call__(q, plan)
        if q.get("lang") != "hi":
            return self.checked(q, r, plan)
        en = self.translated(q)
        other = q | dict(lang="en", question=en)
        with self._one:  # a plain library may be searched by one thread at a time only
            mine = self.plan(other)
        x = super().__call__(other, mine)
        spent = max(r["seconds"], x["seconds"])
        if hindi_words.HOUR.search(q["question"]) and x["answer"] is not None and not _TIME.search(x["answer"]):
            x = x | dict(answer=None, cited=[], held=x["answer"], why="the question asks for an hour")
        if same(r["answer"], x["answer"]):
            return x | dict(seconds=spent, votes=r.get("votes"), asked=en)
        best = x if x["answer"] is not None else r  # the way with the better translation goes first; the other one is one more voice
        out = self.checked(other, best | dict(seconds=spent, votes=r.get("votes"), asked=en), mine, r["answer"] if best is x else None, q["question"])
        if best is x and r["answer"] is not None and same(out["answer"], x["answer"]):  # two different answers: the better translation must also have more voices
            said = [v for n, v in (out.get("voices") or {"steps": out.get("second")}).items() if n not in ("quote", "six ways in Hindi")]  # a quote is the printed amount, before any rule
            if sum(same(v, x["answer"]) for v in said) <= sum(same(v, r["answer"]) for v in said):
                return out | dict(answer=None, cited=[], held=x["answer"], why="two ways of asking gave different answers")
        return out

    def vocabulary(self) -> str:
        """The titles of the documents and the first column of their tables: the words that a translation should use."""
        if getattr(self, "_words", None) is None:
            out = []
            for d, doc in list(self.lib.docs.items())[:40]:
                cells = [ln.strip().strip("|").split("|")[0].strip(" *") for p in doc["pages"] for ln in self.lib.read("md+el", p).splitlines() if ln.strip().startswith("|")]
                cells = [c for c in dict.fromkeys(cells) if re.search(r"[A-Za-z]{3}", c)]
                out.append(f"- {self.lib.cards[d].get('title')}: {', '.join(cells)[:300]}")
            self._words = "\n".join(out)
        return self._words

    def translated(self, q: dict) -> str:
        x = self.lib.model.ask([], hindi_words.prompt(q["question"], self.vocabulary()), 80, note=dict(kind="translate", how="with the words of the documents", q=q["id"]))
        return hindi_words.corrected(q["question"], x["text"])

    def checked(self, q: dict, r: dict, plan=None, voice: str | None = None, hindi: str = "") -> dict:
        lib, plain = self.lib, self.lib.english(q)
        found = plan[0][1] if plan else self.pages(plain)
        found = [p for x in found for p in (x if isinstance(x, list) else [x])]  # a question in Hindi was searched in several ways
        ranked = list(dict.fromkeys([*(r.get("cited") or []), *(r.get("shown") or []), *found]))
        docs = list(dict.fromkeys(lib.doc_of[p] for p in ranked))[:2]
        if not docs or r.get("engine"):  # a calculation over a whole table is checked by the table engine itself
            return r
        pages = [p for d in docs for p in lib.docs[d]["pages"][:5]]
        own = pages[:len(lib.docs[docs[0]]["pages"][:5])]
        en = r.get("asked") or plain
        x = self.ask2(q, "steps", STEPS.format(pages=self.whole(pages, "md+el"), q=en), 500)
        steps, said = last(x["text"]), r["answer"]
        r = r | dict(seconds=r["seconds"] + x["seconds"], second=steps)
        if said is not None and same(steps, said):
            return r
        ask = f"{hindi} (in English: {plain})" if hindi else en
        with ThreadPoolExecutor(5) as pool:
            jobs = {n: pool.submit(self.ask2, q, n, t.format(pages=self.whole(own, how), q=ask), 160) for n, (t, how) in VOICES.items()}
            if said is None and steps is not None:
                jobs["mistake"] = pool.submit(self.ask2, q, "mistake", JUDGE.format(pages=self.whole(own, "md+el"), q=ask, a=steps), 160)
                jobs["right"] = pool.submit(self.ask2, q, "right", RIGHT.format(pages=self.whole(pages, "md+el"), q=ask, a=steps), 160)
            got = {n: j.result() for n, j in jobs.items()}
        r["seconds"] += max(g["seconds"] for g in got.values())
        voices = {n: last(got[n]["text"], n == "quote") for n in VOICES}
        r["voices"] = voices = {"steps": steps, **voices}
        if voice is not None:
            voices["six ways in Hindi"] = voice
        others = [v for v in voices.values() if v is not None]
        if said is not None:
            base = {u for u in r.get("used") or () if re.fullmatch(r"[\d.]+", u) and float(u) > 1 and u != "100"}
            leaned = [s for d in docs for _, s, _ in self.rules_of(d) if s == r.get("rule") or s in (r.get("evidence") or "")]
            n = numbers(said)
            if len(n) == 1:  # who names the reduction (2,700 off 3,600) instead of the rest (900) also started from the same amount
                base |= {f"{float(u) - float(n[0]):g}" for u in base if float(u) > float(n[0]) and r.get("rule")}
            if any(compare(s, en) is False or not meant(s, en) for s in leaned):
                base = set()  # worked out with a rule that is for somebody else: the printed amount alone does not confirm it
            if any(same(said, v) or base & set(numbers(v)) for v in others):
                return r
            best = max(others, key=lambda v: sum(same(v, w) for w in others), default=None)
            if best is not None and sum(same(best, w) for w in others) >= 3:
                return self.given(r, best, pages, x["text"], "")
            return r | dict(answer=None, cited=[], held=said, why="a second reading of the pages does not confirm the answer")
        if steps is None:
            return r
        words = {n: re.findall(r"\b(RIGHT|WRONG|MISTAKE|CORRECT)\b", got[n]["text"]) for n in ("mistake", "right")}
        support = sum(same(steps, voices[n]) for n in VOICES)
        if support and support + sum(bool(w) and w[-1] in ("RIGHT", "CORRECT") for w in words.values()) >= 2:
            return self.given(r, steps, pages, x["text"], "")
        return r

    def given(self, r: dict, a: str, pages: list[str], steps: str, why: str) -> dict:
        """The answer of the second reader, with the pages it stands on: those of the quoted row and of the rules it used."""
        m = re.search(r"(?m)^\W*PRINTED\W*:?(.*)$", steps)
        ev = re.sub(r"\(?\bpage \d+\)?", "", m[1]).strip(" *\".") if m else ""
        text = {p: "\n".join(reading.plain(h, self.lib.read(h, p)) for h in ("md+el", "html")) for p in pages}
        cited = [p for p in pages if ev and ev.lower() != "none" and A.quoted_on(ev, text[p]) >= 0.95][:1] or [p for p in pages if set(numbers(a)) and set(numbers(a)) <= set(numbers(text[p]))][:1]
        if not cited:
            return r | dict(answer=None, cited=[], held=a, why=r.get("why") or "a second reading of the pages does not confirm the answer")
        return {k: v for k, v in r.items() if k not in ("used", "rule", "formula")} | dict(answer=a, cited=cited, evidence=ev, why=why, held=None, doubt=None)


class SecondAnswerer(_Second, CarefulAnswerer):
    pass


class SecondShelfAnswerer(_Second, CarefulShelfAnswerer):
    pass


__all__ = ["SecondAnswerer", "SecondShelfAnswerer", "compare", "meant", "verdict", "who"]

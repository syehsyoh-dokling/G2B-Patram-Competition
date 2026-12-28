"""The last step of every track: Patram puts the result of an engine into words, and code checks the words.

A text is shown only if
  - every number and code in it stands in the facts of the engine (or in the question),
  - it contains what the answer has to contain, and
  - it does not contradict the decision.
Otherwise it goes back to Patram once, with the reason. After that the plain sentences of the engine are shown instead.
So Patram chooses the words, never the numbers and never the decision.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_DATE = re.compile(r"\d{4}-\d{1,2}(-\d{1,2})?|\d{1,2}[/\-]\d{1,2}[/\-]\d{4}")
_WORDS = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


def _plain(tok: str) -> str:
    """One spelling for a number: '1,20,000.00' -> '120000', '07' -> '7'. Codes: capitals, no separators at the end."""
    t = tok.strip("-/.,")
    if re.fullmatch(r"\d[\d,]*(\.\d+)?", t):
        return f"{float(t.replace(',', '')):.4f}".rstrip("0").rstrip(".")
    return t.upper()


def _whole(text: str) -> set[str]:
    text = text.translate({0x966 + i: str(i) for i in range(10)})  # Devanagari digits
    return {_plain(m) for m in re.findall(r"\d[\d,]*\.\d+|[A-Za-z0-9][A-Za-z0-9/\-,]*", text) if re.search(r"\d", m)}


def _parts(tok: str) -> set[str]:
    """A date may be written in another way: 2026-12-03 = 3 December 2026. A bill number may not be taken apart: 'SYN/26-27/824' is no 'Rs 824'."""
    return {_plain(x) for x in re.split(r"[/\-]", tok)} if _DATE.fullmatch(tok) else set()


def tokens(text: str) -> set[str]:
    """Numbers and codes of a text, dates also in their parts."""
    out = _whole(text)
    return out | {p for x in out for p in _parts(x)}


@dataclass
class Said:
    text: str
    by: str                                   # "patram" or "engine" (the plain sentences)
    tries: list[dict] = field(default_factory=list)


def problems(text: str, facts: list[str], must: list[str], allow: str = "", forbid: tuple = (), most_words: int = 80, check=None) -> list[str]:
    out = []
    text = re.sub(r"(^|[\s:;,])\(?[1-4]\)(?=\s)", r"\1", text)  # numbers of a list, not values
    if not text.strip():
        return ["the text is empty"]
    if len(text.split()) > most_words:
        out.append(f"the text is longer than {most_words} words")
    known = tokens(" ".join(facts) + " " + allow)
    known |= {_WORDS[w] for w in re.findall(r"[a-z]+", " ".join(facts).lower()) if w in _WORDS}
    strange = [x for x in sorted(_whole(text)) if x not in known and not (_parts(x) and _parts(x) <= known)]
    if strange:
        out.append(f"{', '.join(strange)} is not in the facts")
    low, have = re.sub(r"\s+", " ", text.lower()), tokens(text) | {_WORDS[w] for w in re.findall(r"[a-z]+", text.lower()) if w in _WORDS}
    for m in must:
        need = _whole(m)
        ok = need <= have if need and re.fullmatch(r"[\s\d,./%\-A-Za-z]*", m) and len(m.split()) <= 2 else re.sub(r"\s+", " ", m.lower()) in low
        if not ok:
            out.append(f"{m} is missing")
    for pattern, why in forbid:
        if re.search(pattern, low):
            out.append(why)
    return out + (check(text) if check else [])


def say(ask, task: str, facts: list[str], must: list[str] = (), allow: str = "", forbid: tuple = (), most_words: int = 80, fallback: str | None = None, check=None) -> Said:
    """ask(prompt, max_tokens) -> text. check(text) -> further reasons for refusing it."""
    listed = "\n".join(f"- {f}" for f in facts)
    base = (f"RESULT OF THE CHECKING PROGRAM\n{listed}\n\n{task}\nUse only these facts. Copy numbers and codes exactly. Do not add a number, "
            f"a reason or advice of your own. At most {most_words} words, plain text.")
    prompt, log = base, []
    for _ in range(2):
        text = re.sub(r"\s+", " ", re.sub(r"[*#`]+", "", ask(prompt, 260))).strip().strip('"')
        bad = problems(text, facts, list(must), allow, forbid, most_words, check)
        log.append({"text": text, "problems": bad})
        if not bad:
            return Said(text, "patram", log)
        prompt = f"{base}\n\nA first version was refused, because {'; '.join(bad)}. Write a new text without this mistake."
    return Said(fallback or " ".join(facts), "engine", log)

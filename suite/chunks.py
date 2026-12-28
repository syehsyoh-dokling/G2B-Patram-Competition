"""Cut the text of a page into chunks for the search, so that every chunk is the page's own text, letter by letter.

  page text   what Patram read (or the text inside a PDF) without the signs of Markdown and HTML; words and numbers are untouched
  chunk       page_text[start:end], never a rewritten text. The heading above it, and the heads of its table, are kept beside it, not in it

Where may a cut be?  after a heading or a table; else after a sentence (. ? ! and the Hindi danda); else, in a very long sentence, between two words. Never
  inside a word, also not between a Hindi letter and its vowel sign, or in a joined letter;
  inside a number (1,00,494.00), a date (10 December 2026, 5 दिसंबर 2026), an amount with its unit (Rs 2,450.00 per tonne, 2,340 रुपये प्रति टन), a vehicle number, or "Rule 138";
  inside a row of a table.
Neighbours in running text share their last sentence, so an answer that needs two sentences is not lost at a cut.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "track2"))
from t2.words import index_text, strip_tags  # noqa: E402

SIZE, SHARE = 600, 200  # letters in a chunk of running text, and at most so many shared with the next one
JOIN = "\u200c\u200d"
WORD = re.compile(rf"\d+(?:[.,]\d+)*|[^\W\d_\u0900-\u097f]+|[\u0900-\u0963\u0970-\u097f{JOIN}]+|[\u0966-\u096f]+(?:[.,][\u0966-\u096f]+)*")
_N = r"[\d\u0966-\u096f][\d\u0966-\u096f.,/-]*"
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*|जनवरी|फ़?रवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|सितम्बर|अक्टूबर|अक्तूबर|नवंबर|नवम्बर|दिसंबर|दिसम्बर"
_PER = r"(?:\s*(?:per|प्रति)\s+[\w\u0900-\u097f]+)?"
WHOLE = re.compile("|".join((
    rf"{_N}\s*[^\W\d_]{{1,12}}\s+per\s+\w+",  # 0.20 mg per litre
    rf"(?:rs\.?|inr|₹|रु\.?|रू\.?|रुपये|रुपए)\s*{_N}(?:\s*(?:lakh|crore|लाख|करोड़|हज़ार|हजार)s?)?{_PER}",
    rf"{_N}\s*(?:per\s?cent|%|rupees|lakhs?|crores?|tonnes?|kg|km|hours?|days?|प्रतिशत|रुपये|रुपए|रु\.?|लाख|करोड़|हज़ार|हजार|टन|किलो|किमी|घंटे|घंटों|दिन|दिनों)(?![\w\u0900-\u097f]){_PER}",
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{_MONTH})\.?,?(?:\s+\d{{4}})?",
    rf"(?:{_MONTH})\s+\d{{1,2}}(?:st|nd|rd|th)?,?(?:\s+\d{{4}})?",
    r"\b[A-Z]{2}[ -]?\d{1,2}[ -]?[A-Z]{1,3}[ -]?\d{4}\b",
    rf"(?:no|nos|rule|section|page|article|para|clause|form|gstin|hsn|नियम|धारा|संख्या|सं|क्रमांक|पृष्ठ|खंड|प्ररूप)\.?\s*:?\s*[A-Z\d\u0966-\u096f][\w/.-]*",
)), re.I)
SHORT = re.compile(r"(?:^|[\s(])(?:rs|no|nos|dr|mr|mrs|ms|m/s|smt|shri|st|vs|viz|etc|e\.g|i\.e|ref|dt|sec|art|co|ltd|pvt|s\.o|g\.s\.r|[a-z]|\d{1,3}|रु|रू|डॉ|क्र|सं|श्री|पृ|[\u0904-\u0939])\.$", re.I)


@dataclass(frozen=True)
class Chunk:
    start: int
    end: int
    text: str
    head: str = ""  # what stands above it on the page; shown beside it, not as its text


# ---------------------------------------------------------------- the text of the page
def lines(reading: str) -> list[tuple[str, str]]:
    """-> (kind, text): h heading, c heads of a table, r row, p running text"""
    out: list[tuple[str, str]] = []
    para: list[str] = []
    table = False

    def close():
        if para:
            out.append(("p", " ".join(para)))
            para.clear()

    for part in re.split(r"(?is)(<table.*?(?:</table>|\Z))", reading):
        if part.lower().startswith("<table"):
            close()
            n = 0
            for ln in strip_tags(re.sub(r"\s*\n\s*", " ", part)).splitlines():
                if ln := " ".join(ln.split()):
                    out.append(("r" if n else "c", ln))
                    n += 1
            continue
        if re.search(r"</?[a-z][^>]*>", part, re.I):
            part = strip_tags(part)
        for ln in part.splitlines():
            s = " ".join(ln.split())
            if s.startswith("|"):
                close()
                cells = [c.strip().replace("**", "") for c in s.strip("|").split("|")]
                if not all(re.fullmatch(r":?-*:?", c) for c in cells):
                    out.append(("r" if table else "c", " | ".join(cells)))
                    table = True
                continue
            table = False
            if not s:
                close()
            elif re.match(r"#{1,6}\s", s) or re.fullmatch(r"\*\*[^*]+\*\*", s):
                close()
                out.append(("h", s.strip("#* ").replace("**", "")))
            else:
                if re.match(r"([-*•]|\(?\w{1,3}[.)])\s", s):  # a point of a list
                    close()
                para.append(re.sub(r"^[-*•]\s+", "", s).replace("**", ""))
    close()
    return [(k, t) for k, t in out if t]


# ---------------------------------------------------------------- where a cut may be
def _held(text: str) -> tuple[list[int], list[int]]:
    """Starts and ends of what stays whole."""
    a, b = [], []
    for m in WHOLE.finditer(text):
        a.append(m.start())
        b.append(m.end())
    return a, b


def _inside(i: int, held) -> bool:
    k = bisect_right(held[0], i - 1) - 1
    return k >= 0 and held[0][k] < i < held[1][k]


def whole(text: str, i: int) -> bool:
    """No letter, number or word is cut at i."""
    if i <= 0 or i >= len(text):
        return True
    a, b = text[i - 1], text[i]
    if unicodedata.category(b)[0] == "M" or b in JOIN or a in JOIN or unicodedata.combining(a) == 9:  # vowel sign, joiner, halant
        return False
    letter = lambda c: unicodedata.category(c)[0] in "LNM"  # noqa: E731
    if letter(a) and letter(b):
        return False
    return not (i + 1 < len(text) and b in ".,/-" and letter(a) and letter(text[i + 1]) or i > 1 and a in ".,/-" and letter(text[i - 2]) and letter(b))


def places(text: str, held=None) -> list[int]:
    """Every place between two words where a cut is allowed: right after white space."""
    held = held or _held(text)
    return [m.end() for m in re.finditer(r"\s+", text) if m.end() < len(text) and not _inside(m.end(), held) and not _inside(m.start(), held)]


def sentences(text: str) -> list[int]:
    """Where a new sentence begins."""
    held, out = _held(text), []
    for m in re.finditer(r"[.?!।॥][\"')\]]*\s+", text):
        i = m.end()
        if i >= len(text) or _inside(i, held):
            continue
        if text[m.start()] == "." and (SHORT.search(text[max(0, m.start() - 12):m.start() + 1]) or text[i].islower()):
            continue
        out.append(i)
    return out


def _long(text: str, size: int) -> list[int]:
    """Cuts in a sentence that is too long: between two words, or between two whole letters if it has no gaps at all."""
    ok, out, at = places(text), [], 0
    while len(text) - at > size:
        near = [i for i in ok if at < i <= at + size]
        if not near:
            near = [i for i in range(at + size, at, -1) if whole(text, i)][:1] or [i for i in range(at + size, at, -1) if unicodedata.category(text[i])[0] != "M" and text[i] not in JOIN and text[i - 1] not in JOIN and unicodedata.combining(text[i - 1]) != 9][:1]
            if not near:
                break
        at = near[-1]
        out.append(at)
    return out


# ---------------------------------------------------------------- the chunks
def cut(reading: str, size: int = SIZE, share: int = SHARE) -> tuple[str, list[Chunk]]:
    """-> the text of the page, and its chunks"""
    parts, at = [], 0
    for kind, t in lines(reading):
        parts.append((kind, at, at + len(t)))
        at += len(t) + 1
    text = "\n".join(t for _, t in lines(reading))
    out: list[Chunk] = []
    head = cols = ""
    run: list[tuple[int, int]] = []  # sentences of running text that wait

    def close():
        if not run:
            return
        k = 0
        while k < len(run):
            j = k
            while j + 1 < len(run) and run[j + 1][1] - run[k][0] <= size:
                j += 1
            out.append(Chunk(run[k][0], run[j][1], text[run[k][0]:run[j][1]], head))
            if j + 1 >= len(run):
                break
            back = j > k and run[j][1] - run[j][0] <= share and run[j + 1][1] - run[j][0] <= size
            k = j if back else j + 1
        run.clear()

    for n, (kind, a, b) in enumerate(parts):
        if kind == "p":
            s = text[a:b]
            begins = [0, *sentences(s), len(s)]
            for x, y in zip(begins, begins[1:]):
                stops = [x, *(x + i for i in _long(s[x:y], size)), y]
                run += [(a + p, a + p + len(s[p:q].rstrip())) for p, q in zip(stops, stops[1:]) if s[p:q].strip()]
            continue
        close()
        if kind == "h":
            head, cols = text[a:b], ""
            if n + 1 == len(parts) or parts[n + 1][0] == "h":  # nothing of its own below it
                out.append(Chunk(a, b, head))
        else:
            if kind == "c":
                cols = text[a:b]
                if n + 1 < len(parts) and parts[n + 1][0] == "r":
                    continue
            out.append(Chunk(a, b, text[a:b], " · ".join(x for x in (head, cols if kind == "r" else "") if x)))
    close()
    return text, sorted(out, key=lambda c: c.start)


# ---------------------------------------------------------------- what is shown of a chunk
def alike(text: str) -> str:
    """For comparing only: Hindi words that are written in two ways become one (डीज़ल = डीजल, जलगाँव = जलगांव)."""
    text = re.sub("[\u0929\u0931\u0934\u0958-\u095f]", lambda m: unicodedata.normalize("NFD", m[0]), text)
    return re.sub("[\u093c\u200c\u200d]", "", text).replace("\u0901", "\u0902")


def _same(word: str, asked: list[str], plain: set[str]) -> bool:
    w = alike(word.lower())
    return any(w.startswith(a) for a in asked) or bool(plain & set(index_text(w).split()))


def show(text: str, asked: list[str], most: int = 220, marks: tuple[str, str] = ("\u0001", "\u0002")) -> str:
    """The part of a text around the words that were asked for: the text itself, begun and ended between two words, with the words marked."""
    asked = [alike(t) for t in asked]
    low = [x for t in asked for x in WORD.findall(t.lower())]
    plain = set(index_text(" ".join(asked)).split())
    hits = [(m.start(), m.end()) for m in WORD.finditer(text) if _same(m[0], low, plain)]
    a, b = 0, len(text)
    if len(text) > most:
        held = _held(text)
        ok = [0, *places(text, held), len(text)]
        best = max(range(len(hits)), key=lambda k: (len({text[x:y].lower() for x, y in hits[k:] if y <= hits[k][0] + most - 40}), -k), default=None)
        want = max(0, (hits[best][0] if hits else 0) - 40)
        a = min((i for i in ok if want <= i <= (hits[best][0] if hits else 0)), default=max((i for i in ok if i <= want), default=0))
        b = max((i for i in ok if a < i <= a + most), default=next(i for i in ok if i > a))
    out, at = [], a
    end = a + len(text[a:b].rstrip())
    for x, y in hits:
        if a <= x and y <= end:
            out += [text[at:x], marks[0], text[x:y], marks[1]]
            at = y
    out.append(text[at:end])
    return ("… " if a else "") + "".join(out) + (" …" if end < len(text.rstrip()) else "")

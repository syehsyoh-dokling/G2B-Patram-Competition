"""Hindi questions, second version: an engine helps Patram with the words it mistakes.

Asked for a plain translation, Patram turned kabaddi into football and kilowatt into kilometers. Such words are spelled in Hindi as they sound in
English (or the other way round), so code can find them: it writes each Hindi word in Latin letters and looks for a word of the library with the
same sound. No dictionary and no list made by hand.

  1. engine   a Hindi word that sounds exactly like a word of the library is written in Latin letters (कबड्डी -> kabaddi, किलोवाट -> kilowatt)
  2. Patram   translates the question, in which these words already stand in English
  3. engine   every number and every word written in step 1 must stand in the translation; otherwise Patram is asked once more

A first version gave Patram a list of words that sound alike as hints. It made the answers worse (7 of 18 instead of 12 on the development
questions), because loose matches such as "sheet" for sahayata (help) were taken over.
"""
from __future__ import annotations

import difflib
import re

from .words import index_text

CONSONANTS = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ",
                      "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h l".split()))
VOWELS = dict(zip("अआइईउऊऋएऐओऔऑऍ", "a aa i i u u ri e ai o au o e".split()))
SIGNS = dict(zip("ािीुूृेैोौॉॅ", "aa i i u u ri e ai o au o e".split()))
NUKTA = {"क": "k", "ख": "kh", "ग": "g", "ज": "z", "ड": "r", "ढ": "rh", "फ": "f"}
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
WORDS = re.compile(r"[\u0900-\u097F]+")

PLAIN = "Translate this question to English. Write only the translation.\n"
MIXED = ("Translate this question to English. Some of its words already stand in English: keep them as they are. Keep every number. "
         "Write only the translation.\n")
AGAIN = "These must stand in the translation: {missing}.\n"


def latin(word: str) -> str:
    """कबड्डी -> kabaddi. The a that Hindi does not speak at the end of a word is left out."""
    out, chars = [], list(word.replace("\u095c", "ड\u093c").replace("\u095d", "ढ\u093c").replace("\u095b", "ज\u093c").replace("\u095e", "फ\u093c"))
    for i, c in enumerate(chars):
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if c in CONSONANTS:
            if nxt == "\u093c":
                out.append(NUKTA.get(c, CONSONANTS[c]))
                nxt = chars[i + 2] if i + 2 < len(chars) else ""
            else:
                out.append(CONSONANTS[c])
            if nxt and nxt not in SIGNS and nxt != "\u094d":
                out.append("a")
        elif c in VOWELS:
            out.append(VOWELS[c])
        elif c in SIGNS:
            out.append(SIGNS[c])
        elif c in "\u0902\u0901":
            out.append("n")
    return "".join(out)


def sound(word: str) -> str:
    """One spelling for what sounds alike in both languages: kilowatt, kilovaat -> kilovat."""
    w = word.lower()
    for a, b in (("tion", "shan"), ("ck", "k"), ("ph", "f"), ("ee", "i"), ("oo", "u"), ("w", "v"), ("q", "k"), ("x", "ks"), ("th", "t"), ("dh", "d"), ("bh", "b"), ("kh", "k"),
                 ("gh", "g"), ("chh", "ch"), ("z", "s"), ("y", "i")):
        w = w.replace(a, b)
    w = re.sub(r"c(?=[eiy])", "s", w)
    w = re.sub(r"c(?!h)", "k", w)
    return re.sub(r"(.)\1", r"\1", w)


def alike(hindi: str, english: str) -> float:
    """0 unless the consonants are the same, else how much of the whole word is."""
    a, b = sound(latin(hindi)), sound(english)
    bones = lambda w: re.sub(r"[aeiou]", "", w)
    if len(a) < 4 or len(b) < 4 or bones(a) != bones(b):
        return 0.0
    whole = difflib.SequenceMatcher(None, a, b).ratio()
    return whole if whole >= (0.72 if len(bones(a)) > 2 else 0.85) else 0.0


def loans(question: str, words: set[str]) -> dict[str, str]:
    """{Hindi word: the word of the library that sounds the same}"""
    out = {}
    for h in dict.fromkeys(WORDS.findall(question)):
        score, word = max(((alike(h, w), w) for w in sorted(words) if w.isalpha()), default=(0, ""))
        if score:
            out[h] = word
    return out


def missing(question: str, english: str, found: dict) -> list[str]:
    have, digits = set(index_text(english).split()), re.findall(r"\d+(?:[.,]\d+)*", question.translate(DIGITS))
    return [n for n in digits if n not in english] + [w for w in found.values() if not set(index_text(w).split()) <= have]


def translate(model, question: str, words: set[str], qid: str = "") -> str:
    """The question in English."""
    found = loans(question, words)
    mixed = WORDS.sub(lambda m: found.get(m[0], m[0]), question)
    ask = lambda head: model.ask([], head + mixed, 120, note=dict(kind="translate2", q=qid))["text"].strip()
    english = ask(MIXED if found else PLAIN)
    gone = missing(question, english, found)
    if gone:
        second = ask((MIXED if found else PLAIN) + AGAIN.format(missing=", ".join(gone)))
        english = second if len(missing(question, second, found)) < len(gone) else english
    return english

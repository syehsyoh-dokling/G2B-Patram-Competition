"""Text handling shared by the index, the check and the scorer: words, numbers, dates."""
from __future__ import annotations

import html
import re
import unicodedata

_STOP = set("""a an the of in on at to for from by with and or is are was were be been do does did has have had can may must will would should
what which who whom when where how many much long far there it its this that these those as if then than under per about into
i we you they he she one get give given please tell me""".split())
_STOP_HI = set("का की के में है हैं को से पर और या क्या कितना कितनी कितने किस किन कब कौन कहाँ तक लिए एक यह वह हो होता होती होते जाता जाती जाते ने भी कर करना करने "
               "करता करती पड़ता मिलती मिलता गए गई गया अभी".split())
_MONTHS = {m: m[:3] for m in "january february march april june july august september october november december".split()}  # July = Jul
_NUM = r"\d+(?:,\d+)*(?:\.\d+)?"
_TOKEN = re.compile(rf"{_NUM}|[a-z]+|[\u0900-\u0963\u0970-\u097f]+")
_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def number(s: str) -> str:
    """'1,20,000' -> '120000', '7.50' -> '7.5', '05' -> '5'"""
    s = s.replace(",", "")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.lstrip("0") or "0"


def numbers(text: str) -> list[str]:
    return [number(m) for m in re.findall(_NUM, text.translate(_DIGITS))]


_WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty".split(),
                  "1 2 3 4 5 6 7 8 9 10 11 12 15 20 30".split()))
_SHARES = {"half": ("50", "0.5", "2"), "double": ("2", "200"), "doubled": ("2", "200"), "twice": ("2",), "quarter": ("25", "0.25", "4"),
           "once": ("1",), "cent": ("100",), "percent": ("100",)}


_TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
_HI_WORDS = dict(zip("एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस चौबीस पच्चीस तीस चालीस अड़तालीस पचास साठ बहत्तर पचहत्तर अस्सी नब्बे".split(),
                     (*range(1, 21), 24, 25, 30, 40, 48, 50, 60, 72, 75, 80, 90)))
_HI_TIMES = {"सौ": 100, "हजार": 1000, "लाख": 100_000, "करोड": 10_000_000}


def hindi_numbers(text: str) -> set[str]:
    """Numbers written as Hindi words: 'पचास हजार' holds 50 and 50000."""
    ws, out = [w.replace("\u093c", "").replace("ँ", "ं") for w in re.findall(r"[\u0900-\u0963]+", unicodedata.normalize("NFD", text))], set()
    known = {unicodedata.normalize("NFD", k).replace("\u093c", ""): v for k, v in _HI_WORDS.items()}
    for i, w in enumerate(ws):
        if w in known:
            out |= {str(known[w])} | ({str(known[w] * _HI_TIMES[ws[i + 1]])} if ws[i + 1:] and ws[i + 1] in _HI_TIMES else set())
    return out


def word_pairs(text: str) -> set[str]:
    """'twenty-four hours' holds 24."""
    ws = re.findall(r"[a-z]+", text.lower())
    return {str(_TENS[a] + int(_WORDS[b])) for a, b in zip(ws, ws[1:]) if a in _TENS and len(_WORDS.get(b, "10")) == 1}


def numbers_said(text: str) -> set[str]:
    """Numbers printed as digits or as words: 'four books' holds 4, 'half of the fee' holds 50 (per cent)."""
    ws = re.findall(r"[a-z]+", text.lower())
    return set(numbers(text)) | hindi_numbers(text) | word_pairs(text) | {_WORDS[w] for w in ws if w in _WORDS} | {n for w in ws for n in _SHARES.get(w, ())}


def stem(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    for end in ("ing", "ed"):
        if len(w) > len(end) + 3 and w.endswith(end):
            return w[: -len(end)]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def words(text: str, keep_stop: bool = False) -> list[str]:
    out = []
    for t in _TOKEN.findall(re.sub("[\u200c\u200d]", "", text).lower().translate(_DIGITS)):  # invisible joiners cut Hindi words in two
        if t[0].isdigit():
            out.append(number(t))
        elif keep_stop or (t not in _STOP and t not in _STOP_HI):
            out.append(_MONTHS.get(t) or stem(t) if t.isascii() else t)
    return out


def index_text(text: str) -> str:
    """Words as plain ASCII, so that the shared DuckDB BM25 index (which only knows a-z and 0-9) also takes Devanagari."""
    return " ".join(w if w.isascii() else "hi" + w.encode("utf-16-be").hex() for w in words(text))


def no_style(t: str) -> str:
    """HTML without style sheets, scripts, comments and attributes other than spans (Patram adds CSS even when told not to)."""
    t = re.sub(r"(?is)<(style|script|head)\b.*?</\1>|<!--.*?-->|<!doctype[^>]*>|<meta[^>]*>", "", t)
    t = re.sub(r"<([a-zA-Z]\w*)\b([^>]*)>", lambda m: "<" + m[1] + "".join(re.findall(r'\s(?:row|col)span="?\d+"?', m[2])) + ">", t)
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t]+", " ", t)).strip()


def strip_tags(t: str) -> str:
    t = no_style(t)
    t = re.sub(r"(?i)</t[dh]>\s*<t[dh][^>]*>", " | ", t)
    t = re.sub(r"(?i)<(br|/p|/h\d|/tr|/li|/caption|/table)[^>]*>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t]+", " ", t)).strip()


def unfence(t: str) -> str:
    m = re.match(r"\s*```[a-zA-Z]*\s*\n(.*?)(\n```\s*)?$", t, re.S)
    return m.group(1) if m else t


_NAMES = "january february march april may june july august september october november december".split()
_MONTH = {k: i for i, m in enumerate(_NAMES, 1) for k in (m, m[:3])} | {"sept": 9}
_HI_MONTH = {"जनवरी": 1, "फरवरी": 2, "मार्च": 3, "अप्रैल": 4, "मई": 5, "जून": 6, "जुलाई": 7, "अगस्त": 8, "सितंबर": 9, "अक्टूबर": 10, "नवंबर": 11, "दिसंबर": 12}


def dates(text: str) -> set[tuple[int, int]]:
    """Day and month of every date in the text."""
    t, out = text.lower().translate(_DIGITS), set()
    for d, m in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]{3,9}|[\u0900-\u097f]+)", t):
        k = _MONTH.get(m) if m.isascii() else _HI_MONTH.get(m)
        if k:
            out.add((int(d), k))
    for m, d in re.findall(r"\b([a-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!\.\d)", t):
        if m in _MONTH:
            out.add((int(d), _MONTH[m]))
    for y, m, d in re.findall(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t):
        out.add((int(d), int(m)))
    for d, m, y in re.findall(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{2,4})\b", t):
        out.add((int(d), int(m)))
    return out

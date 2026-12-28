"""The only file of Track 4 that touches the shared code of track1/, track3/ and patram_orch/.

If one of those files changes, this is the place to look. Nothing here writes outside track4/.
"""
from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (ROOT / "track3", ROOT / "track1", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import review as _review  # noqa: E402
import run_reference as _ref  # noqa: E402
import run_trust as _run_trust  # noqa: E402
import trust as _trust  # noqa: E402

rules = _trust.rules
CHECK_DATE = _run_trust.CHECK_DATE  # the fixed "today" of the labelled sets
HEADER_BOX = (0, 0, 1, _review.HEADER_PART)
GSTIN_PARTS = _review.GSTIN_PARTS
GSTIN_PROMPT = _review.GSTIN_PROMPT
TOTALS_PROMPT = _review.TOTALS_PROMPT

gstin_ok = rules.gstin_ok
allowed_rates = rules.allowed_rates
norm = _trust.norm                       # one comparable form per value
same_number = _review._same              # invoice numbers without "/" and "-"
distance = _review._distance
crop = _review.header_image              # (src, dst, box, most)

_DIGITS = {0x966 + i: str(i) for i in range(10)}
_MONTHS = {w: m for m, words in {
    "Jan": "जनवरी", "Feb": "फरवरी फ़रवरी", "Mar": "मार्च", "Apr": "अप्रैल", "May": "मई", "Jun": "जून", "Jul": "जुलाई", "Aug": "अगस्त", "Sep": "सितंबर सितम्बर",
    "Oct": "अक्टूबर अक्तूबर", "Nov": "नवंबर नवम्बर", "Dec": "दिसंबर दिसम्बर"}.items() for w in words.split()}
_LABELS = [("CGST", r"सी\s*जी\s*एस\s*टी|केंद्रीय कर"), ("SGST", r"एस\s*जी\s*एस\s*टी|राज्य कर"), ("IGST", r"आई\s*जी\s*एस\s*टी|एकीकृत कर"), ("taxable", r"कर\s*योग्य"), ("round", r"पूर्णांक|राउंड"), ("grand", r"कुल\s*(राशि|योग|जोड़|देय)|महायोग|सकल")]


def latin(text) -> str:
    """Devanagari digits as 0-9. Nothing else of the text changes."""
    return str(text or "").translate(_DIGITS)


def first_object(text):
    """The first JSON object in an answer."""
    return _ref.first_object(latin(text))


def one_value(text, key):
    """The answer to a question with one key."""
    return _review._value(latin(text), key)


def printed_date(text) -> str | None:
    """'02-10-25' or '2 मई 2026' -> '2025-10-02', '2026-05-02'"""
    t = latin(text)
    for word, short in _MONTHS.items():
        t = t.replace(word, short)
    return _review.printed_date(t)


def printed_totals(text) -> dict:
    """The copied totals block -> amounts. Hindi labels count as the English ones."""
    t = latin(text)
    for word, rx in _LABELS:
        t = re.sub(rx, f" {word} ", t)
    return _review.printed_totals(t)


def track3_fields(raw: dict, today: date = CHECK_DATE) -> tuple[dict, dict]:
    """(Patram alone, full Track 3 pipeline) per field, replayed from saved answers of track3/run_trust.py."""
    a, b = _run_trust.parse(raw["A"]), _run_trust.parse(raw["B"])

    def ask(k, *_):
        return raw.get(k, "[]")

    alone = _trust.judge(a, b, "single", today)
    try:
        full = _review.judge(_review.run(a, b, ask, today), today)
    except KeyError:
        full = {}
    return alone, full


def openai_reader(base_url: str, model: str = "auto"):
    """generate(image, prompt, max_tokens) for a hosted or self-hosted Patram. The key stays in patram_orch/reader.py."""
    from patram_orch.reader import PatramOpenAI

    r = PatramOpenAI(base_url=base_url, model_id=model)
    return lambda image, prompt, max_tokens: r._chat(image, prompt, schema=False, max_tokens=max_tokens)


def hf_constants() -> tuple[str, str, tuple]:
    from patram_orch import reader

    return reader.MODEL_ID, reader.REVISION, reader.STOP_TOKENS

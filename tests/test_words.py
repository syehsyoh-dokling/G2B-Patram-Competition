"""Questions in five Indian languages, and one value of one invoice out of what the gate has checked. No model."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import words  # noqa: E402

N = "SYN/26-27/5417"


@pytest.mark.parametrize("question, want", [
    (f"{N} বিলের মোট টাকা কত?", "grand_total"), (f"બિલ {N} માં કેટલા પેકેજ છે?", "packages"), (f"{N} பில்லின் சரக்கு எந்த லாரியில் வந்தது?", "vehicle_number"),
    (f"ಬಿಲ್ {N} ರ ಒಟ್ಟು ಮೊತ್ತ ಎಷ್ಟು?", "grand_total"), (f"What is the total of invoice {N}?", "grand_total"), (f"Which vehicle carried the goods of invoice {N}?", "vehicle_number"),
    # these need a search
    (f"What is the total tax of invoice {N}?", None), (f"What is the total of invoices {N} and SYN/26-27/5418?", None), ("কত দিনের মধ্যে টাকা পরিশোধ করতে হবে?", None),
    (f"{N} বিলের কর কত?", None), (f"Why was invoice {N} stopped?", None), (f"बिल {N} का कुल मूल्य कितना है?", None)])
def test_one_value_of_one_bill(question, want):
    assert words.one_value(question) == (want and (N, want))


def test_a_word_counts_only_at_its_beginning():
    assert "price" not in words.meanings("গুদামের ভাড়া মাসে কত?").values()  # the word for a warehouse ends in the word for a price


def test_patram_translates_and_the_program_keeps_the_number():
    seen = []

    def ask(prompt, n):
        seen.append(prompt)
        return " What is the total amount of the bill?\n"

    assert words.english(ask, f"{N} বিলের মোট টাকা কত?", ["Konkan Supplies"]) == f"What is the total amount of the bill? ({N})"
    assert "মোট টাকা = total amount" in seen[0] and "Konkan Supplies" in seen[0]
    assert words.english(ask, "What is it?") == "What is it?" and words.english(ask, "यह क्या है?") == "यह क्या है?" and len(seen) == 1


def test_the_value_comes_from_the_gate(monkeypatch, tmp_path):
    from test_accounts import fresh

    library = fresh(monkeypatch, tmp_path, "suite.modules.library", SUITE_MODE="demo")
    trip = lambda total, outcome="GO": {"module": "trucks", "outcome": outcome, "files": {"1 Tax invoice.jpg": ["Tax invoice"]}, "values": {"Tax invoice": {"invoice_number": N, "grand_total": total}}}  # noqa: E731
    monkeypatch.setattr(library.store, "rows", lambda sql, args=(): [{"id": 7, "name": "a/1 Tax invoice.jpg", "pages": 1}])
    ask = f"What is the total of invoice {N}?"

    def got(*trips, folder=""):
        library._state["notes"] = {f"trip{k}": [t] for k, t in enumerate(trips)}
        return library.checked(ask, folder)

    x = got(trip(43365.0))
    assert x["answer"] == f"The total of invoice {N} is Rs 43,365.00." and x["sources"][0]["document"] == 7
    assert got(trip(43365.0), trip(43365.0)) and got(trip(43365.0), trip(99.0)) is None  # two trucks, two totals: a person looks at the pages
    assert got(trip(43365.0, "HOLD")) is None and got() is None and got(trip(43365.0), folder="other") is None


def test_the_new_questions_were_written_before_the_run():
    import hashlib

    rows = [x.split(maxsplit=1) for x in (ROOT / "suite/whole/FROZEN_languages3.txt").read_text(encoding="utf-8").splitlines()]
    digest, name = next((a, b.lstrip("*")) for a, b in rows if b.endswith("questions_languages3.json"))
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest and len(json.loads((ROOT / name).read_text(encoding="utf-8"))) == 20

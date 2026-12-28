"""System V: conditions compared by code, and what the second reader may change."""
import sys
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]
from t2.second import _Second, compare, last, meant, verdict  # noqa: E402
from t2.hindi_words import corrected, hour, prompt  # noqa: E402

NIGHT = "Between 10 pm and 5 am an extra Rs 25 is charged."


@pytest.mark.parametrize("rule, question, holds", [
    (NIGHT, "What does the bus cost at noon?", False),
    (NIGHT, "What does the bus cost at 11 pm?", True),
    (NIGHT, "What does the bus cost at 2 am?", True),
    (NIGHT, "What does the bus cost?", None),
    ("After 8 pm Rs 200 are added.", "What does the hall cost until 10 pm?", True),
    ("Farmers with less than 2 hectares pay one quarter.", "What does a farmer with 9 hectares pay?", False),
    ("Farmers with less than 2 hectares pay one quarter.", "What does a farmer with one hectare pay?", True),
    ("Persons above 65 years pay half.", "What does a man of 70 pay?", True),
    ("Persons above 65 years pay half.", "What does a woman of 65 years pay?", False),
    ("From November to February prices are 10 per cent lower.", "What does it cost in January?", True),
    ("From November to February prices are 10 per cent lower.", "What does it cost in March?", False),
    ("On Sundays it costs 25 per cent more.", "What does it cost on a Tuesday?", False),
    ("After the seventh day the room costs half.", "What does a room cost on the ninth day?", True),
    ("If it is paid after the 10th of the month, it is increased.", "What must be paid on the 20th of the month?", True),
    ("Who buys more than 50 saplings gets 20 per cent off.", "What does a farmer pay who buys 80 saplings?", True),
    ("From the fifth night on the room costs 20 per cent less.", "What does a room cost on the fifth night?", True),
    ("Members pay 10 per cent less.", "What does a member of 40 years pay?", None),
])
def test_code_compares_the_condition(rule, question, holds):
    assert compare(rule, question) is holds


def test_a_rule_for_somebody_else():
    clubs = "Registered clubs pay 35 per cent less for the big hall."
    assert not meant(clubs, "What does a family pay for the big hall?") and meant(clubs, "What does a registered club pay for the big hall?")
    assert verdict(clubs, "How much deposit is paid for the big hall?", {"steps"}) == "no"
    assert verdict(clubs, "How much deposit is paid for the big hall?", {"case", "change", "steps"}) == "open"  # many votes: a person must look
    assert meant("Pupils under 16 years are members free of charge.", "What does a girl of 12 pay?")


def test_a_condition_that_the_question_does_not_name():
    assert verdict("From the fifth night on the room costs 20 per cent less.", "What does the room cost for one night in May?", {"steps"}) == "no"
    assert verdict("Persons above 60 years pay half of the ticket.", "What does each adult pay for a ticket?", {"steps"}) == "no"
    assert verdict("Persons above 60 years pay half of the ticket.", "What does an old person pay for a ticket?", {"case", "change", "steps"}) == "holds"
    assert meant("Who loses the parking slip pays Rs 90 more.", "What does a driver pay who lost the slip?")


def test_code_goes_before_the_votes():
    assert verdict(NIGHT, "What does the bus cost at noon?", {"case", "change", "steps", "why", "clerk"}) == "no"
    assert verdict(NIGHT, "What does the bus cost at 11 pm?", {"steps"}) == "holds"


def test_the_hindi_words_correct_the_translation():
    assert corrected("रविवार को एक्स-रे की फीस कितनी है?", "What is the fee on Saturday?") == "What is the fee on Sunday?"
    assert "72 years" in corrected("72 साल के व्यक्ति के लिए कितनी फीस है?", "What is the fee for an old person?")
    assert corrected("फीस कितनी है?", "What is the fee?") == "What is the fee?"
    assert corrected("पुस्तकालय शाम को कितने बजे बंद होता है?", "What time does the library close on Saturday?") == "What time does the library close?"
    assert corrected("रात 1 बजे पार्किंग का शुल्क कितना है?", "What is the parking fee at 1 PM?") == "What is the parking fee at 1 am?"


def test_a_person_that_the_translation_lost():
    assert "soldier" in corrected("सैनिक के बच्चे के लिए शुल्क कितना है?", "What is the price for a child?")
    assert corrected("किसान को कितना देना होता है?", "What does a farmer pay?") == "What does a farmer pay?"


def test_the_hour_in_hindi():
    assert hour("शाम 6 बजे") == "6 pm" and hour("सुबह सात बजे") == "7 am" and hour("रात 11 बजे") == "11 pm"
    assert hour("शाम को कितने बजे बंद होता है?") is None and hour("5 बजे") is None


def test_the_translation_gets_the_words_and_the_price():
    p = prompt("बकरी की जाँच कितने की है?", "- Animal clinic: Cow, Goat")
    assert "बकरी = goat" in p and "amount of money" in p and "amount of money" not in prompt("पुस्तकालय किस दिन बंद रहता है?", "")


def test_an_hour_is_no_amount():
    from t2.second import _TIME
    assert _TIME.search("5.15 pm") and _TIME.search("7 बजे") and not _TIME.search("Rs -3.15") and not _TIME.search("850 Rs")
    assert "At what time" in prompt("पुस्तकालय कितने बजे बंद होता है?", "")


def test_last_answer():
    assert last("THING: a\nANSWER: Rs 40") == "Rs 40" and last("ANSWER: not found") is None and last("no line") is None


class _Lib:
    docs, doc_of, model = {"D": {"pages": ["D-1"]}}, {"D-1": "D"}, None

    def read(self, how, page):
        return "Registered clubs pay 50 per cent less.\n\n| Hall | Rs |\n|---|---|\n| Big hall | 400 |\n| Small hall | 90 |"

    def english(self, q):
        return q["question"]


class _Case(_Second):
    lib = _Lib()

    def __init__(self, **say):
        self.say = say

    def ask2(self, q, how, text, size):
        return dict(text=self.say.get(how, "ANSWER: not found" if how in ("steps", "quote") else "not found"), seconds=1.0)


Q = dict(id="x", lang="en", question="What does a family pay for the big hall?")
PLAN = [("", ["D-1"])]
SAID = dict(answer="Rs 400", cited=["D-1"], shown=["D-1"], evidence="Big hall | 400", why="", seconds=1.0)
AGREE = {"steps": "PRINTED: Big hall | 400\nANSWER: Rs 400", "short": "400", "short, JSON": "400", "quote": "Big hall | 400\nANSWER: 400"}


def test_an_answer_that_nobody_confirms_is_not_given():
    r = _Case().checked(Q, SAID, PLAN)
    assert r["answer"] is None and r["held"] == "Rs 400" and r["cited"] == []


def test_one_voice_is_enough_to_confirm():
    assert _Case(short="Rs 400").checked(Q, SAID, PLAN)["answer"] == "Rs 400"


def test_three_voices_replace_a_wrong_answer():
    r = _Case(**AGREE).checked(Q, SAID | dict(answer="Rs 90", evidence="Small hall | 90"), PLAN)
    assert "400" in r["answer"] and r["cited"] == ["D-1"]


def test_the_printed_amount_confirms_only_a_rule_that_is_for_this_case():
    used = SAID | dict(answer="Rs 200", used=["400", "0.5"], evidence="Registered clubs pay 50 per cent less.")
    one = _Case(quote="Big hall | 400\nANSWER: 400")
    assert one.checked(Q, used, PLAN)["answer"] is None
    assert one.checked(Q | dict(question="What does a registered club pay for the big hall?"), used, PLAN)["answer"] == "Rs 200"


def test_an_empty_answer_is_filled_only_with_support():
    empty = SAID | dict(answer=None, cited=[], evidence="")
    assert _Case(steps=AGREE["steps"]).checked(Q, empty, PLAN)["answer"] is None
    assert _Case(steps=AGREE["steps"], short="400", right="RIGHT").checked(Q, empty, PLAN)["answer"] == "Rs 400"

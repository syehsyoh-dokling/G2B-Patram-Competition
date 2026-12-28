"""System R: what code reads from a rule, how amounts are worked out, and when no amount is given."""
import sys
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]
import benchmark_worn as W  # noqa: E402
from t2.rules import AMOUNT, NOT_AMOUNT, PRINTED_TOTAL, _Rules, apply, changes, verdict, yes  # noqa: E402


@pytest.mark.parametrize("text, change", [
    ("Students who show their card pay 40 per cent less.", ("*", 0.6)),
    ("On Sundays an X-ray costs 25 per cent more.", ("*", 1.25)),
    ("Parcels over the limit cost one and a half times the price.", ("*", 1.5)),
    ("For places in the hills the charge is 2.5 times as high.", ("*", 2.5)),
    ("Pensioners pay Rs 30 less for the yearly card.", ("-", 30)),
    ("At night an extra Rs 1,200 is charged.", ("+", 1200)),
    ("Rs 75 are added for a letter by post.", ("+", 75)),
    ("Children under five years enter free of charge.", ("=", 0)),
    ("Soldiers pay nothing for the ferry.", ("=", 0)),
])
def test_code_reads_the_change(text, change):
    kind, x, _ = changes(text)
    assert (kind, round(x, 6)) == change


@pytest.mark.parametrize("text", ["The office is open from 9 am to 5 pm.", "Kerosene for lamps costs Rs 74 a litre.", "The hall is free from Monday on.", "One pays 10 per cent less, the other 20 per cent less."])
def test_no_change_or_not_clear(text):
    assert changes(text) is None


def test_amounts():
    assert apply(500, [("*", 0.85, "")]) == 425
    assert apply(100, [("*", 0.5, ""), ("*", 1.2, "")]) == 60
    assert apply(100, [("+", 5, ""), ("-", 20, "")]) == 85
    assert apply(100, [("*", 0.5, ""), ("+", 5, "")]) is None  # which comes first? the document does not say
    assert apply(100, [("=", 0, ""), ("*", 2, "")]) == 0


def test_which_questions():
    assert AMOUNT.search("What does a pupil pay for lunch?") and not NOT_AMOUNT.match("What does a pupil pay for lunch?")
    for q in ("When must the fee be paid?", "For how many days is the pass valid?", "What discount do clubs get on the fee?"):
        assert NOT_AMOUNT.match(q)


def test_the_total_of_a_bill_is_not_added_up():
    assert PRINTED_TOTAL.search("What is the grand total of invoice 738?") and PRINTED_TOTAL.search("What is the total of the bill of Navkar?")
    assert not PRINTED_TOTAL.search("What is the total of all fees in the table?")


def test_verdict():
    rule = "Children of soldiers pay half of the transport charge."
    assert verdict(rule, "What is the transport charge for the child of a soldier?", {"steps"}) == "holds"
    assert verdict(rule, "What does a teacher pay for lunch?", {"steps"}) == "no"
    assert verdict(rule, "What does a teacher pay for lunch?", {"case", "why"}) == "open"
    second = "A second weighing of the same truck on the same day is charged at half."
    assert verdict(second, "What does it cost to weigh a truck now?", {"steps"}) != "holds"  # "second" is not in the question


def test_a_rule_with_a_date_needs_a_date_in_the_question():
    late = "If the transport charge is paid after the 10th of the month, it is increased by 5 per cent."
    assert verdict(late, "What does the transport cost per month in zone A?", {"steps"}) == "no"
    assert verdict(late, "What is the transport charge if it is paid on the 20th of the month?", {"steps"}) == "holds"


def test_a_rule_that_m_used_is_not_thrown_away():
    m = SAID | dict(answer="Rs 180", used=["200", "0.9"])
    assert _Case(0).by_the_rules(Q, m)["answer"] == "Rs 180"
    assert _Case(0, price=None).by_the_rules(Q, m)["answer"] == "Rs 180"


def test_votes_are_read_from_the_end():
    assert yes("clerk", "The rule is for no one else.\nYES") and not yes("why", "Yes, it is Sunday. Holds: no")
    assert yes("steps", '{"holds": true}') and not yes("steps", "no json")


class _Lib:
    docs, doc_of = {"D": {"pages": ["D-1"]}}, {"D-1": "D"}
    model = None

    def read(self, how, page):
        return "Members pay 10 per cent less.\n\n| Card | Rs |\n|---|---|\n| Year | 200 |"

    def english(self, q):
        return q["question"]


class _Case(_Rules):
    lib = _Lib()

    def __init__(self, votes, price="200"):
        self.n, self.price = votes, price

    def source(self, r):
        return "D-1"

    def judged(self, q, en, rules):
        return [set(["case", "why", "clerk", "change"][:self.n])] * len(rules), 0.0

    def base(self, q, en, doc, rules):
        return dict(answer=f"Rs {self.price}", cited=["D-1"], evidence="Year 200", seconds=0.0) if self.price else None


Q = dict(id="x", question="What does the year card cost for a member?", lang="en")
SAID = dict(answer="Rs 150", cited=["D-1"], evidence="", shown=["D-1"], seconds=0.0, why="")


def test_a_rule_that_holds_is_worked_out_by_code():
    assert _Case(3).by_the_rules(Q, SAID)["answer"] == "Rs 180"


def test_free_of_charge_answers_only_a_question_about_money(monkeypatch):
    monkeypatch.setattr(_Lib, "read", lambda self, how, page: "One bag of up to 12 kg travels free of charge.")
    bag = SAID | dict(answer="12 kg")
    assert _Case(3).by_the_rules(dict(id="x", question="What is the fare for one bag of 12 kg?", lang="en"), SAID)["answer"].startswith("Rs 0")
    assert _Case(3).by_the_rules(dict(id="x", question="How much luggage of 12 kg goes free?", lang="en"), bag)["answer"] == "12 kg"


@pytest.mark.parametrize("question, answer", [("How much more does a member pay?", "Rs 27"), ("What does the card cost, and until when is it valid?", "Rs 150; 21 days"),
                                              ("What fee is taken off for a member?", "10 per cent")])
def test_other_questions_stay_with_m(question, answer):
    assert _Case(3).by_the_rules(dict(id="x", question=question, lang="en"), SAID | dict(answer=answer))["answer"] == answer


def test_what_m_did_not_find_stays_not_found():
    none = SAID | dict(answer=None, cited=[], why="Patram found no answer")
    assert _Case(0).by_the_rules(Q, none)["answer"] == "Rs 200"  # the card is on the page
    assert _Case(0).by_the_rules(Q | dict(question="What does the swimming card cost for a member?"), none)["answer"] is None


def test_divided_votes_give_the_rule_and_no_amount():
    r = _Case(2).by_the_rules(Q, SAID)
    assert r["answer"] is None and r["doubt"] == "Members pay 10 per cent less."


def test_no_rule_holds():
    assert _Case(0).by_the_rules(Q, SAID)["answer"] == "Rs 150"  # M gave a printed amount of its own: it stays
    assert _Case(0).by_the_rules(Q, SAID | dict(used=["200", "0.75"]))["answer"] == "Rs 200"  # M calculated with something that is no rule: the printed amount counts


def test_facts_of_the_public_benchmark():
    assert W.said("no|not", "It is not shown.") and not W.said("no|not", "Economy and notes")
    assert W.said("low skilled", "Low-skilled workers") and W.said("6", "six dynamics")
    assert W.right(dict(need=2, facts=["belgium", "italy", "ireland"]), "Belgium and Ireland") and not W.right(dict(need=1, facts=["yes"]), None)

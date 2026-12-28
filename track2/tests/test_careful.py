"""System M without a model.  python -m pytest -q track2/tests/test_careful.py"""
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
from t2 import careful, score  # noqa: E402

FRESH = [HERE / "fresh", HERE / "fresh2", HERE / "fresh3"]


def test_three_of_six_must_agree():
    assert careful.vote(["45", None, "Rs 45", "50", None, "45"]) == 0
    assert careful.vote(["45", None, "45", "50", "50", None]) is None
    assert careful.vote([None] * 6) is None


def test_a_formula_may_carry_units_but_nothing_else():
    assert careful.formula("17,000 Rs/ha * 2 ha")[0] == 34000
    assert careful.formula("2700 * 2")[0] == 5400
    assert careful.formula("__import__('os')") is None and careful.formula(None) is None


def test_a_factor_needs_its_per_cent_on_the_page():
    assert careful.printed("1.15", {"15"}) and careful.printed("0.9", {"10"})
    assert not careful.printed("1.15", {"20"}) and not careful.printed("1700", {"17"})


def test_a_corrigendum_does_not_replace():
    lib = SimpleNamespace(newer={"a": "b", "c": "d"}, fixes={})
    careful.link({"b": dict(title="Corrigendum to the hall rules"), "d": dict(title="Hall rules (revised)")}, lib)
    assert lib.newer == {"c": "d"} and lib.fixes == {"a": ["b"]}


@pytest.mark.parametrize("question, n", [("What is the registration fee for a stall and the monthly charge for one?", 2), ("What are the repair charge and the deposit for paver blocks together?", 1),
                                         ("What is the difference between the fee and the charge for a stall?", 1), ("What is the fee for a stall?", 1)])
def test_two_things_in_one_question(question, n):
    a = careful.CarefulAnswerer.__new__(careful.CarefulAnswerer)
    a.lib, a.steps = SimpleNamespace(english=lambda q: q["question"]), True
    assert len(a.parts(dict(question=question))) == n


def with_rule(applies: str, case: str, page: str, answer="Rs 800"):
    """by_rule with a page and two replies of Patram that we choose"""
    a = careful.CarefulAnswerer.__new__(careful.CarefulAnswerer)
    say = lambda images, prompt, n, note=None: dict(text=applies if "Return JSON" in prompt else case, seconds=0)  # noqa: E731
    a.lib = SimpleNamespace(doc_of={"x-1": "x"}, docs={"x": dict(pages=["x-1"])}, read=lambda how, p: page, model=SimpleNamespace(ask=say))
    return a.by_rule(dict(id="q"), "What is the charge for a new road?", dict(answer=answer, cited=["x-1"], evidence="Charge Rs 800", shown=["x-1"], why="", seconds=0))["answer"]


RULE = "Charge Rs 800.\nFor a new road the charge is doubled in every ward."


def test_a_rule_changes_an_amount_only_if_patram_says_so_twice_and_the_numbers_are_printed():
    yes = '{"applies": true, "calculation": "800 * 2"}'
    assert with_rule(yes, "Yes.", RULE) == "Rs 1,600"
    assert with_rule(yes, "No.", RULE) == "Rs 800"
    assert with_rule('{"applies": false, "calculation": "800 * 2"}', "Yes.", RULE) == "Rs 800"
    assert with_rule('{"applies": true, "calculation": "800 * 7"}', "Yes.", RULE) == "Rs 1,600"  # the change comes from the words of the rule, not from Patram's sum
    assert with_rule(yes, "Yes.", "The charge of Rs 800 is an extra charge for a new road in every ward.") == "Rs 800"  # the sentence the answer came from


@pytest.mark.parametrize("rule, f", [("Work at night is paid 25 per cent more.", 1.25), ("Groups of women pay 10 per cent less rent.", 0.9), ("The charge is doubled.", 2), ("Farmers pay half of the charge.", 0.5),
                                     ("A deposit of three months' rent is paid.", 3), ("A deposit of 20 per cent of the bid is paid.", 0.2), ("The fee is reduced by 15% for students.", 0.85),
                                     ("Schools pay one quarter of the charge.", 0.25), ("The second licence is three times as high.", 3),
                                     ("A rest of half an hour is given.", None), ("Half is paid now and 25 per cent more later.", None), ("No bicycle is allowed in the yard.", None)])
def test_code_reads_the_change_from_the_rule(rule, f):
    got = careful.factor(rule)
    assert got is None if f is None else got[0] == pytest.approx(f)


def test_the_words_of_a_corrigendum_replace_the_printed_ones():
    pages = {"x-1": "A pass is valid for 30 days. A lost pass costs Rs 100. A stall costs Rs 60. A bench costs Rs 60.", "c-1": "In rule 2, for the price of 'Rs 100', read 'Rs 150'. For 'Rs 60', read 'Rs 70'."}
    a = careful.CarefulAnswerer.__new__(careful.CarefulAnswerer)
    a.lib = SimpleNamespace(doc_of={"x-1": "x"}, docs={"x": dict(pages=["x-1"]), "c": dict(pages=["c-1"])}, fixes={"x": ["c"]}, read=lambda how, p: pages[p])
    r = lambda ans, ev: a.corrected(dict(answer=ans, cited=["x-1"], evidence=ev))  # noqa: E731
    assert (r("Rs 100", "A lost pass costs Rs 100.")["answer"], r("Rs 100", "A lost pass costs Rs 100.")["cited"]) == ("Rs 150", ["c-1", "x-1"])
    assert r("30 days", "valid for 30 days")["answer"] == "30 days"
    assert r("Rs 60", "A stall costs Rs 60.")["answer"] == "Rs 60"  # stands twice, so code cannot know which one is meant


def test_a_percentage_is_no_price():
    asks = lambda q: bool(careful.PRICE.search(q) and not careful.NO_PRICE.search(q))  # noqa: E731
    assert asks("What does an X-ray cost?") and asks("What fee is paid for a plaster?")
    assert not asks("How much of the price can be paid in advance?") and not asks("What per cent of the fee is returned?") and not asks("How many beds are there?")
    assert careful.SHARE.fullmatch("25%") and careful.SHARE.fullmatch("60 per cent") and not careful.SHARE.fullmatch("Rs 25")


def test_a_wrong_formula_with_the_right_percentage_is_put_right():
    a = careful.CarefulAnswerer.__new__(careful.CarefulAnswerer)
    a.lib = SimpleNamespace(doc_of={"x-1": "x"}, docs={"x": dict(pages=["x-1"])}, read=lambda how, p: "Class Rs 800.\nStudents who show their card pay 40 per cent less.", model=None)
    r = a.by_rule(dict(id="q"), "What does a student pay for the class?", dict(answer="Rs 320", used=["800", "40", "100"], cited=["x-1"], evidence="Class Rs 800", shown=["x-1"], why="", seconds=0))
    assert r["answer"] == "Rs 480"


# ---------------------------------------------------------------- the new test set
@pytest.mark.parametrize("folder", FRESH)
def test_the_new_sets_are_the_frozen_ones(folder):
    for line in (folder / "FROZEN.txt").read_text(encoding="utf-8").splitlines()[2:]:
        want, name = line.split("  ")
        if not name.startswith("fresh"):
            continue  # the code was repaired after each set; how it was then: results/careful/first, second and third
        f = HERE / name
        data = f.read_bytes() if f.suffix == ".jpg" else f.read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == want, name


@pytest.mark.parametrize("folder, worked_out", [(FRESH[0], {"62.5", "13", "8", "30", "327.7", "3150", "14400"}),
                                               (FRESH[1], {"5", "480", "186", "1280", "245", "900", "21", "360", "1200", "18.6", "700", "5460", "5200", "720"}),
                                               (FRESH[2], {"425", "70", "1260", "600", "360", "1050", "4500", "112.5", "120", "8400", "648", "1600", "36", "300", "64", "225", "250"})])
def test_every_expected_answer_is_printed_or_worked_out(folder, worked_out):  # "5" is printed as the Hindi word
    truth = json.loads((folder / "truth.json").read_text(encoding="utf-8"))
    for q in json.loads((folder / "questions.json").read_text(encoding="utf-8")):
        text = " ".join(truth[p] for p in q["pages"])
        for group in q["must"]:
            assert any(score.alternative_ok(a, text) or a in text for a in group) or group[0] in worked_out, (q["id"], group)

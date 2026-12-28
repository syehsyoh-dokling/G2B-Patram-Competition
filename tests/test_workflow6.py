"""workflow6.json: the words of the Playground, and readings of one GSTIN that differ in look-alike signs only. No network."""
import json
import sys
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "track1" / "dispatch"
sys.path.insert(0, str(D))
import build_workflow5 as five  # noqa: E402
import build_workflow6 as six  # noqa: E402
import playground as pg  # noqa: E402
import run_cases as rc  # noqa: E402

FLOW = json.loads((D / "workflow6.json").read_text(encoding="utf-8"))
SETS = {s: [json.loads(x) for x in (D / s / "cases.jsonl").read_text(encoding="utf-8").splitlines()] for s in ("layoutdev", "layouts", "layouts2", "six", "gaps", "pack")}
SEEN_ONLY = {"altered_vehicle", "stamp_on_value", "smudged_validity", "torn_receipt", "wrong_bill", "wrong_receipt"}  # damage that only the picture shows
GOOD = "09ZZZPX6141F6ZO"


def test_the_file_is_what_the_script_writes_and_version_5_stays_as_it_was():
    assert six.workflow() == FLOW
    assert five.workflow() == json.loads((D / "workflow5.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", SETS)
def test_true_values_give_the_planned_outcome(name):
    for c in SETS[name]:
        if c["what"] not in SEEN_ONLY:
            assert rc.run_checks(FLOW, rc.case_values(c, FLOW, {}, True))["outcome"] == c["expected"], c["case_id"]


@pytest.mark.parametrize("read, same", [
    (GOOD, True), ("09ZZZPX6141F6Z0", True), ("09ZZZPX6141F620", True), ("09ZZZPX6141F62O", True),
    ("09ZZZPX6141F6ZK", False),   # another last character: perhaps printed so, a person looks
    ("09ZZZPX6141F5ZO", False), ("08ZZZPX6141F6Z0", False), ("09ZZZPX6141F6Z", False),
])
def test_only_look_alikes_at_the_end_are_forgiven(read, same):
    calc = six.same_company("e1.a", "e2.a")
    assert pg.evaluate(calc, {"e1.a": GOOD, "e2.a": read}) is same
    assert pg.evaluate(calc, {"e1.a": read, "e2.a": GOOD}) is same


def test_two_wrong_readings_do_not_make_a_right_one():
    assert pg.evaluate(six.same_company("e1.a", "e2.a"), {"e1.a": "09ZZZPX6141F6Z0", "e2.a": "09ZZZPX6141F620"}) is False


def test_a_truck_with_the_misread_end_leaves_and_one_with_another_end_does_not():
    c = next(c for c in SETS["layouts"] if c["case_id"] == "layouts_12")
    for read, outcome in (("09ZZZPX6141F620", "GO"), ("09ZZZPX6141F6ZK", "PERSON")):
        v = rc.case_values(c, FLOW, {}, True)
        for b in ("e1", "e4", "e7", "e10"):
            v[f"{b}.seller_gstin"] = read
        assert rc.run_checks(FLOW, v)["outcome"] == outcome, read


def test_the_words_of_the_question_are_those_of_the_playground():
    e12 = next(b for b in json.loads((D / "workflow5.json").read_text(encoding="utf-8"))["blocks"] if b["id"] == "e12")
    assert pg.question(e12) == (  # copied from the log of a run in the Playground
        "Read these fields from the page and reply with JSON only, using exactly these keys: bill_number (a code written with no spaces; e-way bill number (EWB); "
        "every character, also when the same one stands there twice or three times in a row), invoice_number (a code written with no spaces; invoice number). "
        "Use null for anything that is not on the page.")


# ---------- the arithmetic of the Playground ----------
def test_six_trucks_read_in_the_playground_get_the_decision_and_the_number_of_reasons_shown_there():
    seen = {"layouts_03": ("PERSON", 5), "layouts_04": ("HOLD", 5), "layouts_07": ("PERSON", 1), "layouts_09": ("HOLD", 1), "layouts_12": ("PERSON", 1), "layouts_27": ("HOLD", 9)}
    facts = json.loads((D / "results" / "playground_facts_v5.json").read_text(encoding="utf-8"))
    old = json.loads((D / "workflow5.json").read_text(encoding="utf-8"))
    for c, f in facts.items():
        r = pg.run_checks(old, {f"{b}.{k}": x for b, d in f.items() for k, x in d.items()})
        assert (r["outcome"], len(r["failed"]) + len(r["flagged"])) == seen[c], c


@pytest.mark.parametrize("calc, got", [
    ("e1.a == \"x\"", None), ("false && e1.a == \"x\"", False), ("true || e1.a == \"x\"", True), ("true && e1.a == \"x\"", None), ("if(e1.a == \"x\", 1, 2)", None),
    ("first(e1.a, \"y\")", "y"), ("\"SYN/1/26-27\" == \"SYN-1/2627\"", True), ("\"SYN12\" == \"SYN13\"", False), ("\"09.10.2026\" == \"2026-10-09\"", True),
    ("days(\"30/09/2026\", \"01/10/2026\")", 1), ("1 + 2 * 3 == 7", True), ("not(e1.a)", None), ("has(e1.a, \"way\")", False),
])
def test_unknown_values_and_equality(calc, got):
    assert pg.evaluate(calc, {}) == got and type(pg.evaluate(calc, {})) in (type(got), float)


LOOKS = {"invoice": ("e1", "e4", "e7", "e10"), "eway_bill": ("e2", "e5", "e8", "e11"), "lorry_receipt": ("e3", "e6", "e9", "e12")}
CLEAN = SETS["layouts2"][0]


@pytest.mark.parametrize("paper", LOOKS)
def test_looks_without_an_answer(paper):
    """One missing look stops nobody (except for the values in STRICT). If all looks miss a value, or all but one, a person is called, and never HOLD."""
    whole = rc.case_values(CLEAN, FLOW, {}, True)
    keys = {k.split(".")[1] for k in whole if k.split(".")[0] == LOOKS[paper][1]} - {"altered"}
    for k in keys:
        have = [f"{b}.{k}" for b in LOOKS[paper] if f"{b}.{k}" in whole]
        for miss in have[:3]:
            got = pg.run_checks(FLOW, {**whole, miss: None})["outcome"]
            assert got == "GO" or k in six.STRICT and got == "PERSON", (miss, got)
        assert pg.run_checks(FLOW, {**whole, **{x: None for x in have}})["outcome"] == "PERSON", k
        if k in ("invoice_number", "packages", "invoice_value", "grand_total", "invoice_date"):
            assert pg.run_checks(FLOW, {**whole, **{x: None for x in have[1:]}})["outcome"] == "PERSON", k

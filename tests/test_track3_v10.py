"""Version 10 of the steps of Track 3: a discount that is printed in a row but not taken off its amount."""
import copy
import json
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "track3"))
import review  # noqa: E402
import run_trust  # noqa: E402
import trust  # noqa: E402

TODAY = date(2026, 12, 18)
HEADS = ["Sl", "Item", "Qty", "Rate", "Disc %", "Taxable"]


@pytest.fixture(autouse=True)
def present(monkeypatch):
    monkeypatch.setattr(review, "VERSION", 10)


@pytest.mark.parametrize("amount, discounts, state", [
    (1000, [], "none"), (0, ["5%"], "none"),
    (950, ["5%"], "given"), (950, [50.0], "given"), (950, ["5%", 50.0], "given"),   # the same discount printed twice
    (940.5, ["5%", 50.0, "1%"], "given"), (940, ["5%", "1%"], "given"),             # one after the other, or added up
    (900, [60.0, 40.0], "given"), (900, [60.0, 40.0, 100.0], "given"),              # the last column is the sum
    (950, [5.0], "given"), (980, [2.0], "given"),                                   # no sign: a percentage, or 2 rupees for each of 10 pieces
    (1000, ["5%"], "left"), (1000, [50.0], "left"), (975, ["5%"], "left"), (950, ["5%", 50.0, "1%"], "left"), (940, [60.0, 40.0], "left")])
def test_whether_the_discount_was_given(amount, discounts, state):
    assert review.discount_state({"quantity": 10.0, "rate": 100.0, "amount": amount, "discounts": discounts}) == state


def test_a_rate_after_the_discount_beside_the_mrp_is_no_error():
    row = {"quantity": 10.0, "rate": 95.0, "amount": 950.0, "discounts": ["5%"]}
    assert review.discount_state(row) == "left"
    assert review.discount_state(row | {"listed": [100.0]}) == "given"
    assert review.discount_state(row | {"rate": 100.0, "amount": 1000.0, "listed": [100.0]}) == "left"
    rows = review.table_rows(["Item", "Qty", "MRP", "Disc %", "Rate", "Taxable"], [["x", "10", "100.00", "5", "95.00", "950.00"]])
    assert rows[0]["listed"] == [100.0]


def _invoice():
    f = copy.deepcopy(next(c["gold_fields"] for c in run_trust.load_cases("cases", 0) if len(c["gold_fields"]["line_items"]) == 2 and c["expected_decision"] == "APPROVE" and c["gold_fields"]["buyer_gstin"]))
    return f


def _look(f, heads=HEADS, first="5", second="5"):
    asked = []

    def ask(k, *_):
        asked.append(k)
        if k == "table_columns":
            return json.dumps({"columns": heads})
        d = first if k == "table_rows" else second
        return json.dumps({"rows": [[str(i), "x", str(li["quantity"]), str(li["rate"]), d if i == 1 else "0", str(li["amount"])] for i, li in enumerate(f["line_items"], 1)]})
    return ask, asked


def test_two_looks_that_show_it_make_the_invoice_wrong():
    f = _invoice()
    ask, _ = _look(f)
    a, b, doubt = review._discounts_given(f, copy.deepcopy(f), ask, {}, TODAY)
    assert trust.run_rules(a, TODAY)[1] == trust.run_rules(b, TODAY)[1] == ["R3_LINE_MATH"] and not doubt
    report = review.tool_report(a, b, TODAY)
    assert report["decision"] == "FLAG" and report["findings"][0].startswith("On line 1 a discount is printed (5%)")
    assert "discount_not_given" not in f["line_items"][0]


def test_one_look_alone_sends_it_to_a_person():
    f = _invoice()
    a, _, doubt = review._discounts_given(f, copy.deepcopy(f), _look(f, second="0")[0], {}, TODAY)
    assert a == f and doubt == {"line1.amount"}


def test_an_invoice_without_such_a_column_costs_one_short_question():
    f = _invoice()
    ask, asked = _look(f, heads=["Sl", "Item", "Qty", "Rate", "GST %", "Taxable"])
    assert review._discounts_given(f, copy.deepcopy(f), ask, {}, TODAY)[2] == set()
    assert asked == ["table_columns"]


def test_patram_cannot_set_the_mark_in_a_first_reading():
    assert trust.clean({"line_items": [{"rate": 1, "discount_not_given": True}]})["line_items"] == [{"rate": 1}]

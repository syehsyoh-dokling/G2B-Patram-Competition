"""The table engine and the check of the final words, without a model."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engines import tables as T  # noqa: E402
from engines.say import problems, say  # noqa: E402

SHOPS = T.Table("Shops", ["Shop", "City", "Workers", "Rent (Rs)"], [
    ["Rose", "Delhi", "4", "12,000"], ["Lily", "Delhi", "7", "18,500"], ["Mango", "Pune", "9", "1,20,000"], ["Neem", "Pune", "2", "9,000"]])


def go(**order):
    return T.run(order, [SHOPS])


def test_numbers_and_what_is_no_number():
    assert [T.number(x) for x in ("1,20,000", "Rs 45", "90 per cent", "12 weeks", "7.5", 3)] == [120000, 45, 90, 12, 7.5, 3]
    assert [T.number(x) for x in ("11 April 2026", "10.00 am", "2026-08", "4 to 5", "Sleeper class", "Above 20", "", None)] == [None] * 8


def test_every_operation():
    assert go(op="value", column="Rent (Rs)", where={"Shop": "Mango"}).value == "1,20,000"
    assert go(op="sum", column="Workers").value == 22
    assert go(op="average", column="Workers", where={"City": "Delhi"}).value == 5.5
    assert go(op="count", where={"Workers": ">3"}).value == 3
    assert go(op="max", column="Rent (Rs)").value == "Mango, Pune"
    assert go(op="min", column="Workers", want="value").value == 2
    assert go(op="max", by="City", column="Workers").value == "Delhi, Pune"  # 11 and 11: both are named
    assert go(op="share", column="Workers", where={"City": "Pune"}).value == 50
    ab = dict(a={"column": "Rent (Rs)", "where": {"Shop": "Lily"}}, b={"column": "Rent (Rs)", "where": {"Shop": "Rose"}})
    assert go(op="difference", **ab).value == 6500
    assert round(go(op="ratio", **ab).value, 4) == 1.5417
    assert go(op="sum", column="Workers", where={"Shop": ["Rose", "Neem"]}).value == 6
    assert go(op="count", where={"Workers": [">=4", "<=7"]}).value == 2


@pytest.mark.parametrize("order", [
    dict(op="drop"), dict(op="sum", column="Salary"), dict(op="sum", column="City"), dict(op="value", column="Workers", where={"Shop": "Tulip"}),
    dict(op="sum", column="Workers", table=2), dict(op="difference", column="Workers"), dict(op="sum", column="Workers", where={"Shop": "x'; DROP TABLE t; --"}),
    dict(op="count", where={"Workers": ">50"})])
def test_an_order_that_cannot_be_executed_is_refused(order):
    with pytest.raises(T.OrderError):
        T.run(order, [SHOPS])


def test_sums_agree_with_plain_python_on_random_tables():
    rng = random.Random(4)
    for _ in range(20):
        rows = [[f"r{i} x", rng.choice(["north", "south"]), round(rng.uniform(0, 9999), 2)] for i in range(rng.randint(3, 30))]
        t = T.Table("t", ["Name", "Side", "Amount"], rows)
        north = [r[2] for r in rows if r[1] == "north"]
        assert T.run(dict(op="sum", column="Amount"), [t]).value == pytest.approx(sum(r[2] for r in rows))
        assert (not north or T.run(dict(op="count", where={"Side": "north"}), [t]).value == len(north))
        assert max(rows, key=lambda r: r[2])[0] in T.run(dict(op="max", column="Amount"), [t]).value


def test_a_refused_order_goes_back_with_the_reason():
    asked = []

    def model(prompt, n):
        asked.append(prompt)
        return json.dumps(dict(op="sum", column="Salary" if len(asked) == 1 else "Workers"))

    r, log = T.ask_engine(model, "How many workers?", [SHOPS])
    assert r.value == 22 and len(log) == 2 and 'The column "Salary" does not exist' in asked[1]
    assert T.ask_engine(lambda p, n: '{"op": null}', "Phone?", [SHOPS])[0] is None


FACTS = ["Sum of Bill total where Month is 2026-08: 1,234.50.", "Bill SYN/26-27/824 of 2026-08-07."]


def test_only_numbers_of_the_engine_may_be_shown():
    ok = lambda t: problems(t, FACTS, ["1,234.50"])  # noqa: E731
    assert not ok("In August 2026 it was Rs 1,234.5.") and not ok("Bill SYN/26-27/824 of 7 August 2026: Rs 1,234.50")
    assert ok("It was Rs 1,243.50.") and ok("It was Rs 1,234.50, up 5 per cent.")
    assert ok("It was Rs 1,234.50, for example Rs 824.")  # a piece of a bill number is no amount
    assert ok("The sum is known.")  # the result is missing
    assert not problems("अगस्त 2026 में कुल 1,234.50 रुपये", FACTS, ["1,234.50"])


def test_after_two_wrong_texts_the_engine_speaks():
    s = say(lambda p, n: "It was Rs 9.", "Say it.", FACTS, ["1,234.50"])
    assert s.by == "engine" and "1,234.50" in s.text and len(s.tries) == 2
    first = iter(["It was Rs 9.", "It was Rs 1,234.50."])
    s = say(lambda p, n: next(first), "Say it.", FACTS, ["1,234.50"])
    assert s.by == "patram" and len(s.tries) == 2

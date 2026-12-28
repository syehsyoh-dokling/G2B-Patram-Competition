"""Version 9 of the steps of Track 3: one misread discount no longer throws the whole table away, and a tax that is not printed is no unread tax."""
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
ROW = {"quantity": 24.0, "rate": 1377.81, "amount": 30422.04, "gst": 5.0}


@pytest.fixture(autouse=True)
def present(monkeypatch):
    monkeypatch.setattr(review, "VERSION", 9)


def test_two_looks_that_differ_only_in_a_discount_are_one_table():
    wrong, right = [ROW | {"discounts": [2845.4]}], [ROW | {"discounts": [2645.4]}]
    assert review._one_table([wrong, right]) == review._one_table([right, wrong]) == right


@pytest.mark.parametrize("key, value", [("amount", 30422.4), ("rate", 1377.31), ("quantity", 21.0), ("gst", 18.0)])
def test_any_other_difference_leaves_it_open(key, value):
    assert review._one_table([[ROW | {"discounts": [2645.4]}], [ROW | {"discounts": [2645.4], key: value}]]) is None


def test_a_discount_that_was_only_half_given_stays_an_error():
    half = [ROW | {"amount": 31744.74, "discounts": [2645.4]}]
    assert not trust.rules.line_ok(review._one_table([half, [ROW | {"amount": 31744.74, "discounts": [2845.4]}]])[0])


def _invoice():
    case = next(c for c in run_trust.load_cases("discounts2", 0) if c["expected_decision"] == "APPROVE" and c["gold_fields"]["cgst"] and not c["gold_fields"]["round_off"])
    return copy.deepcopy(case["gold_fields"])


def _block(f, **more):
    rows = [("Taxable value", f["taxable_value"]), ("CGST", f["cgst"]), ("SGST", f["sgst"]), ("Net payable", f["grand_total"]), *more.items()]
    return lambda *_: json.dumps({"totals": [{"label": k, "amount": v} for k, v in rows]})


def test_a_tax_that_is_not_printed_counts_as_0():
    f = _invoice()
    read = f | {"igst": None, "round_off": None}
    for other in (read, f):
        a, b = review._not_printed(read, copy.deepcopy(other), _block(f), TODAY)
        assert (a["igst"], a["round_off"], b["igst"], b["round_off"]) == (0, 0, 0, 0)


@pytest.mark.parametrize("change, more", [({}, {"IGST": "?"}), ({}, {"IGST": 500.0}), ({"grand_total": 500}, {}), ({"unreadable_fields": ["igst"]}, {})])
def test_a_tax_that_may_be_there_is_not_guessed(change, more):
    f = _invoice()
    f |= {k: f[k] + v for k, v in change.items()}
    read = f | {"igst": None}
    assert review._not_printed(read, copy.deepcopy(read), _block(f, **more), TODAY)[0]["igst"] is None


@pytest.mark.parametrize("case", ["disc_008", "disc_013", "disc_028"])
def test_invoices_of_the_last_test_that_were_called_wrong(case):
    """discounts2 with the answers saved for version 9; three of its correct invoices were flagged by version 7."""
    raw = next(r["raw"] for r in map(json.loads, open(ROOT / "results" / "final_v9" / "practice" / "reads_discounts2.jsonl", encoding="utf-8")) if r["case_id"] == case)
    a, b = (trust.clean(review.ref.parse_json(raw[k])) for k in "AB")
    res = review.run(a, b, lambda k, *_: raw.get(k, ""), TODAY)
    assert review.final_report(res, TODAY)["decision"] == "APPROVE"

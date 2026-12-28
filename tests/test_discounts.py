"""Discounts per line, free goods, and a total rounded without a printed round-off. No network."""
import copy
import json
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("track3", "track1")]
import review  # noqa: E402
import rules  # noqa: E402
import run_trust  # noqa: E402

DAY = date(2026, 12, 18)
line = lambda q, r, a, *d: {"quantity": q, "rate": r, "amount": a, "discounts": list(d)}


@pytest.mark.parametrize("li, ok", [
    (line(8, 76.27, 585.75, 24.41), True),
    (line(2, 69.92, 130.85, "5%", 6.99, "1.5%"), True),   # the same discount as % and in rupees, then a cash discount
    (line(2, 69.92, 130.85, 5, 6.99, 1.5), True),         # the % stands only in the head of the column
    (line(30, 4, 0, "100%"), True),
    (line(15, 25.15, 0), True),                           # free goods
    (line(688, 0.75, 516.9), True),                       # 0.7513 printed as 0.75
    (line(8, 76.27, 585.75), False),                      # a lower amount without a printed discount
    (line(8, 76.27, 700, 24.41), False),                  # above quantity x rate: never explained
    (line(8, 76.27, 700, -89.84), False),
])
def test_a_line_fits_only_with_the_discounts_printed_in_it(li, ok):
    assert rules.line_ok(li) is ok


def invoice(name="cases", **new):
    f = next(c["gold_fields"] for c in run_trust.load_cases(name, 0) if c["expected_decision"] == "APPROVE" and c["gold_fields"]["cgst"] and "gst_rate_percent" in c["gold_fields"])
    return {**copy.deepcopy(f), **new}


@pytest.mark.parametrize("off, ok", [(0.0, True), (1.0, False), (-1.0, False), (100.0, False), (0.25, False)])
def test_only_the_nearest_whole_rupee_counts_as_rounding(off, ok):
    f = invoice(round_off=0)
    total = f["taxable_value"] + f["cgst"] + f["sgst"]
    if round(total) == total:
        pytest.skip("this invoice needs no rounding")
    f["grand_total"] = round(total) + off
    assert ("R8_GRAND_TOTAL" not in rules.check(f, today=DAY)["failed_rules"]) is ok


def discounted():
    f = invoice()
    li = f["line_items"][0]
    f["line_items"] = [{**li, "quantity": 10.0, "rate": 100.0, "amount": 900.0}]
    f.update(taxable_value=900.0, cgst=81.0, sgst=81.0, igst=0.0, round_off=0.0, grand_total=1062.0, gst_rate_percent=18.0)
    return f


def run(f, **answers):
    asked = []

    def ask(key, prompt, zoom):
        asked.append(key)
        if key in answers:
            return answers[key]
        if key.startswith("review"):
            return json.dumps({"verdict": "AGREE", "note": "", "fields": []})
        return json.dumps(run_trust.trust.flatten(f)) if key.startswith("recheck") else '{"altered": []}' if key == "marks" else "[]"
    res = review.run(f, copy.deepcopy(f), ask, DAY)
    return review.final_report(res, DAY)["decision"], asked


def test_a_printed_discount_lets_the_invoice_pass_and_nothing_else_does(monkeypatch):
    monkeypatch.setattr(review, "VERSION", 6)  # its question; version 7 copies the table under its own headings, see below
    rows = lambda **x: json.dumps({"rows": [{"quantity": 10, "rate": 100, "discounts": ["10%"], "taxable": 900, **x}]})
    assert run(discounted(), discounts=rows())[0] == "APPROVE"
    assert run(discounted(), discounts=rows(discounts=[]))[0] == "FLAG"      # no discount on the page
    assert run(discounted(), discounts=rows(quantity=9))[0] == "FLAG"        # not the row that was read
    assert run(discounted())[0] == "FLAG"                                    # no usable answer
    other = json.dumps({"rows": [{"amount": 900, "gst_percent": 18}]})
    assert run(discounted(), discounts=rows(taxable=1062), discount_rows=other)[0] == "APPROVE"  # it first took the column with GST


@pytest.mark.parametrize("cells, decision", [
    (["1", "x", "10", "100", "10%", "900"], "APPROVE"),
    (["1", "x", "10", "100", "", "900"], "FLAG"),      # no discount on the page
    (["1", "x", "8", "100", "10%", "900"], "FLAG"),    # a row that does not fit either
])
def test_version_7_takes_the_discount_from_the_copied_table(monkeypatch, cells, decision):
    monkeypatch.setattr(review, "VERSION", 7)
    rows = json.dumps({"rows": [cells]})
    assert run(discounted(), table_columns=json.dumps({"columns": ["Sl", "Item", "Qty", "Rate", "Disc %", "Amount"]}), table_rows=rows, table_large=rows)[0] == decision


def test_a_first_read_cannot_bring_its_own_discount():
    f = discounted()
    f["line_items"][0]["discounts"] = ["10%"]
    assert "discounts" not in run_trust.parse(json.dumps(f))["line_items"][0]


def test_a_rounding_without_round_off_is_looked_up_on_the_page():
    f = discounted()
    f["line_items"][0]["discounts"] = ["10%"]
    f.update(cgst=81.2, sgst=81.2, grand_total=1062.0)
    decision, asked = run(f)
    assert "totals" in asked and decision == "REVIEW"  # no clear answer: a person

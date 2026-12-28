"""Ask the books and the message about a bill: a pretended Patram, a real engine."""
import json
import sys
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]
import ask_books as A  # noqa: E402
import run_ask as R  # noqa: E402

REG = R.register("fresh")


def patram(order, sentence="{fact}"):
    def ask(prompt, n):
        if not prompt.startswith("RESULT OF"):
            return json.dumps(order)
        return sentence.format(fact=prompt.split("- ")[1].split("\n")[0])
    return ask


def total(k="grand_total"):
    return round(sum(b["values"][k] for b in REG), 2)


def test_the_number_comes_from_the_engine():
    r = A.answer(patram({"op": "sum", "column": "Bill total"}), "What is the sum of all bills?", REG)
    assert r["by"] == "patram" and f"{total():,.2f}".rstrip("0").rstrip(".") in r["text"]


def test_a_number_that_patram_makes_up_is_not_shown():
    r = A.answer(patram({"op": "sum", "column": "Bill total"}, "The sum is Rs 12345."), "What is the sum of all bills?", REG)
    assert r["by"] == "engine" and "12345" not in r["text"]


@pytest.mark.parametrize("q", ["What did we sell in May 2026?", "Have we paid Rose Traders?", "How many bags are in stock?", "What is the phone number of Rose Traders?"])
def test_other_books_are_not_guessed(q):
    r = A.answer(patram({"op": "sum", "column": "Bill total"}), q, REG)
    assert not r["found"] and "does not hold" in r["text"]


def test_gst_paid_is_in_the_register():
    assert A.answer(patram({"op": "sum", "column": "IGST"}), "How much IGST have we paid?", REG)["found"]


def test_a_month_of_the_question_must_be_in_the_order():
    r = A.answer(patram({"op": "sum", "column": "Bill total"}), "What did we buy in July 2026?", REG)
    assert not r["found"] and "2026-07" in r["orders"][0]["error"]


def test_a_supplier_that_was_not_named_is_dropped():
    s = REG[0]["values"]["supplier_name"]
    r = A.answer(patram({"op": "average", "column": "Bill total", "where": {"Supplier": s}}), "How large is a bill on average?", REG)
    assert f"{total() / len(REG):,.2f}".rstrip("0") in " ".join(r["steps"])


def test_before_tax_is_the_taxable_value():
    r = A.answer(patram({"op": "sum", "column": "Bill total"}), "What did we buy before tax?", REG)
    assert f"{total('taxable_value'):,.2f}".rstrip("0").rstrip(".") in " ".join(r["steps"])


def held(*codes):
    b = next(b for b in REG if b["values"]["supplier_gstin"] and b["values"]["invoice_number"])
    return {**b, "itc_why": list(codes), "warnings": []}


def test_message_names_every_fault_and_attaches_nothing():
    b = held("tax_type", "total_sum")
    full = f"Dear supplier, bill {b['values']['invoice_number']} shows the wrong tax: IGST or CGST. The total {b['values']['grand_total']:.2f} does not fit. Please send a corrected tax invoice."
    ok = A.bill_note(lambda p, n: full, b)
    assert ok["to"] == "supplier" and ok["by"] == "patram"
    assert A.bill_note(lambda p, n: full.replace("IGST or CGST", "see law"), b)["by"] == "engine"
    assert A.bill_note(lambda p, n: full + " Please find attached the bill.", b)["by"] == "engine"


def test_message_does_not_say_your_gstin_to_the_supplier():
    assert not any("our GSTIN" in f and "Your" in f for f in A.bill_facts(held("no_buyer_gstin")))


def test_demo_uses_the_saved_order_on_the_bills_of_today():
    q = "How much input tax credit is on hold in total?"
    r = A.answer(A.DemoAsk(Path(A.HERE) / "demo"), q, REG)
    want = round(sum(A.books.tax(b["values"]) for b in REG if b["itc"] == "blocked"), 2)
    assert r["found"] and r["by"] == "engine" and f"{want:,.2f}".rstrip("0").rstrip(".") in r["text"]

"""The words about an invoice: a wrong text of Patram is refused, the plain sentences of the checks are shown instead."""
from suite.invoice_note import facts, note

ROUND = ["The round-off 3.16 is larger than 1 rupee.", "Patram does not agree with this result: igst."]


def said(text, outcome, findings):
    return note(lambda prompt, n: text, outcome, findings)[0]


def test_a_good_text_is_shown():
    s = said("Do not pay yet. The round-off 3.16 is larger than 1 rupee. The supplier has to correct the invoice.", "FLAG", ROUND)
    assert s.by == "patram"


def test_advice_that_is_not_in_the_findings_is_refused():
    """Patram's own note on this sample asked for a missing IGST line; its numbers were right."""
    s = said("The round-off of 3.16 exceeds one rupee. Ask the supplier to add the missing IGST line before payment.", "FLAG", ROUND)
    assert s.by == "engine" and "3.16" in s.text


def test_the_decision_cannot_be_turned():
    assert said("The invoice may be paid, but the round-off 3.16 is large.", "FLAG", ROUND).by == "engine"
    assert said("The invoice can be approved.", "REVIEW", ["The supplier GSTIN could not be read."]).by == "engine"
    assert said("Do not pay this invoice.", "APPROVE", []).by == "engine"
    assert said("The invoice may be paid, all checks passed.", "APPROVE", []).by == "patram"


def test_the_clerk_is_told_where_to_look():
    f = ["Two reads of the supplier GSTIN differ.", "Not settled after reading again: supplier_gstin."]
    assert said("Do not pay yet. A person must look at the original page.", "REVIEW", f).by == "engine"
    assert said("Do not pay yet. Look at the supplier GSTIN on the original page.", "REVIEW", f).by == "patram"


def test_facts_are_plain_words():
    f = " ".join(facts("REVIEW", ["Not settled after reading again: buyer_gstin, round_off.", "Patram does not agree with this result: the whole page."]))
    assert "The buyer GSTIN and the round-off are still" in f and "_" not in f and "questioned the whole page" in f

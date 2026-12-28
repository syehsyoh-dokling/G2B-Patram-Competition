"""Questions about one truck: what is understood, and what is answered with and without a history."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from suite import news  # noqa: E402
from suite import truck_status as t  # noqa: E402

ROW = {"txn": "TX-000003", "started": "2026-12-18T09:05", "vendor": "Konkan Supplies", "gstin": "", "vehicle": "MH19DA2278", "invoice": "SYN/26-27/2938", "state": "held", "amount": None, "paid": "", "freight": None, "arrived": "",
       "trucks": {"status": "stop", "text": "Do not let it go"}}


@pytest.mark.parametrize("question, number", [
    ("MH19 DA 2278", "MH19DA2278"), ("What is the status of truck mh-19-da-2278?", "MH19DA2278"), ("Has MH19DA2278 arrived?", "MH19DA2278"), ("ट्रक MH19DA2278 कहाँ है?", "MH19DA2278"),
    ("Which vehicle number did the e-way bill show instead of DL1 AA 5332?", None), ("Is MH19DA2278 or MH19CB4071 here?", None), ("What does a pallet of cement cost?", None), ("Where is invoice SYN/26-27/2938?", None)])
def test_which_questions_are_about_a_truck(question, number):
    assert t.asked(question) == number


def test_a_truck_with_a_history():
    x = t.look("MH19DA2278", [ROW], [{"plate": "MH19DA2278", "at": "2026-12-18T10:20:30", "result": "Stopped", "source": "Gate 2"}], [], [])
    said = " ".join(x["facts"])
    assert x["known"] and "TX-000003" in said and "on hold" in said and "18 December 2026 at 10:20" in said and "no history" not in said


def test_the_other_number_of_a_truck_on_hold_is_known_too():
    x = t.look("RJ17BJ1605", [{**ROW, "vehicle": "RJ17BJ1650", "numbers": ["RJ17BJ1605", "RJ17BJ1650"]}], [], [], [])
    assert x["known"] and "RJ17BJ1650 and RJ17BJ1605" in " ".join(x["facts"]) and {"RJ17BJ1605", "RJ17BJ1650"} <= set(x["must"])


def test_a_truck_without_a_history_says_so_and_names_public_places():
    ruling = {"number": "UP32AB1234", "title": "Case 1", "site": "High Court", "date": "2025-01-02", "url": "https://example.org/a", "said": "The e-way bill showed a wrong number."}
    x = t.look("UP32AB1234", [ROW], [], [ruling], [])
    assert not x["known"] and "no history" in x["facts"][0] and x["public"][0]["url"] == "https://example.org/a"
    assert all(k["url"].startswith("https://") for k in x["links"]) and "UP%2032%20AB%201234" in x["links"][2]["url"]
    z = t.look("DL1AA5332", [], [], [], [], news.of_endings("DL1AA5332"), [{"id": 7, "name": "ruling.pdf", "page": 2}])
    assert z["public"][0]["title"].startswith("Hindustan Herbal") and "ruling.pdf, page 2" in " ".join(z["facts"]) and "not found" not in " ".join(z["facts"])
    assert "could not be asked" in t.look("DL1AA5332", [], [], None, [])["facts"][-1]
    y = t.look("MH19DA2279", [ROW], [], [], [])
    assert "MH19DA2278" in y["facts"][-1] and not y["known"]


@pytest.mark.parametrize("text, there", [("vehicle DL1 AA 5332 was", True), ("DL-01-AA-5332", True), ("dl1aa5332.", True), ("DL1 AA 53321", False), ("DL11 AA 5332", False), ("DL1 AB 5332", False)])
def test_a_number_is_found_however_the_page_writes_it(text, there):
    assert bool(news.printed("DL1AA5332").search(text)) is there


def test_an_answer_may_not_add_a_state_that_no_record_gives():
    from engines.say import problems
    facts = t.look("UP32AB1234", [ROW], [], [], [])["facts"]
    assert not problems(" ".join(facts), facts, [], forbid=t.not_said(facts), most_words=130)
    assert problems(" ".join(facts) + " Therefore, the truck is on hold.", facts, [], forbid=t.not_said(facts), most_words=130)

"""Questions about one truck: what is understood, and what is answered with and without a history."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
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


def test_a_truck_without_a_history_says_so_and_names_public_places():
    ruling = {"number": "UP32AB1234", "title": "Case 1", "site": "High Court", "date": "2025-01-02", "url": "https://example.org/a", "said": "The e-way bill showed a wrong number."}
    x = t.look("UP32AB1234", [ROW], [], [ruling], [])
    assert not x["known"] and "no history" in x["facts"][0] and x["public"][0]["url"] == "https://example.org/a"
    assert all(k["url"].startswith("https://") for k in x["links"]) and "UP%2032%20AB%201234" in x["links"][2]["url"]
    y = t.look("MH19DA2279", [ROW], [], [], [])
    assert "MH19DA2278" in y["facts"][-1] and not y["known"]

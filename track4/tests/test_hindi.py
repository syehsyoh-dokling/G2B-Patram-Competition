"""Bills with Hindi on them: the extra question about the two parties, names, dates, digits, and questions asked at the same time."""
import json
import threading
import time

import pytest
from test_track4 import B, BUY, E, HEAD, READ, SUP, TODAY, TOTALS

SELLER, BUYER = "गणेश ट्रेडर्स", "मोहन किराना, इंदौर"
RIGHT = {"seller_name": SELLER, "seller_gstin": SUP, "buyer_name": BUYER, "buyer_gstin": BUY}


def read(first=None, head=None, party=RIGHT):
    asked, name = [], {"title": "कर बीजक", "supplier_name": SELLER}
    answers = {"read": {**READ, **name, **(first or {})}, "head": {**HEAD, "supplier_name": SELLER, **(head or {})}, "party": party, "totals": {"totals": TOTALS}, "items": {"items": READ["items"]}, "gstin": {}, "lines": {}}

    def ask(k, prompt, box=None):
        asked.append(k)
        return json.dumps(answers[k.split("_")[0]], ensure_ascii=False)

    got = B.read_bill(ask, TODAY)["fields"]
    return got, asked


@pytest.fixture(autouse=True)
def newest(monkeypatch):
    monkeypatch.setattr(B, "VERSION", 4)


def test_only_a_page_with_hindi_gets_the_question_about_the_parties():
    got, asked = read()
    assert asked == ["read", "head", "party"] and {f["status"] for f in got.values()} == {"ok"}
    assert got["supplier_name"]["value"] == SELLER
    assert "party" not in read({"title": "TAX INVOICE", "supplier_name": "Om Traders"}, {"supplier_name": "Om Traders"})[1]


def test_title_of_the_bill_is_not_part_of_the_name():
    assert B._firm("कर बीजक गणेश ट्रेडर्स") == SELLER and B._firm("टैक्स इनवॉइस: गणेश ट्रेडर्स") == SELLER
    assert B._firm("कर बीजक") is None and B._firm("Om Traders") == "Om Traders"


def test_buyer_taken_for_the_seller_is_not_accepted():
    got, _ = read({"supplier_name": BUYER}, {"supplier_name": BUYER})  # both looks have the wrong party
    assert got["supplier_name"]["status"] == "check" and got["supplier_name"]["value"] == SELLER


def test_gstins_the_wrong_way_round_are_put_right():
    got, _ = read({"supplier_gstin": BUY, "buyer_gstin": SUP})
    assert got["supplier_gstin"]["value"] == SUP and got["buyer_gstin"]["value"] == BUY


def test_one_gstin_for_both_parties_goes_to_a_person():
    got, _ = read({"buyer_gstin": SUP}, {"buyer_gstin": SUP}, {**RIGHT, "buyer_gstin": SUP})
    assert got["supplier_gstin"]["status"] == got["buyer_gstin"]["status"] == "check"


@pytest.mark.parametrize("text", ["05/11/2026", "०५/११/२०२६", "5 नवंबर 2026", "५ नवंबर २०२६"])
def test_dates_with_hindi_months_and_digits(text):
    assert E.printed_date(text) == "2026-11-05"


def test_questions_at_the_same_time_give_the_same_answers():
    now, most, lock = [0], [0], threading.Lock()

    def ask(k, prompt, box=None):
        with lock:
            now[0] += 1
            most[0] = max(most[0], now[0])
        time.sleep(0.05)
        with lock:
            now[0] -= 1
        return json.dumps({"read": READ, "head": HEAD}.get(k, {}))

    assert B.read_bill(B.ahead(ask), TODAY) == B.read_bill(ask, TODAY) and most[0] == 3

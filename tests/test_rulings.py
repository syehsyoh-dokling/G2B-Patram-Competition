"""Court rulings and the circular beside a truck: no key, no model, no network."""
import json

from suite import rulings


def result(bill="MH12AB1234", receipt="MH12AB1243", doubt=False, failed=("Same vehicle on e-way bill and lorry receipt",)):
    f = lambda k, v: {"key": k, "field": k[3:], "value": v, "doubt": doubt}  # noqa: E731
    return {"failed": list(failed), "fields": [f("e2.vehicle_number", bill), f("e3.vehicle_number", receipt), f("e1.seller_gstin", "27ZZZZZ0000Z1Z5"), f("e2.bill_number", "123456789012")]}


def test_characters_are_counted_as_the_court_counted_them():
    assert rulings.differ("3552", "5332") == 3 and rulings.differ("HR-46C-4623", "HR-58C-4623") == 2
    assert rulings.differ("MH 12 AB 1234", "MH12AB1234") == 0 and rulings.differ("MH12AB123", "MH12AB1234") == 1


def test_a_slip_and_another_truck():
    small, big = rulings.for_truck(result()), rulings.for_truck(result(receipt="KA05CD9876"))
    assert "2 characters" in small["said"][0] and "small mistake: detention" in small["said"][0] and "more than" in big["said"][0]
    assert {r["id"] for r in small["rulings"]} == {"hindustan_herbal_2024", "sl_yadav_cranes_2025"} and small["circular"]
    assert {o["what"] for o in small["official"]} == {"Seller GSTIN", "E-way bill", "Vehicle"}


def test_doubtful_values_and_other_faults_say_nothing():
    for r in (result(doubt=True), result(failed=())):
        x = rulings.for_truck(r)
        assert not x["said"] and not x["rulings"] and x["circular"] is None
    assert rulings.for_truck(result(doubt=True))["official"] == []


def test_no_vehicle_number_shows_both_sides():
    r = result(failed=())
    r["read"] = {"e2.vehicle_number": None, "e5.vehicle_number": None}
    x = rulings.for_truck(r)
    assert {y["result"] for y in x["rulings"]} == {"CANCELLED", "KEPT"} and "Part B" in x["said"][0]
    r["read"]["e5.vehicle_number"] = "MH12AB1234"  # one look did find it
    assert not rulings.for_truck(r)["rulings"]


def test_only_what_is_printed_counts():
    text = ["Delivered on 2.1.2024. The bill said 3552 and not 5332.", "The order is quashed and set aside."]
    got = dict(kind="VEHICLE", written="3552", right="3552", result="CANCELLED", amount="Rs. 5", decided="2024-01-03", reason="The order is quashed and set aside.")
    x = rulings.proved(got, text)
    assert x["result"] == "CANCELLED"
    assert rulings.proved({**got, "result": "KEPT"}, text)["result"] is None  # one look against the words: open
    assert rulings.proved({**got, "result": "KEPT"}, text, "CANCELLED")["result"] == "CANCELLED"
    assert rulings.by_words("Hence the writ petition fails and is hereby dismissed.") == "KEPT"
    assert rulings.by_words("The order is set aside. The matter is remanded to pass a fresh order.") == "DECIDE AGAIN"
    assert x["written"] == "3552" and x["page"] == 2 and set(x["refused"]) == {"right", "amount", "decided"} and x["right"] is x["amount"] is x["decided"] is None


def test_saved_readings_are_right_and_every_source_is_open():
    right, all_ = rulings.count()
    assert right == all_ == 30
    assert all(s["url"].startswith("https://") and len(s["sha256"]) == 64 for s in rulings.sources())
    assert {q["document"] for q in json.loads((rulings.FOLDER / "examples.json").read_text(encoding="utf-8"))} <= {s["id"] for s in rulings.sources()}

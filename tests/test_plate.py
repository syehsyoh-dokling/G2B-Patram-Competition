"""The number plate of the truck, a person's corrections, and the picture of a truck. No model is needed."""
import json
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "track1" / "dispatch")]
import run_cases as engine  # noqa: E402
from suite import arrival, plate  # noqa: E402

FLOW = json.loads((ROOT / "track1" / "dispatch" / "workflow.json").read_text(encoding="utf-8"))
CASES = {c["what"]: c for c in map(json.loads, (ROOT / "track1" / "dispatch" / "test" / "cases.jsonl").read_text(encoding="utf-8").splitlines())}


def judged(what, number, state="sure"):
    c = CASES[what]
    v = engine.case_values(c, FLOW, {}, True)
    day = date.fromisoformat(c["gold"]["lorry_receipt"]["dispatch_date"])
    r = arrival.check(v, engine.run_checks(FLOW, v), day, {"state": state, "value": number, "looks": []})
    return v, r, " ".join(arrival.facts(v, r, day)[0])


@pytest.mark.parametrize("raw, number", [("MH 19 DA 2278", "MH19DA2278"), ("M H 1 9 D A 2 2 7 8", "MH19DA2278"), ("IND MH-19-DA-2278", "MH19DA2278"), ("null", None), ("", None), ("MHI9DA2278", "MH19DA2278")])
def test_the_number_in_one_form(raw, number):
    assert plate.value(raw) == number


@pytest.mark.parametrize("answers, state, number", [
    (["MH19DA2278", "M H 1 9 D A 2 2 7 8"], "sure", "MH19DA2278"), (["MH19DA2278", "MH19DA2273", "MH19DA2278"], "sure", "MH19DA2278"),
    (["MH19DA2278", "MH19DA2273", "MH19DA2218"], "doubt", "MH19DA2278"), (["null", "null"], "doubt", None), (["MH19", "MH19"], "doubt", None), (["", "MH19DA2278", ""], "doubt", "MH19DA2278")])
def test_two_whole_numbers_must_be_the_same(tmp_path, answers, state, number):
    from PIL import Image

    Image.new("RGB", (60, 40)).save(tmp_path / "t.jpg")
    left = list(answers)
    r = plate.read(lambda _, q, __: json.dumps({"upper_line": left[0][:-4], "lower_line": left.pop(0)[-4:]}) if q == plate.LINES else left.pop(0), tmp_path / "t.jpg", tmp_path)
    assert (r["state"], r["value"]) == (state, number) and not left


def test_the_right_truck_passes():
    v = CASES["clean papers"]["gold"]["eway_bill"]["vehicle_number"]
    assert judged("clean papers", v)[1]["outcome"] == "GO"


def test_another_truck_is_held():
    _, r, said = judged("clean papers", "KA01AB1234")
    assert r["outcome"] == "HOLD" and r["failed"] == [plate.OTHER] and "KA01AB1234" in said and "another truck" in said


def test_a_plate_that_cannot_be_read_goes_to_a_person():
    _, r, said = judged("clean papers", None, "doubt")
    assert r["outcome"] == "PERSON" and "write its number" in said


def test_the_truck_shows_which_repair_is_right():
    v = CASES["vehicle_digit"]["gold"]
    bill, receipt = v["eway_bill"]["vehicle_number"], v["lorry_receipt"]["vehicle_number"]
    for number, paper in ((bill, "write the lorry receipt again"), (receipt, "Part B")):
        _, r, said = judged("vehicle_digit", number)
        assert r["outcome"] == "HOLD" and "Possible repair" not in said and paper in said.split("Repair needed:")[1]


def modules(monkeypatch, tmp_path):
    monkeypatch.setenv("SUITE_DATA", str(tmp_path))
    from suite.common import NotInDemo
    from suite.modules import invoices, trucks

    def no_words():
        def ask(*_):
            raise NotInDemo
        return ask

    monkeypatch.setattr(trucks, "patram_text", no_words)
    monkeypatch.setattr(invoices, "patram_text", no_words)
    return trucks, invoices


def test_a_person_corrects_the_truck_papers(monkeypatch, tmp_path):
    trucks, _ = modules(monkeypatch, tmp_path)
    c = CASES["clean papers"]
    v, day = engine.case_values(c, FLOW, {}, True), date.fromisoformat(c["gold"]["lorry_receipt"]["dispatch_date"])
    true = v["e2.vehicle_number"]
    v.update({"e2.invoice_value": 1.0, "e5.altered": True})
    first = json.loads(json.dumps(trucks.judge(v, {"state": "doubt", "value": None, "looks": []}, day), default=str))
    assert first["outcome"] == "PERSON"
    given = {f["key"]: None if f["value"] is None else str(f["value"]) for f in first["fields"]}
    with pytest.raises(ValueError):
        trucks.revise(first, {"plate": true}, day)
    with pytest.raises(ValueError):
        trucks.revise(first, {**given, "plate": "MH19"}, day)
    same, changed = trucks.revise(first, given, day)
    assert same["outcome"] == "HOLD" and not changed  # the person says the wrong value stands there: then the papers differ
    good, changed = trucks.revise(first, {**given, "plate": true, "e2.invoice_value": str(v["e1.grand_total"])}, day)
    assert good["outcome"] == "GO" and {x["field"] for x in changed} == {"plate", "e2.invoice_value"}
    assert trucks.revise(first, {**given, "plate": "KA01AB1234", "e2.invoice_value": str(v["e1.grand_total"])}, day)[0]["outcome"] == "HOLD"


def test_a_person_corrects_an_invoice(monkeypatch, tmp_path):
    _, invoices = modules(monkeypatch, tmp_path)
    c = CASES["clean papers"]["gold"]["invoice"]
    page = {"document_title": "TAX INVOICE", "invoice_number": "A-1", "invoice_date": "2026-10-01", "supplier_gstin": c["seller_gstin"], "buyer_gstin": c["buyer_gstin"],
            "place_of_supply_state_code": c["buyer_gstin"][:2], "gst_rate_percent": 18, "taxable_value": 1000, "cgst": 0, "sgst": 0, "igst": 180, "round_off": 0, "grand_total": 1810,
            "line_items": [{"description": "x", "quantity": 10, "rate": 100, "amount": 1000}], "unreadable_fields": [], "confident": True}
    res = {"a": page, "b": page, "doubtful": {"grand_total": "?"}, "marked": ["grand_total"], "objection": [], "agreed": True, "rounds": [True], "changed": {}}
    first = json.loads(json.dumps(invoices.result(res, date(2026, 12, 18))))
    assert first["outcome"] == "REVIEW"
    given = {f["key"]: None if f["value"] is None else str(f["value"]) for f in first["fields"]}
    assert invoices.revise(first, given, None)[0]["outcome"] == "FLAG"  # the sum is really wrong on the page
    good, changed = invoices.revise(first, {**given, "grand_total": "1,180.00"}, None)
    assert good["outcome"] == "APPROVE" and changed == [{"field": "grand_total", "from": 1810.0, "to": 1180.0}]


def test_the_picture_is_the_same_every_time():
    from suite import truck_photo

    a, b = (truck_photo.draw("MH19DA2278", "night", 3) for _ in range(2))
    assert a.size == (1280, 960) and a.tobytes() == b.tobytes()

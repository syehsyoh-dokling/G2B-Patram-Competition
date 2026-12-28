"""Version 6: Devanagari digits as they are printed, the one reading that fits every sum, a lost minus sign, a name with one other letter."""
import json
from datetime import date

import pytest
from test_track4 import B, BUY, E, SUP, TODAY

SELLER = "गणेश ट्रेडर्स"
DEVA = str.maketrans("0123456789", "०१२३४५६७८९")
GOOD = {"taxable_value": 84620.12, "cgst": 2115.51, "sgst": 2115.5, "igst": 0.0, "round_off": -0.13, "grand_total": 88851.0}
ROWS = [[6, 3251.87, 19511.22], [4, 154.28, 617.12], [12, 3777.02, 45324.24], [6, 3194.59, 19167.54]]


@pytest.fixture(autouse=True)
def newest(monkeypatch):
    monkeypatch.setattr(B, "VERSION", 7)


def sums(**other):
    return {**GOOD, **other}


def test_digits_of_several_looks_are_put_together():
    assert B._mixes([517.32, 547.38]) >= {517.32, 517.38, 547.32, 547.38}
    assert 1175.52 in B._mixes([9175.52])  # १ and ९ look almost the same
    assert B._mixes([None]) == set() and B._mixes([22.5, 100.0]) >= {22.5, 100.0}


def test_the_one_reading_that_fits_every_sum():
    looks = [sums(taxable_value=84620.92, cgst=2115.54, round_off=-0.93, grand_total=88849.0), sums(taxable_value=84620.22, cgst=2115.52, grand_total=88854.0), sums(taxable_value=84620.22, grand_total=88853.0)]
    rows = [[[6, 3251.87, 11511.22], [4, 154.28, 617.22], [12, 3777.02, 45324.24], [6, 3994.59, 99967.54]], [[6, 3251.87, 99511.22], [4, 154.28, 657.12], [12, 3777.02, 45324.24], [6, 3194.59, 99167.54]]]
    got, amounts = B._proved(looks, rows, "2026-07-23")
    assert got == GOOD and amounts == [r[2] for r in ROWS]


@pytest.mark.parametrize("wrong", [{"grand_total": 98852.0}, {"cgst": 3115.51}, {"taxable_value": 85620.12}])
def test_a_bill_that_contradicts_itself_is_never_proved(wrong):
    assert B._proved([sums(**wrong)] * 3, [ROWS, ROWS], "2026-07-23") is None
    assert B._proved([GOOD] * 3, [ROWS, [[6, 3251.87, 19511.22]]], "2026-07-23") is None  # the two looks do not even see the same rows
    assert B._proved([GOOD] * 3, [[[7, 3251.87, 19511.22], *ROWS[1:]]], "2026-07-23") is None  # quantity x price does not fit


def bill(kind=None, day="23/07/2026", latin=None, total_looks=(), top=SELLER, **first):
    """Patram's answers for one bill with Devanagari digits. latin: what it makes of the amounts when it turns them into 0-9."""
    asked, wrong = [], latin or GOOD
    hi = lambda x: str(x).translate(DEVA)  # noqa: E731
    head = {"supplier_name": SELLER, "buyer_gstin": BUY, "invoice_number": "A/77", "invoice_date": first.pop("head_date", "23/06/2024"), "place_of_supply_code": "27"}
    read = {"title": "कर बीजक", **head, "invoice_date": "23/06/2024", "supplier_gstin": SUP, "items": [[r[2], None] for r in ROWS], **wrong, "unclear": [], **first}
    looks = iter(total_looks)

    def ask(k, prompt, box=None):
        asked.append(k)
        if k == "kind":
            return json.dumps(kind or {"invoice_date": hi(day), "grand_total": hi(GOOD["grand_total"])}, ensure_ascii=False)
        if k == "date_n":
            return json.dumps({"invoice_date": hi(day)}, ensure_ascii=False)
        if k.startswith("rows_n"):
            return json.dumps({"rows": [[hi(x) for x in r] for r in ROWS]}, ensure_ascii=False)
        if k.startswith("sums_n"):
            total = next(looks, GOOD["grand_total"])
            return json.dumps({"totals": [{"label": w, "amount": hi(x)} for w, x in (("कर योग्य मूल्य", GOOD["taxable_value"]), ("सीजीएसटी", GOOD["cgst"]), ("एसजीएसटी", GOOD["sgst"]), ("पूर्णांकन", GOOD["round_off"]), ("कुल राशि", total))]}, ensure_ascii=False)
        return json.dumps({"read": read, "party": {"seller_name": SELLER, "seller_gstin": SUP, "buyer_name": "मोहन किराना", "buyer_gstin": BUY}, "top": {"seller_name": top, "seller_gstin": SUP}}.get(k, head if k.startswith("head") else {}), ensure_ascii=False)

    got = B.read_bill(ask, TODAY if TODAY > date(2026, 7, 23) else date(2026, 12, 18))
    return got, asked


def test_a_wrong_date_is_put_right_by_the_digits_as_printed(monkeypatch):
    f = bill(head_date="23/09/2024")[0]["fields"]["invoice_date"]  # the first two looks disagree
    assert (f["value"], f["status"]) == ("2026-07-23", "ok")
    f = bill()[0]["fields"]["invoice_date"]  # they agree on another date: two against two
    assert f["status"] == "check" and {f["value"], f["other"]} == {"2026-07-23", "2024-06-23"}
    monkeypatch.setattr(B, "VERSION", 6)
    assert bill()[0]["fields"]["invoice_date"]["status"] == "ok"


def test_wrong_latin_amounts_are_replaced_by_the_proved_ones():
    got, asked = bill(latin=sums(taxable_value=67820.92, grand_total=66748.0, round_off=-0.93))
    assert {k: got["fields"][k]["value"] for k in B.AMOUNTS} == GOOD and all(got["fields"][k]["status"] == "ok" for k in B.AMOUNTS)
    assert "sums_n3" in asked and B.check_lines(lambda *a: pytest.fail("no further question"), got)["line_errors"] == []


def test_a_total_that_most_looks_read_otherwise_goes_to_a_person():
    got, _ = bill(kind={"invoice_date": "२३/०७/२०२६", "grand_total": "८८,८४१"}, latin=sums(grand_total=66748.0), total_looks=[88841.0, 88841.0, 88851.0])
    f = got["fields"]["grand_total"]
    assert f["status"] == "check" and f["value"] == 88851.0 and f["other"] == 88841.0
    assert got["fields"]["cgst"]["status"] == "ok"


def test_lost_minus_sign_of_the_rounding():
    got, _ = bill(day="23/06/2024", latin=sums(round_off=0.13))
    assert got["fields"]["round_off"]["value"] == -0.13 and {got["fields"][k]["status"] for k in B.AMOUNTS} == {"ok"}


def test_one_other_letter_in_the_name_goes_to_a_person():
    f = bill(top="कर बीजक गणेश ट्रेड्स")[0]["fields"]["supplier_name"]
    assert f["status"] == "check" and f["other"]
    assert bill()[0]["fields"]["supplier_name"]["status"] == "ok" and E.distance(B._name("गणेश ट्रेड्स"), B._name(SELLER)) <= 2

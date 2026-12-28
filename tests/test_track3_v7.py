"""Version 7 of the steps of Track 3: the item table with its own columns, a third look before an invoice is called wrong, the place of supply, pages answered with "null"."""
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
CASES = {c["case_id"]: c["gold_fields"] for c in run_trust.load_cases("cases", 0)}
COLUMNS = ["Sl", "Item", "HSN", "Qty", "Rate", "Sch %", "Sch Amt", "Cash %", "Taxable", "GST %", "Net Amt"]


@pytest.fixture(autouse=True)
def present(monkeypatch):
    monkeypatch.setattr(review, "VERSION", 7)  # and put back afterwards: run_trust.main() sets it for a whole set


def test_columns_are_found_by_their_headings():
    rows = review.table_rows(COLUMNS, [COLUMNS, ["1", "Gloves", "4015", "4", "4,811.72", "2", "384.94", "2", "18,484.70", "18", "21,811.95"]])
    assert rows == [{"quantity": 4.0, "rate": 4811.72, "amount": 18484.7, "gst": 18.0, "discounts": ["2%", 384.94, "2%"]}]
    assert trust.rules.line_ok(rows[0])


def test_packages_are_quantities_and_the_total_with_tax_is_not_the_amount():
    rows = review.table_rows(["Item", "HSN", "Pkgs", "Price", "Taxable", "GST", "Total"], [["Soap", "3401", "44", "3,782.00", "1,66,408.00", "5%", "1,74,728.40"]])
    assert rows[0]["quantity"] == 44 and rows[0]["amount"] == 166408 and rows[0]["gst"] == 5


def test_tax_lines_inside_the_table_are_no_items():
    cols = ["Sl", "Description of Goods", "HSN/SAC", "Quantity", "Rate", "per", "Amount"]
    rows = [["1", "Yarn", "5205", "31 Box", "748.51", "Box", "23,203.81"], ["", "CGST @ 2.5%", "", "", "", "", "580.10"], ["", "SGST @ 2.5%", "", "", "", "", "580.09"], ["", "Total", "", "31 Box", "", "", "Rs 24,364.00"]]
    assert len(review.table_rows(cols, rows)) == 1
    assert [x["amount"] for x in review._lines_below(rows)][:2] == ["580.10", "580.09"]


@pytest.mark.parametrize("rows", [[["1", "x"]], [["1", "Gloves", "4015", "?", "48", "2", "3", "2", "18", "18", "21"]], "null", None])
def test_an_unclear_table_is_not_used(rows):
    assert review.table_rows(COLUMNS, rows) is None


def _page(n=2):
    f = copy.deepcopy(next(g for g in CASES.values() if len(g["line_items"]) == n and g["buyer_gstin"] and trust.rules.check(g, today=TODAY)["decision"] == "APPROVE"))
    return f


def _answers(gold, table=None, large=None):
    rows = lambda f: json.dumps({"rows": [[str(i), "x", str(li["quantity"]), str(li["rate"]), str(li["amount"])] for i, li in enumerate(f["line_items"], 1)]})
    totals = json.dumps({"totals": [{"label": k, "amount": gold[f]} for k, f in (("Taxable value", "taxable_value"), ("CGST", "cgst"), ("SGST", "sgst"), ("IGST", "igst"), ("Round off", "round_off"), ("Grand total", "grand_total"))]})

    def ask(k, prompt, zoom=False):
        if k == "table_columns":
            return json.dumps({"columns": ["Sl", "Item", "Qty", "Rate", "Amount"]})
        return rows(table or gold) if k == "table_rows" else rows(large or table or gold) if k == "table_large" else totals
    return ask


def test_the_same_misread_twice_is_put_right_by_two_new_looks():
    gold = _page()
    bad = copy.deepcopy(gold)
    bad["line_items"][0]["amount"] += 10
    a, _, changed, doubt = review._third_look(bad, copy.deepcopy(bad), _answers(gold), {}, TODAY)
    assert changed == {"line1.amount": gold["line_items"][0]["amount"]} and not doubt
    assert "R3_LINE_MATH" in trust.run_rules(a, TODAY)[0]


def test_one_new_look_alone_only_raises_a_doubt():
    gold = _page()
    bad = copy.deepcopy(gold)
    bad["line_items"][0]["amount"] += 10
    a, _, changed, doubt = review._third_look(bad, copy.deepcopy(bad), _answers(gold, table=bad, large=gold), {}, TODAY)
    assert a == bad and not changed and "line1.amount" in doubt


def test_an_error_on_the_invoice_stays_an_error():
    wrong = _page()
    wrong["grand_total"] += 100
    a, _, changed, doubt = review._third_look(wrong, copy.deepcopy(wrong), _answers(wrong), {}, TODAY)
    assert a == wrong and not changed and not doubt


def _other_state(f):
    return next(s for s in ("09", "27", "33") if s not in (f["supplier_gstin"][:2], f["buyer_gstin"][:2]))


def test_an_invented_place_of_supply_is_replaced_and_a_printed_one_stays():
    f = _page()
    f["place_of_supply_state_code"] = _other_state(f)
    a, _, new = review._place(f, copy.deepcopy(f), lambda *_: '{"place_of_supply": null}', TODAY)
    assert a["place_of_supply_state_code"] == f["buyer_gstin"][:2] and new
    for text in ('{"place_of_supply": "Uttar Pradesh (09)"}', "no idea", ""):
        assert review._place(f, copy.deepcopy(f), lambda *_, t=text: t, TODAY)[2] == {}


def test_the_gstin_of_the_buyer_is_no_reading_of_the_supplier():
    f = _page()
    bad = f["supplier_gstin"][:9] + ("3" if f["supplier_gstin"][9] != "3" else "4") + f["supplier_gstin"][10:]
    read = f | {"supplier_gstin": bad}
    _, _, changed, doubt, _ = review._apply(read, copy.deepcopy(read), {"supplier_gstin": None}, None, {"supplier_gstin": f["buyer_gstin"]}, TODAY)
    assert not changed and doubt == {"supplier_gstin"}


def test_a_block_that_only_says_total_tax_proves_nothing():
    text = json.dumps({"totals": [{"label": "Taxable Value", "amount": "100.00"}, {"label": "Total Tax Amount", "amount": "18.00"}, {"label": "Total", "amount": "118.00"}]})
    assert review.printed_totals(text) == {}


def test_letters_lost_in_front_of_an_invoice_number_are_no_difference():
    assert review._same("invoice_number", "99042627", "SYN-9904/26-27")
    assert not review._same("invoice_number", "SYN-9905/26-27", "SYN-9904/26-27")


def test_a_page_answered_with_null_is_read_in_parts():
    gold = _page()
    gold.pop("gst_rate_percent", None)
    ask0 = _answers(gold)
    head = json.dumps({n: gold[n] for n in trust.TEXTS})
    totals = json.loads(ask0("totals", ""))["totals"]
    for x in totals:
        x["label"] += " @ 9%" if x["label"] in ("CGST", "SGST") else ""
    read = review._from_parts(lambda k, *_: head if k.startswith("part_header") else json.dumps({"totals": totals}) if k.startswith("part_totals") else ask0(k, ""), {}, False)
    assert read["grand_total"] == gold["grand_total"] and len(read["line_items"]) == 2 and read["cgst_rate_percent"] == 9
    assert review._from_parts(lambda *_: "null", {}, True) is None


def test_every_set_is_scored_with_its_own_version(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run_trust.py", "--from-reads", str(ROOT / "results/final_new"), "--sets", "public2", "--limit", "20", "--out", str(tmp_path)])
    run_trust.main()
    assert review.VERSION == run_trust.FROZEN["public2"] == 1


def test_version_8_leaves_a_5_that_should_be_an_s_alone(monkeypatch):
    printed = next(json.loads(x) for x in open(ROOT / "track3" / "fresh8" / "cases.jsonl", encoding="utf-8") if '"new_021"' in x)["gold_fields"]["supplier_gstin"]
    good = printed[:-1] + "S"
    assert printed[-1] == "5" and trust.rules.gstin_ok(good)
    assert not trust.rules.gstin_ok(printed)
    assert review._twins({"supplier_gstin": printed})["supplier_gstin"] == good  # version 7 made a wrong number valid: new_021 of fresh8
    monkeypatch.setattr(review, "VERSION", 8)
    assert review._twins({"supplier_gstin": printed})["supplier_gstin"] == printed


@pytest.mark.parametrize("folder, name, case", [("final_v7", "fresh8", "new_021"), ("final_v7", "shapes", "shape_008")])
def test_version_8_sends_both_slips_of_version_7_to_a_person(monkeypatch, folder, name, case):
    monkeypatch.setattr(review, "VERSION", 8)
    raw = next(r["raw"] for r in map(json.loads, open(ROOT / "results" / folder / f"reads_{name}.jsonl", encoding="utf-8")) if r["case_id"] == case)
    a, b = (trust.clean(review.ref.parse_json(raw[k])) for k in "AB")
    res = review.run(a, b, lambda k, *_: raw.get(k, ""), TODAY)
    assert {"new_021": "supplier_gstin", "shape_008": "buyer_gstin"}[case] in res["doubtful"]

"""CORD-v2 runner: labels, amounts, checks and scoring, with hand-made receipts."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "track3"))
import run_cord as c  # noqa: E402

TRUTH = json.dumps({"gt_parse": {"menu": [{"nm": "TEH", "cnt": "2", "price": "20.000"}, {"nm": "NASI", "price": "45,000"}],
                                 "sub_total": {"subtotal_price": "65.000", "tax_price": "6.500"},
                                 "total": {"total_price": "Rp 71.500", "cashprice": "100.000", "changeprice": "28.500"}}})
READ = {"items": [{"name": "TEH", "price": "20.000"}, {"name": "NASI", "price": "45,000"}], "subtotal": "65.000", "discount": None,
        "service": None, "tax": "6.500", "total": "71.500", "cash": "100.000", "change": "28.500"}


def test_amounts():
    assert [c.amount(x) for x in ("60.000", "60,000", "Rp. 60.000,00", 60000, 60000.0, "-5.000", None, "", "x")] == \
        [60000] * 5 + [5000, None, None, None]


def test_labels_with_one_item_or_missing_parts():
    g = c.gold(json.dumps({"gt_parse": {"menu": {"nm": "A", "price": "5,000"}, "total": {"total_price": ["5,000"]}}}))
    assert g["items"] == [5000] and g["total"] == 5000 and g["tax"] is None


def test_good_receipt_is_accepted():
    a = c.parse("```json\n" + json.dumps(READ) + "\n```")
    assert a == c.gold(TRUTH) and all(ok for _, _, ok in c.checks(a)) and len(c.checks(a)) == 3
    s = c.status(a, a)
    assert s["total"] == s["item 1"] == "accept" and s["discount"] == "abstain"


def test_same_misread_twice_is_caught_by_the_sums():
    a = c.parse(json.dumps({**READ, "total": "77.500"}))
    assert c.status(a, a)["total"] == "review"
    r = c.score([{"gold": c.gold(TRUTH), "a": a, "b": a}])
    assert r["patram_alone"]["silent"] > 0 and r["agree"]["silent"] > 0 and r["system"]["silent"] == 0


def test_reads_that_differ_and_broken_json():
    a, b = c.parse(json.dumps(READ)), c.parse(json.dumps({**READ, "cash": "10.000"}))
    assert c.status(a, b)["cash"] == "review"
    assert c.status(c.parse("not json"), a)["total"] == "abstain"


def test_run_saves_each_receipt_and_goes_on(tmp_path):
    rows = [{"id": f"r{i}", "page": "p", "gold": c.gold(TRUTH)} for i in range(3)]
    calls = []
    f = tmp_path / "reads.jsonl"
    assert not c.run(rows, None, f, hours=-1)
    assert c.run(rows[:2], lambda *x: calls.append(x) or json.dumps(READ), f, 1)
    assert c.run(rows, lambda *x: calls.append(x) or json.dumps(READ), f, 1)
    assert len(calls) == 6 and len(f.read_text().splitlines()) == 3

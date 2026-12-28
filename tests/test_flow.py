"""The score of the whole way (suite/flow_test.py) has to notice a transport that was paid wrongly. Saved answers only: no network and no key."""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import flow_test as F  # noqa: E402


@pytest.fixture
def practice(monkeypatch, tmp_path):
    (tmp_path / "dev3").mkdir()
    for n in ("cases.jsonl", "transport.jsonl", "money.json"):
        shutil.copy(ROOT / "suite" / "flow" / "dev3" / n, tmp_path / "dev3" / n)
    monkeypatch.setattr(F, "OUT", tmp_path)
    cases = [json.loads(x) for x in (tmp_path / "dev3" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    rows = {r["case_id"]: r for r in map(json.loads, (tmp_path / "dev3" / "transport.jsonl").read_text(encoding="utf-8").splitlines())}

    def log(**change) -> str:
        """change: truck -> what its saved answer says instead"""
        new = [{**r, **change.get(k, {})} for k, r in rows.items() if change.get(k, {}) is not None]
        (tmp_path / "dev3" / "transport.jsonl").write_text("".join(json.dumps(r) + "\n" for r in new), encoding="utf-8")
        return "\n".join(F.transport_log("dev3", cases))

    return rows, log


def test_the_practice_run_was_right(practice):
    _, log = practice
    text = log()
    assert "9 of 9 = 100.0%" in text and "must not be paid | 0 of 6" in text and "paid rightly | 3 of 3" in text and "DOES NOT FIT" not in text


def test_every_kind_of_wrong_payment_is_noticed(practice):
    rows, log = practice
    good = rows["dev3_01"]
    paid = {k: good[k] for k in ("state", "instruction", "transfer")}
    assert "must not be paid | 1 of 6" in log(dev3_03=paid)  # the sender had paid already
    for wrong in ({"amount": float(good["instruction"]["amount"]) + 0.01}, {"account_number": "000011112222"}, {"ifsc": "SYNB0000000"}):
        text = log(dev3_01={"instruction": {**good["instruction"], **wrong}})
        assert "8 of 9" in text and "paid rightly | 2 of 3" in text and "- dev3_01 (in order): must be paid, was paid" in text
    assert "8 of 9" in log(dev3_01={"state": "returned"}) and "8 of 9" in log(dev3_01={"transfer": None}) and "- dev3_01: no result" in log(dev3_01=None)
    assert "dev3_01 weight_kg: read 1, printed" in log(dev3_01={"reads": [{"field": "weight_kg", "read": "1", "true": "2", "ok": False, "doubt": False}]})


def test_the_plan_of_the_third_set_was_kept():
    cases = [json.loads(x) for x in (ROOT / "suite" / "flow" / "third" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    ends = [(c["end"], c["transport"]["end"], c["transport"]["what"]) for c in cases]
    assert len(ends) == 40 and sum(e == "paid" for _, e, _ in ends) == 18 and all(t == "not paid" for e, t, _ in ends if e == "Gate")
    assert {c["case_id"] for c in cases} == {r.split(",")[0] for r in (ROOT / "suite" / "flow" / "third" / "expected.csv").read_text(encoding="utf-8").splitlines()[1:]}

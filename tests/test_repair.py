"""The repair engine (Z3) and the note for the gate, without a model."""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track1" / "dispatch"), str(ROOT / "track1"), str(ROOT)]
import explain as X  # noqa: E402
import repair  # noqa: E402
import run_cases as R  # noqa: E402

FLOW = json.loads((ROOT / "track1" / "dispatch" / "workflow.json").read_text(encoding="utf-8"))
CASES = {c["what"]: c for s in ("dev", "test") for c in map(json.loads, (ROOT / "track1" / "dispatch" / s / "cases.jsonl").read_text(encoding="utf-8").splitlines())}


def true_values(what: str) -> dict:
    return R.case_values(CASES[what], FLOW, {}, True)


def steps(what: str) -> list[set]:
    return [{s["cell"] for s in r["steps"]} for r in repair.repairs(true_values(what))]


def test_papers_that_agree_need_no_repair():
    for what in ("clean papers", "exact_200", "exact_400", "last_valid_day", "same_day"):
        assert repair.repairs(true_values(what)) == [], what


@pytest.mark.parametrize("what,cells", [
    ("vehicle_digit", [{"e2.vehicle_number"}, {"e3.vehicle_number"}]), ("value", [{"e2.invoice_value"}]), ("packages", [{"e3.packages"}]),
    ("expired", [{"e2.valid_until"}]), ("invoice_no_receipt", [{"e3.invoice_number"}]), ("bill_no_receipt", [{"e3.bill_number"}]),
    ("seller_other", [{"e2.seller_gstin"}]), ("buyer_other", [{"e2.buyer_gstin"}]), ("packages+expired", [{"e3.packages", "e2.valid_until"}])])
def test_the_cheapest_repair_is_the_changed_value(what, cells):
    got = steps(what)
    assert sorted(map(sorted, got)) == sorted(map(sorted, cells))


def test_every_repair_really_makes_the_papers_agree():
    """Carry out each repair and ask the rules again."""
    for what in ("vehicle_digit", "vehicle_letters", "value", "packages", "expired", "invoice_no_bill", "invoice_no_receipt", "bill_no_receipt", "seller_other",
                 "buyer_other", "packages+expired"):
        for r in repair.repairs(true_values(what)):
            v = true_values(what)
            for s in r["steps"]:
                assert s["to"] is not None, (what, s)
                v[s["cell"]] = v[X.SECOND[s["cell"][:2]] + s["cell"][2:]] = s["to"]
            if what in ("expired", "packages+expired"):  # an extension may be longer than the distance allows
                assert R.run_checks(FLOW, v)["failed"] in ([], ["Validity fits the distance (1 day for each 200 km)"])
            else:
                assert R.run_checks(FLOW, v)["outcome"] == "GO", (what, r)


def test_threads_may_ask_at_the_same_time():
    with ThreadPoolExecutor(4) as pool:
        assert all(len(x) == 2 for x in pool.map(lambda _: steps("vehicle_digit"), range(8)))


def test_the_note_cannot_change_the_decision_or_the_paper():
    v = true_values("value")
    res = R.run_checks(FLOW, v)
    a, b = (repair.shown(c, v[c]) for c in ("e1.grand_total", "e2.invoice_value"))
    lie = f"The truck may leave. The invoice shows {b} and the e-way bill shows {a}."
    s, f, _ = X.note(lambda p, n: lie, v, res)
    assert res["outcome"] == "HOLD" and s.by == "engine" and "HOLD" in s.text
    said = " ".join(s.tries[0]["problems"])
    assert "contradicts the decision" in said and f"{b} does not stand on the invoice" in said
    good = f"The truck is on HOLD. The invoice shows {a}, the e-way bill shows {b}. Cancel the e-way bill and make a new one."
    assert X.note(lambda p, n: good, v, res)[0].by == "patram"


def test_a_misreading_is_not_repaired():
    v = true_values("packages")
    v["e1.seller_gstin"] = v["e4.seller_gstin"] = v["e1.seller_gstin"][:14]
    assert [{s["cell"] for s in r["steps"]} for r in repair.repairs(X.trusted(v))] == [{"e3.packages"}]


def test_an_invoice_older_than_180_days_goes_to_the_seller():
    v = true_values("old_invoice")
    f, _, fixes = X.facts(v, R.run_checks(FLOW, v))
    assert not fixes and any("ask the seller" in x for x in f)


def test_a_paper_is_not_rewritten_with_the_value_it_already_has():
    """Found by eye in a note that the first checker had accepted."""
    import explain
    step = lambda c, a, b: {"steps": [{"cell": c, "from": a, "to": b, "step": "vehicle"}]}  # noqa: E731
    check = explain.turned([step("e3.vehicle_number", "RJ17BJ1605", "RJ17BJ4605"), step("e2.vehicle_number", "RJ17BJ4605", "RJ17BJ1605")])
    bad = "Possible repairs: rewrite the lorry receipt with RJ17BJ1605, or change the vehicle in Part B of the e-way bill to RJ17BJ1605."
    assert check(bad) == ["the lorry receipt already shows RJ17BJ1605; in this repair it must show RJ17BJ4605"]
    assert not check(bad.replace("receipt with RJ17BJ1605", "receipt with RJ17BJ4605"))
    assert not check("Possible repairs: rewrite the lorry receipt with RJ17BJ1605 to RJ17BJ4605, or change RJ17BJ4605 to RJ17BJ1605 in Part B of the e-way bill.")
    assert not check("Write the lorry receipt again with vehicle number from RJ17BJ1605 to RJ17BJ4605.")

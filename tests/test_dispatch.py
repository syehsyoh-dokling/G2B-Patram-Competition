"""Truck dispatch check: the workflow file, its formulas and the test labels."""
import json
import re
import sys
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "track1" / "dispatch"
sys.path.insert(0, str(D))
import build_workflow  # noqa: E402
import run_cases as rc  # noqa: E402
import score_playground as sp  # noqa: E402

FLOW = json.loads((D / "workflow.json").read_text(encoding="utf-8"))
CASES = [json.loads(x) for x in (D / "test" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]


def outcome(case, **change):
    v = rc.case_values(case, FLOW, {}, gold=True)
    v.update(change)
    return rc.run_checks(FLOW, v)


def test_file_is_what_the_builder_writes():
    assert build_workflow.workflow() == FLOW


def test_enough_cases_and_not_a_ready_made_template():
    assert len(CASES) >= 15
    assert {c["expected"] for c in CASES} == {"GO", "HOLD", "PERSON"}


@pytest.mark.parametrize("case", [c for c in CASES if c["expected"] != "PERSON"], ids=lambda c: f"{c['case_id']}-{c['what']}")
def test_rules_give_the_planned_outcome_on_true_values(case):
    assert outcome(case)["outcome"] == case["expected"]


def test_two_looks_that_differ_never_hold_and_never_go():
    r = outcome(CASES[0], **{"e6.vehicle_number": "MH01AA0001"})
    assert r["outcome"] == "PERSON" and not r["failed"]


def test_unread_or_altered_value_goes_to_a_person():
    assert outcome(CASES[0], **{"e2.valid_until": None, "e5.valid_until": None})["outcome"] == "PERSON"
    vehicle = next(c for c in CASES if c["what"] == "vehicle_digit")
    assert outcome(vehicle)["outcome"] == "HOLD"
    assert outcome(vehicle, **{"e6.altered": True})["outcome"] == "PERSON"


def test_short_gstin_or_plate_is_a_misread_not_a_violation():
    v = CASES[0]["gold"]["invoice"]["seller_gstin"]
    short = {k: v[:5] + v[6:] for k in ("e1.seller_gstin", "e2.seller_gstin", "e4.seller_gstin", "e5.seller_gstin")}
    assert outcome(CASES[0], **short)["outcome"] == "PERSON"
    assert outcome(CASES[0], **{"e3.vehicle_number": "GJO1GD7433", "e6.vehicle_number": "GJO1GD7433"})["outcome"] == "PERSON"


def test_dates_are_day_first():
    for s in ("03/11/2026", "03-11-2026", "3 Nov 2026", "03.11.2026 10:51 AM", "2026-11-03"):
        assert rc.to_date(s).isoformat() == "2026-11-03"


def test_playground_scoring():
    exp = [{"case_id": "a", "expected": "GO", "what": ""}, {"case_id": "b", "expected": "HOLD", "what": "x"}, {"case_id": "c", "expected": "PERSON", "what": "y"}]
    s = sp.score(exp, {"a": {"decision": "Passes every check"}, "b": {"decision": "Passes every check", "why": ""}})
    assert (s["ran"], s["right"], s["let_go"], s["problem_cases"]) == (2, 1, 1, 1)


def test_the_right_person_is_called():
    """The two named results open the next block, and they never change the decision that was frozen."""
    old = json.loads((D / "results" / "workflow_final.json").read_text(encoding="utf-8"))
    named = {r["key"]: r["calc"] for b in FLOW["blocks"] for r in b.get("rules", []) if r.get("key")}
    when = {b["id"]: b["when"]["items"] for b in FLOW["blocks"] if b.get("when")}
    fields = {b["id"]: {r.get("key") for r in b.get("rules", [])} for b in FLOW["blocks"]}
    assert all(i["field"] in fields[i["block"]] for items in when.values() for i in items)
    opens = {"GO": [], "HOLD": ["p1"], "PERSON": ["p2"]}
    for c in CASES:
        for change in ({}, {"e6.altered": True}, {"e2.valid_until": None, "e5.valid_until": None}):
            v = {**rc.case_values(c, FLOW, {}, gold=True), **change}
            got = rc.run_checks(FLOW, v)["outcome"]
            assert got == rc.run_checks(old, v)["outcome"]
            val = {k: None if any(v.get(r) is None for r in set(re.findall(r"\be\d+\.\w+", f))) else rc.evaluate(f, v) for k, f in named.items()}
            if None not in val.values():
                hit = [k for k, items in when.items() if all((val[i["field"]] == i["value"]) == (i["op"] == "equals") for i in items)]
                assert hit == opens[got], (c["case_id"], change)


def test_three_looks_a_shared_loss_is_repaired_only_by_another_paper():
    import build_workflow3
    flow = build_workflow3.workflow()
    assert json.loads((build_workflow3.two.HERE / "workflow3.json").read_text(encoding="utf-8")) == flow
    cases = [json.loads(x) for x in (rc.HERE / "three" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    c = next(c for c in cases if c["expected"] == "GO")
    full = rc.case_values(c, flow, {}, True)
    out = lambda **v: rc.run_checks(flow, full | {k.replace("__", "."): x for k, x in v.items()})["outcome"]
    bill = full["e2.bill_number"]
    assert out() == "GO" and out(e2__bill_number=bill[1:]) == "GO"  # one look lost a digit
    assert out(e2__bill_number=bill[1:], e5__bill_number=bill[1:]) == "GO"  # two did; the third and the lorry receipt show it whole
    assert out(e2__bill_number=bill[1:], e5__bill_number=bill[1:], e8__bill_number=bill[2:]) == "PERSON"
    other = bill[:-1] + str((int(bill[-1]) + 1) % 10)
    assert out(**{f"{b}__bill_number": other for b in ("e3", "e6", "e9")}) == "HOLD"  # the papers really differ
    assert out(e3__bill_number=other, e6__bill_number=other) == "GO"  # the third look and all looks at the e-way bill outvote two equal misreadings
    assert out(e3__bill_number=other, e9__bill_number=other) == "HOLD"  # only the third look, which is asked in another way, may do that
    plate = full["e2.vehicle_number"]
    same = lambda v, *looks: out(**{f"{b}__vehicle_number": v for b in looks})
    zero = "KA01AB1234"
    whole = {f"{b}__vehicle_number": zero for b in ("e2", "e5", "e8")}
    receipt = lambda v: out(**whole, **{f"{b}__vehicle_number": v for b in ("e3", "e6", "e9")})
    assert receipt("KAO1AB1234") == receipt(zero) == "GO"  # the letter O where a plate always has a digit
    assert receipt("KAO2AB1234") == "PERSON" and receipt("KA02AB1234") == "HOLD"
    assert same(plate[:-1] + str((int(plate[-1]) + 1) % 10), "e3", "e6", "e9") == "HOLD"
    assert out(e6__altered=True) == "PERSON" and out(e2__document_title="Tax Invoice") == "PERSON"


def test_workflow4_file_is_what_the_script_writes_and_judges_true_values():
    import build_workflow4 as four
    flow = four.workflow()
    assert json.loads((four.two.HERE / "workflow4.json").read_text(encoding="utf-8")) == flow


def test_a_sign_lost_in_reading_is_no_contradiction():
    import build_workflow4 as four
    import run_cases
    good = "36ZZZCX8514V4ZI"
    lost = lambda s, w=good: run_cases.evaluate(four.one_lost("e2.x", "e1.x"), {"e1.x": w, "e2.x": s})  # noqa: E731
    assert lost("36ZZZX8514V4ZI") and lost("36ZZCX8514V4ZI")
    assert not lost(good) and not lost("36ZZZX8514V4Z") and not lost("36ZZZX8514V5ZI") and not lost("36ZZZX8514V4ZI", "36ZZZCX8514V4ZZ")


def test_a_missing_paper_goes_to_a_person_and_is_named():
    """The Playground reads page 1 again when a page does not exist; the title then gives the gap away."""
    import make_gaps
    flow = json.loads((D / "workflow4.json").read_text(encoding="utf-8"))
    names = {"no_invoice": "invoice", "no_bill": "e-way bill", "no_receipt": "lorry receipt", "blank_bill": "e-way bill", "blank_receipt": "lorry receipt"}
    for part in ("gapdev", "gaps"):
        cases = [json.loads(x) for x in (D / part / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
        assert {c["what"] for c in cases} == set(make_gaps.ORDER)
        for c in cases:
            r = rc.run_checks(flow, rc.case_values(c, flow, {}, gold=True))
            assert (r["outcome"], r["failed"]) == (c["expected"], []), c["case_id"]
            if c["what"] in names:
                assert f"This paper is the {names[c['what']]}" in r["flagged"]


def test_the_pack_fits_a_new_account():
    flow = json.loads((D / "workflow4.json").read_text(encoding="utf-8"))
    cases = [json.loads(x) for x in (D / "pack" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(cases) == 15 and {c["expected"] for c in cases} == {"GO", "HOLD", "PERSON"}
    assert len(cases) * 5 * sum(b["type"] == "extract" for b in flow["blocks"]) == 825
    said = {"GO": "Passes every check", "HOLD": "Does not pass", "PERSON": "Marked for human review"}
    rows = [x for x in (D / "pack" / "README.md").read_text(encoding="utf-8").splitlines() if re.match(r"\| \d\d \|", x)]
    assert [r.split(" | ")[2].startswith(said[c["expected"]]) for r, c in zip(rows, cases)] == [True] * 15


def test_no_truck_with_a_hidden_value_leaves():
    import make_hidden as H
    flow = json.loads((H.HERE / "workflow4.json").read_text(encoding="utf-8"))
    cases = [json.loads(x) for x in (H.OUT / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    alone, ours = H.decide(cases, H.answers("hidden"), flow)
    assert len(cases) == 48 and set(ours.values()) == {"PERSON"} and list(alone.values()).count("GO") == 45

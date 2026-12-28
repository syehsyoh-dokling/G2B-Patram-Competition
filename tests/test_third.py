"""The third look (track1/dispatch/third.py): which reading wins, and when a person must still look. No model is needed."""
import json
import sys
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "track1" / "dispatch"
sys.path[:0] = [str(D), str(D.parent)]
import run_cases as engine  # noqa: E402
import realform  # noqa: E402
import third  # noqa: E402

FLOW = json.loads((D / "workflow.json").read_text(encoding="utf-8"))
CASES = [json.loads(x) for x in (D / "dev" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
GSTIN = CASES[0]["gold"]["invoice"]["seller_gstin"]


def gold(what="clean papers"):
    return engine.case_values(next(c for c in CASES if c["what"] == what), FLOW, {}, True)


@pytest.mark.parametrize("read, right", [("DLO5HB4579", "DL05HB4579"), ("GJO1GD7433", "GJ01GD7433"), ("MH05HB4579", "MH05HB4579"), ("MH27BH483I", "MH27BH4831"), ("MH27BH4831", "MH27BH4831"),
                                         ("MH274831", "MH274831"), (None, None), ("NOT READABLE", "NOT READABLE")])
def test_a_plate_is_only_put_in_form(read, right):
    assert third.plate(read) == right


@pytest.mark.parametrize("key, two, more, elsewhere, result", [
    ("grand_total", [10.0, 100.0], [], [], ("ask", None)),
    ("grand_total", [10.0, 100.0], [100.0], [], ("sure", 100.0)),
    ("grand_total", [10.0, 100.0], [20.0, 30.0], [100.0], ("open", None)),  # one look is never enough, even if another paper agrees
    ("grand_total", [10.0, 10.0], [100.0], [], ("ask", None)),
    ("grand_total", [10.0, 10.0], [100.0, 100.0], [100.0], ("sure", 100.0)),
    ("grand_total", [10.0, 10.0], [100.0, 100.0], [], ("open", None)),
    ("grand_total", [10.0, 10.0], [100.0, 10.0], [100.0], ("sure", 10.0)),  # a real contradiction stays one
    ("bill_number", ["31300823045"] * 2, ["313008233045"], [], ("ask", None)),
    ("bill_number", ["31300823045"] * 2, ["313008233045"] * 2, [], ("sure", "313008233045")),
    ("bill_number", ["31300823045"] * 2, ["31300823045"], ["313008233045"], ("ask", None)),  # the other paper has the 3 twice: that is how Patram misreads
    ("bill_number", ["31300823045"] * 2, ["31300823045"] * 3, ["313008233045"], ("open", None)),  # it may be printed too short, so a person looks; it does not pass
    ("bill_number", ["31300823045"] * 2, ["31300823045", "313008233045", "313008233045"], ["313008233045"], ("sure", "313008233045")),
    ("bill_number", ["31300823045"] * 2, ["31300823045", "313008233045"], ["313008233045"], ("ask", None)),  # one whole reading is not enough
    ("bill_number", ["4483333680696"] * 2, ["4483333680696"], ["448333680696"], ("ask", None)),
    ("bill_number", ["31300823045"] * 2, ["31300823045"], ["313008235045"], ("sure", "31300823045")),  # another number
    ("bill_number", ["31300823045"] * 2, ["31300823045"], ["31300823045"], ("sure", "31300823045")),  # both papers print it too short
    ("seller_gstin", [GSTIN.replace("ZZZ", "ZZ"), GSTIN], [GSTIN], [], ("sure", GSTIN)),
    ("vehicle_number", [None, None], ["MH27BH4831"], ["MH27BH4831"], ("open", None)),  # covered: a further look may not fill it in
])
def test_which_reading_counts(key, two, more, elsewhere, result):
    assert third.settle(key, two, more, set(elsewhere)) == result


@pytest.mark.parametrize("key, kind, raw, looks, value", [
    ("bill_number", "code", "8 0 2 4 4 4 4 1 1 0 5 0", [], "802444411050"), ("invoice_number", "code", "S Y N 2 6 2 7 3 0 9 8", ["SYN/26-27/3098"], "SYN/26-27/3098"),
    ("grand_total", "money", "2 9 8 7 1 2 7 5", [29712.75, 298712.75], 298712.75), ("grand_total", "money", "2 9 8 7 1 2 7 5", [], 298712.75),
    ("grand_total", "money", "2 , 9 8 , 7 1 2 . 7 5", [], 298712.75), ("vehicle_number", "code", "D L O 5 H B 4 5 7 9", [], "DL05HB4579"), ("bill_number", "code", "null", [], None)])
def test_a_spelled_answer_becomes_a_value(key, kind, raw, looks, value):
    assert third.answer(key, kind, raw, looks) == value


def printed(v):
    """A reader that spells what is printed."""
    return lambda b, key, n: " ".join(f"{v[f'{b}.{key}']:.2f}" if isinstance(v[f"{b}.{key}"], float) else str(v[f"{b}.{key}"])) if key in third.SPELLED else str(v[f"{b}.{key}"])


def test_more_looks_only_when_needed():
    def never(*_):
        raise AssertionError("no more looks are needed")

    assert third.decide(gold(), FLOW, never)[1]["outcome"] == "GO"
    v = gold()
    v["e3.vehicle_number"] = v["e6.vehicle_number"] = v["e3.vehicle_number"][:2] + v["e3.vehicle_number"][2:4].replace("0", "O") + v["e3.vehicle_number"][4:]
    assert third.decide(v, FLOW, never)[1]["outcome"] == "GO"
    v["e4.altered"] = True
    assert third.decide(v, FLOW, never)[1]["outcome"] == "PERSON"


def test_a_misread_value_is_settled():
    v, true = gold(), gold()
    v["e4.grand_total"] = 1.0
    _, r, asked = third.decide(v, FLOW, printed(true))
    assert r["outcome"] == "GO" and list(asked) == ["e1.grand_total"] and len(asked["e1.grand_total"]) == 1
    v = gold()
    v["e2.invoice_value"] = v["e5.invoice_value"] = 2.0  # the same mistake twice looks like a contradiction
    assert engine.run_checks(FLOW, v)["outcome"] == "HOLD"
    assert third.decide(v, FLOW, printed(true))[1]["outcome"] == "GO"


@pytest.mark.parametrize("case", [c for c in CASES if c["expected"] != "GO"], ids=lambda c: c["case_id"])
def test_a_problem_stays_a_problem_when_every_look_reads_right(case):
    v = engine.case_values(case, FLOW, {}, True)
    _, r, _ = third.decide(v, FLOW, printed(v))
    assert r["outcome"] == engine.run_checks(FLOW, v)["outcome"] and (case["expected"] == "PERSON" or r["outcome"] == "HOLD")


def test_values_in_the_boxes_of_the_official_form():
    one = realform.one
    assert one("vehicle_number", "KA12BE2345&3463&03/12/2022") == "KA12BE2345" and one("vehicle_number", "KA12BE2345") == "KA12BE2345"
    for box in ("37BZNPM9430M1KL,NICTECHNICALTEAM", "GSTIN:37BZNPM9430M1KLNICTECHNICALTEAM", "37BZNPM9430M1KL"):
        assert one("buyer_gstin", box) == "37BZNPM9430M1KL"
    for other in ("URP,BASAVANNI", "29BTPK6274K1ZK", "37BZNPM9430M1KL9", "33ZZZZCH6766G4ZP", None):  # nothing is added, cut or guessed
        assert one("seller_gstin", other) == other
    v = realform.tidy({"e2.bill_number": "131564210258", "e2.invoice_number": "1315 6421 0258", "e2.distance_km": 0.0, "e2.invoice_value": 0.0})
    assert v == {"e2.bill_number": "131564210258", "e2.invoice_number": None, "e2.distance_km": None, "e2.invoice_value": 0.0}


def test_the_drawn_papers_are_not_touched():
    """All saved looks at our own papers stay the same to the sign, so every result measured before still holds."""
    kinds = {b["id"]: {f["key"]: f["kind"] for f in b["fields"]} for b in json.loads((D / "workflow4.json").read_text(encoding="utf-8"))["blocks"] if b["type"] == "extract"}
    seen = changed = 0
    for path in sorted((D / "results").glob("reads_*.jsonl")):
        if path.stem in ("reads_official", "reads_layoutdev", "reads_layouts"):  # these have the shared boxes that tidy() is for
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("block") in kinds:
                k = kinds[r["block"]]
                v = {f"{r['block']}.{a}": engine.clean(x, k[a]) for a, x in engine.parse(r["raw"]).items() if a in k}
                seen += len(v)
                changed += sum(realform.tidy(v)[a] != v[a] for a in v)
    assert seen > 30000 and changed == 0, (seen, changed)

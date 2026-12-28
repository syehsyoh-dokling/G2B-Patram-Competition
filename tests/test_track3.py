import copy
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "track3"))
import run_trust  # noqa: E402
import trust  # noqa: E402

TODAY = date(2026, 12, 18)
CASES = {c["case_id"]: c for c in run_trust.load_cases("cases", 0)}


def gold(cid="inv_001"):
    return copy.deepcopy(CASES[cid]["gold_fields"])


def status(a, b, policy="rules"):
    return {k: v["status"] for k, v in trust.judge(a, b, policy, TODAY).items()}


def test_clean_page_is_accepted_in_full():
    assert set(status(gold(), gold()).values()) == {"ACCEPT"}


def test_different_reads_go_to_review():
    b = gold()
    b["invoice_number"] = "SYN/26-27/756"
    s = status(gold(), b)
    assert s.pop("invoice_number") == "REVIEW" and set(s.values()) == {"ACCEPT"}


def test_same_misread_twice_is_caught_by_rules_only():
    bad = gold()
    bad["grand_total"] *= 10
    assert status(bad, bad, "agree")["grand_total"] == "ACCEPT"
    s = status(bad, bad)
    assert s["grand_total"] == "REVIEW"
    assert s["supplier_gstin"] == s["line1.amount"] == "ACCEPT"


def test_misread_gstin_character_fails_the_check_digit():
    bad = gold()
    g = bad["supplier_gstin"]
    bad["supplier_gstin"] = g[:7] + ("8" if g[7] != "8" else "3") + g[8:]
    assert status(bad, bad)["supplier_gstin"] == "REVIEW"


def test_unreadable_total_is_abstained_and_the_rest_still_answered():
    f = gold("inv_043")
    s = status(f, f)
    assert s["grand_total"] == "ABSTAIN" and s["taxable_value"] == s["supplier_gstin"] == "ACCEPT"


def test_value_for_an_unreadable_field_counts_as_silent_error():
    f = gold("inv_043")
    f.update(grand_total=1234.0, unreadable_fields=[])
    rows = {r["field"]: r for r in run_trust.field_rows(CASES["inv_043"], trust.judge(f, f, "single", TODAY))}
    assert rows["grand_total"]["status"] == "ACCEPT" and not rows["grand_total"]["right"]


def test_missing_buyer_gstin_is_an_answer_but_missing_supplier_is_not():
    f = gold("inv_002")
    assert f["buyer_gstin"] is None and status(f, f)["buyer_gstin"] == "ACCEPT"
    f["supplier_gstin"] = None
    assert status(f, f)["supplier_gstin"] == "ABSTAIN"


def test_broken_output_never_gives_an_accepted_field():
    assert "ACCEPT" not in status(gold(), None).values()
    assert set(status(None, None).values()) == {"ABSTAIN"}
    weird = {"line_items": ["x", None], "unreadable_fields": "none", "grand_total": "abc"}
    for pol in trust.POLICIES:
        trust.judge(weird, weird, pol, TODAY)
    assert trust.decide_invoice(None, gold(), TODAY)["decision"] == "REVIEW"


def test_invented_line_counts_as_wrong():
    f = gold()
    f["line_items"].append({"quantity": 1, "rate": 5, "amount": 5})
    wrong = [r["field"] for r in run_trust.field_rows(CASES["inv_001"], trust.judge(f, f, "agree", TODAY))
             if r["status"] == "ACCEPT" and not r["right"]]
    assert wrong == ["line3.quantity", "line3.rate", "line3.amount"]


def test_perfect_reads_give_every_planned_decision():
    for c in CASES.values():
        if not c["needs_batch"]:
            assert trust.decide_invoice(c["gold_fields"], c["gold_fields"], TODAY)["decision"] == c["expected_decision"]


def test_stress_set_is_complete():
    rows = run_trust.load_cases("stress", 0)
    assert len(rows) == 60 and len({r["condition"] for r in rows}) == 6
    for r in rows:
        assert (ROOT / "track3" / "stress" / r["image"]).exists()
        assert r["gold_fields"] == CASES[r["base"]]["gold_fields"]


def test_saved_reads_score_the_same(tmp_path):
    cmd = [sys.executable, str(ROOT / "track3" / "run_trust.py"), "--sets", "fresh4", "fresh", "--limit", "12", "--out"]
    subprocess.run([*cmd, str(tmp_path / "a"), "--reader", "mock"], check=True)
    subprocess.run([*cmd, str(tmp_path / "b"), "--from-reads", str(tmp_path / "a")], check=True)
    a, b = (json.loads((tmp_path / x / "track3_summary.json").read_text(encoding="utf-8"))["sets"] for x in "ab")
    assert a == b


def test_beam_font_draws_every_unit():
    sys.path.insert(0, str(ROOT / "data"))
    import make_synthetic_beams as mb
    assert {ord(c) for c in "²³⁴·"} <= mb.GLYPHS


class Clock:
    """A clock that moves ten seconds with every model call."""
    now = 0.0

    def time(self):
        return self.now


def read_with_clock(tmp_path, monkeypatch, deadline):
    clock, limits = Clock(), {}
    monkeypatch.setattr(run_trust, "time", clock)

    def generate(image, prompt, max_tokens):
        clock.now += 10
        limits[prompt.split()[0] + str(len(limits))] = max_tokens
        return "{}"
    cases = run_trust.load_cases("cases", 5)
    return cases, run_trust.read_pages("cases", cases, generate, tmp_path, False, {}, deadline), limits


def test_time_limit_stops_between_pages_and_scores_the_rest(tmp_path, monkeypatch):
    cases, n, limits = read_with_clock(tmp_path, monkeypatch, 60)
    assert 0 < n < 5
    s = run_trust.score_set("cases", cases, tmp_path / "reads_cases.jsonl", tmp_path)
    assert (s["pages"], s["pages_planned"]) == (n, 5)
    assert set(limits.values()) >= {1536, 512}


def test_without_a_time_limit_every_page_is_read(tmp_path, monkeypatch):
    assert read_with_clock(tmp_path, monkeypatch, None)[1] == 5


def test_run_with_no_time_left_ends_cleanly(tmp_path):
    cmd = [sys.executable, str(ROOT / "track3" / "run_trust.py"), "--reader", "mock", "--limit", "3",
           "--max-hours", "0.0000000001", "--out", str(tmp_path)]
    assert subprocess.run(cmd, capture_output=True, text=True).returncode == 0
    got = json.loads((tmp_path / "track3_summary.json").read_text(encoding="utf-8"))["sets"]
    assert {s["pages"] for s in got.values()} == {0} and set(got) >= {"fresh2", "fresh", "cases", "stress"}


def test_text_after_the_answer_is_ignored():
    good = json.dumps(gold())
    for tail in ("\nuser\nWhat is the total?\n{990.77}", "\n```\n```json\n" + good, "\nnull\nnull"):
        assert run_trust.parse("```json\n" + good + tail) == run_trust.parse(good)
    assert run_trust.parse(good[:-5]) is None and run_trust.parse("") is None


def test_model_that_never_stops_ends_the_run_on_the_first_page(tmp_path):
    cases, calls = run_trust.load_cases("cases", 5), []

    def generate(image, prompt, max_tokens):
        calls.append(prompt)
        return "FLAG" + "\n990.77" * 200
    try:
        run_trust.read_pages("cases", cases, generate, tmp_path, True, {})
    except SystemExit as e:
        assert "does not stop" in str(e) and len(calls) == 3
    else:
        raise AssertionError("the run went on")

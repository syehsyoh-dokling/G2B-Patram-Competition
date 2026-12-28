import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "track1"))
import rules  # noqa: E402
import score  # noqa: E402


def test_gstin_check_digit_on_published_example():
    assert rules.gstin_ok("27AAPFU0939F1ZV")
    assert not rules.gstin_ok("27AAPFU0939F1ZW")
    assert not rules.gstin_ok("27AAPFU0939F1Z")


def test_generated_cases_match_rules(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "track1" / "make_invoices.py"), "--out", str(tmp_path)], check=True)
    cases = [json.loads(x) for x in (tmp_path / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(cases) >= 15
    assert len(cases) == 50
    batch = rules.check_batch([c["gold_fields"] for c in cases], today=date(2026, 12, 18))
    for c, r in zip(cases, batch):
        assert r["decision"] == c["expected_decision"], c["case_id"]
        assert sorted(r["failed_rules"]) == sorted(c["expected_failed_rules"]), c["case_id"]
    fired = {rid for c in cases for rid in c["expected_failed_rules"]}
    assert fired == set(rules.RULES), "every rule must fail in at least one case"
    assert {c["expected_decision"] for c in cases} == {"APPROVE", "FLAG", "REVIEW"}
    assert len({c["impact"]["persona"] for c in cases}) >= 10
    for c in cases:
        assert c["gold_fields"]["supplier_name"].endswith("(SYNTHETIC)")
        assert (tmp_path / c["image"]).exists()


def test_score_perfect_and_silent(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "track1" / "make_invoices.py"), "--out", str(tmp_path)], check=True)
    cases = [json.loads(x) for x in (tmp_path / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    perfect = tmp_path / "perfect.csv"
    lines = ["case_id,decision,failed_rules"] + [
        f"{c['case_id']},{c['expected_decision']},{';'.join(c['expected_failed_rules'])}" for c in cases]
    perfect.write_text("\n".join(lines))
    s = score.score(cases, score.load_results(perfect))
    assert s["decision_accuracy"] == 1.0 and s["silent_approvals"] == 0 and s["flag_rule_match"] == 1.0
    approve_all = tmp_path / "all.csv"
    approve_all.write_text("\n".join(["case_id,decision,failed_rules"] + [f"{c['case_id']},APPROVE," for c in cases]))
    s2 = score.score(cases, score.load_results(approve_all))
    assert s2["silent_approvals"] == sum(c["expected_decision"] != "APPROVE" for c in cases)


def test_not_a_tax_invoice_goes_to_review():
    f = {"document_title": "PROFORMA INVOICE"}
    assert rules.check(f)["decision"] == "REVIEW"

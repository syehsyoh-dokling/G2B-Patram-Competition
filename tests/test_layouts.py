"""workflow5.json: papers of another layout. No network."""
import json
import sys
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "track1" / "dispatch"
sys.path.insert(0, str(D))
import baseline  # noqa: E402
import build_workflow4 as four  # noqa: E402
import build_workflow5 as five  # noqa: E402
import run_cases as rc  # noqa: E402

FLOW = json.loads((D / "workflow5.json").read_text(encoding="utf-8"))
SETS = {s: [json.loads(x) for x in (D / s / "cases.jsonl").read_text(encoding="utf-8").splitlines()] for s in ("layoutdev", "layouts", "six")}
SEEN_ONLY = {"altered_vehicle", "stamp_on_value", "smudged_validity", "torn_receipt", "wrong_bill", "wrong_receipt"}  # damage that only the picture shows


def test_the_file_is_what_the_script_writes_and_version_4_stays_as_it_was():
    assert five.workflow() == FLOW
    assert four.workflow() == json.loads((D / "workflow4.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", SETS)
def test_true_values_give_the_planned_outcome(name):
    for c in SETS[name]:
        if c["what"] not in SEEN_ONLY:
            assert rc.run_checks(FLOW, rc.case_values(c, FLOW, {}, True))["outcome"] == c["expected"], c["case_id"]


@pytest.mark.parametrize("printed, second, counts", [
    ("02-Oct-26", "2026-10-02", "2026-10-02"),
    ("02/10/26", "2026-10-02", "2026-10-02"),
    ("02-Oct-26", "2026-02-10", "02-Oct-26"),    # day and month turned around: stays unknown, so a person looks
    ("02/10/26", "2026-02-10", "02/10/26"),
    ("02-Oct-26", "2025-10-02", "02-Oct-26"),
    ("02-Oct-26", "1926-10-02", "02-Oct-26"),
    ("02-Oct-2026", "2025-01-01", "02-Oct-2026"),  # a full date is never replaced
    ("1/5/2026", "2020-05-01", "1/5/2026"),
    ("1 May 2026", "2020-05-01", "1 May 2026"),
])
def test_a_short_year_is_completed_only_if_the_rest_is_the_same(printed, second, counts):
    got = rc.evaluate(five.long_year("e1.a", "e1.b"), {"e1.a": printed.replace(" ", ""), "e1.b": second})
    assert got == counts.replace(" ", "")


def test_the_pack_still_fits_a_new_account():
    looks = sum(b["type"] == "extract" for b in FLOW["blocks"])
    assert looks * 5 * 15 <= 1000


def test_the_last_decision_counts():
    assert baseline.decision("DECISION: GO if ... \n**DECISION: HOLD**") == "HOLD"
    assert baseline.decision("I cannot say.") == "PERSON"

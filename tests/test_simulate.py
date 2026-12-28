"""The simulated company: its cases are complete, every end is there, and it is filled through the addresses of the application only. The whole run: python suite/simulate.py --check"""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "suite" / "company"
CASES = [json.loads(x) for x in (OUT / "cases.jsonl").read_text(encoding="utf-8").splitlines()]


def test_every_end_is_there():
    ends = Counter(c["end"] for c in CASES)
    assert len(CASES) == 50 and set(ends) == {"paid", "waits", "approved", "rejected", "returned", "held", "person", "refused", "road"}
    rows = json.loads((ROOT / "suite" / "scenarios" / "plan.json").read_text(encoding="utf-8"))["rows"]
    assert len(CASES) + len(rows) > 100


def test_its_papers_and_answers_are_in_the_repository():
    assert all((OUT / f).stat().st_size > 10_000 for c in CASES for f in c["files"])
    keys = [json.loads(x)["key"] for x in (OUT / "answers.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(keys) == len(set(keys)) > 500


def test_everything_is_invented():
    for c in CASES:
        assert c["supplier"]["gstin"][2:5] == "ZZZ" and c["supplier"]["ifsc"].startswith("SYNB") and c["true"]["invoice"]["invoice_number"].startswith("SYN/")


def test_nothing_is_written_past_the_addresses():
    code = (ROOT / "suite" / "simulate.py").read_text(encoding="utf-8")
    assert not re.search(r"sqlite3|\.db\b|INSERT |UPDATE ", code)

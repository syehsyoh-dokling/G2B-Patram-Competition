"""The scenarios and the test of the whole application: the plan is complete, and the saved results still give the numbers in the documents."""
import json
import re
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
S, W = ROOT / "suite" / "scenarios", ROOT / "suite" / "whole"


def test_every_part_has_its_scenarios_and_every_paper_is_there():
    p = json.loads((S / "plan.json").read_text(encoding="utf-8"))
    n = Counter(r["track"] for r in p["rows"])
    assert n[1] == 15 and n[3] == 14 and n[4] == 14 and n["Pay"] == 18 and len(p["questions"]) == 14
    for r in p["rows"]:
        for k in ("file", "picture", "proof", "truck"):
            assert not r.get(k) or (S / "papers" / r[k]).is_file(), r[k]
    assert {r["how"] for r in p["rows"]} == {"email", "phone", "upload"}


def test_the_mailbox_of_the_scenarios_cannot_reach_anybody():
    for f in (S / "mail").glob("*.eml"):
        head = f.read_bytes().split(b"\n\n")[0].replace(b"\r", b"").decode()
        assert all(a.endswith(".example") for a in re.findall(r"[\w.+-]+@[\w.-]+", head)), f.name


def test_the_table_of_results_belongs_to_the_saved_results():
    rows, text = json.loads((S / "results.json").read_text(encoding="utf-8")), (S / "RESULTS.md").read_text(encoding="utf-8")
    assert f"**{sum(r['ok'] for r in rows)} of {len(rows)} ended as written down before.**" in text
    assert not [r["id"] for r in rows if not r["ok"] and r.get("last") in ("paid", "GO", "approved")]  # what went another way let nothing through


@pytest.mark.skipif(not (W / "LOG.md").exists(), reason="not run yet")
def test_the_whole_application():
    import sys

    sys.path.insert(0, str(ROOT / "suite"))
    import whole_test

    x, text = whole_test.score(), (W / "LOG.md").read_text(encoding="utf-8")
    b = x["purchases"]
    assert len(b) == 40 and not [r["id"] for r in b if r["end"] != "paid" and r["paid"]]
    assert f"| purchase ended right | **{sum(r['ok'] for r in b)} of 40** |" in text
    assert all(r["wrong"] == 0 for r in x["books"].values())

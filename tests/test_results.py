"""The page "Accuracy Results": its numbers are those of the README files, and the trucks are scored from the saved answers."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "suite"), str(ROOT)]
import make_results as M  # noqa: E402
import playground_test as P  # noqa: E402

DATA = json.loads((ROOT / "suite" / "static" / "simulations.json").read_text(encoding="utf-8"))


def test_the_page_shows_what_the_saved_answers_say():
    assert DATA == json.loads(json.dumps(M.build()))


def test_every_count_stands_in_a_readme():
    text = " ".join((ROOT / f).read_text(encoding="utf-8") for f in ("README.md", "DETAILS.md", "track1/dispatch/README.md", "track2/README.md", "track3/README.md", "track4/README.md", "suite/README.md", "suite/whole/LOG.md",
                                                                      "suite/scenarios/RESULTS.md"))
    numbers = set(re.findall(r"\d[\d,]*(?:\.\d+)?", text.replace(",", "")))
    for _, name, n, alone, g2b, _, _ in M.RIGHT + M.HARM:
        for k in (n, alone, g2b):
            assert str(k) in numbers or f"{100 * k / n:.1f}" in numbers or f"{100 * k / n:.0f}" in numbers, (name, k)
    for _, name, n, g2b, _, _ in M.ONLY:
        assert {str(n), str(g2b)} <= numbers, name


def test_every_count_is_possible_and_its_command_exists():
    for r in DATA["right"] + DATA["harm"] + DATA["only"]:
        assert 0 <= r["g2b"] <= r["n"] and 0 <= r.get("alone", 0) <= r["n"]
        assert (ROOT / r["run"].split()[1]).exists(), r["run"]


def test_each_truck_has_its_papers_and_one_outcome():
    assert len({t["id"] for t in DATA["trucks"]}) == len(DATA["trucks"]) == 291
    for t in DATA["trucks"]:
        assert t["expected"] in ("GO", "HOLD", "PERSON") and t["pages"]
        assert all((ROOT / "track1" / "dispatch" / t["set"] / p).exists() for p in t["pages"])


def test_counting():
    rows = [{"expected": e, "g2b": g} for e, g in (("GO", "GO"), ("GO", "HOLD"), ("HOLD", "GO"), ("HOLD", "PERSON"), ("PERSON", "PERSON"), ("GO", None))]
    assert P.count(rows, "g2b") == {"n": 5, "right": 2, "let_go": 1, "bad": 3, "stopped": 1, "good": 2}


def test_only_the_papers_of_these_trucks_are_sent(monkeypatch):
    monkeypatch.setenv("SUITE_LOGIN", "off")
    from fastapi import HTTPException

    from suite.modules import ui

    assert Path(ui.simulated_page("pack_01", 1).path).name.startswith("pack_01")
    for case, page in (("pack_01", 0), ("pack_01", 9), ("../pack_01", 1), ("nobody", 1)):
        try:
            ui.simulated_page(case, page)
        except HTTPException as exc:
            assert exc.status_code == 404
        else:
            raise AssertionError((case, page))


CASES = json.loads((ROOT / "suite" / "static" / "cases.json").read_text(encoding="utf-8"))


def test_every_case_is_shown_also_the_mistakes():
    """The lists of single cases give the same counts as the tables; nothing was left out."""
    n = lambda track, state: sum(c["state"] == state for c in CASES[track])  # noqa: E731
    row = lambda rows, name: next(r for r in rows if r[1] == name)  # noqa: E731
    _, _, k, right, *_ = row(M.ONLY, "Hard questions to documents, newest set")
    assert (len(CASES["track-2"]), n("track-2", "right"), n("track-2", "wrong"), n("track-2", "none")) == (k, right, 1, 11)
    good, harm, hindi = row(M.RIGHT, "Correct invoices approved without a person"), row(M.HARM, "Wrong or damaged invoices approved"), row(M.HARM, "The same, the 60 newest Hindi bills")
    three = CASES["track-3"]
    assert len(three) == good[2] + harm[2] and n("track-3", "wrong") == harm[4] and n("track-3", "stopped") == good[2] - good[4]
    assert sum(c["alone"] == "APPROVE" != c["expected"] for c in three) == harm[3] and sum(c["alone"] == c["expected"] == "APPROVE" for c in three) == good[3]
    assert len(CASES["track-4"]) == hindi[2] and n("track-4", "wrong") == hindi[4] and sum(c["alone"] > 0 for c in CASES["track-4"]) == hindi[3]


def test_the_results_are_open_and_nothing_else(monkeypatch):
    monkeypatch.delenv("SUITE_LOGIN", raising=False)
    from fastapi.testclient import TestClient

    from suite.modules import ui

    monkeypatch.setattr(ui.accounts, "who", lambda key: None)
    c = TestClient(ui.app)
    for track, cases in CASES.items():
        case = next(c for c in reversed(cases) if c["pages"])  # a question without an answer in the documents has no page
        assert c.get(f"/api/evidence/{track}/{case['id'].replace('/', ':')}/1").headers["content-type"] == "image/jpeg"
    assert c.get("/api/simulations/pack_01/1").status_code == 200
    for bad in ("/api/evidence/track-3/nobody/1", "/api/evidence/track-9/x/1", f"/api/evidence/track-2/{CASES['track-2'][0]['id']}/9"):
        assert c.get(bad).status_code == 404
    for closed in ("/api/samples", "/api/trucks/v1/records", "/api/payments/v1/records", "/api/evidence", "/api/health"):
        assert c.get(closed).status_code == 401, closed
    assert c.post("/api/evidence/track-2/x/1", headers={"x-suite": "1"}).status_code == 401

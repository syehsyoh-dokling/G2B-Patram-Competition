"""The submitted workflow inside the application: the same decisions as the Playground's arithmetic, and what the extra steps may and may not do. No model."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "track1" / "dispatch"))
import any_layout as gate  # noqa: E402

FIELDS = {f"{b['id']}.{f['key']}": f for b in gate.BLOCKS for f in b["fields"]}


def test_the_decision_is_the_one_of_the_playground():
    got = gate.saved(("layouts2", "layouts", "pack"))
    assert len(got) == 105
    assert [i for i, (_, a, b) in got.items() if a["outcome"] != b["outcome"]] == []


def clean_truck() -> dict:
    """12 looks at a truck whose papers agree; the saved answers of a truck that may leave."""
    raw = {}
    for r in map(json.loads, (ROOT / "track1/dispatch/results/workflow6/reads_layouts2.jsonl").read_text(encoding="utf-8").splitlines()):
        if r["case_id"] == "layouts2_02":
            raw[r["block"]] = r["raw"]
    return gate.look_values(raw)


def without(looks: dict, cell: str, altered: bool = False) -> dict:
    n, key = int(cell[1]), cell[3:]
    out = {k: v if k.startswith("printed") else None if k.split(".")[1].startswith(key) and (int(k[1:].split(".")[0]) - 1) % 3 + 1 == n else v for k, v in looks.items()}
    return {**out, f"e{n + 3}.altered": altered}


def say(label, value):
    return json.dumps({"label": label, "value": value})


def decided(looks: dict, *answers) -> str:
    """The boxes are asked for twice; every other single question finds nothing."""
    return gate.decide(looks, lambda paper, key, n: answers[min(n, len(answers)) - 1] if key.startswith("box:") else "null")[1]["outcome"]


@pytest.mark.parametrize("cell, name, usual, other", [("e2.vehicle_number", "Conveyance No.", "Vehicle No.", "Trans. Doc. No."), ("e3.dispatch_date", "Pick-up Date", "Booking Date", "Expected delivery"),
                                                       ("e3.invoice_number", "Against Bill No.", "Party Bill No.", "L.R. No.")])
def test_a_box_with_another_name(cell, name, usual, other):
    looks = clean_truck()
    assert decided(looks) == "GO"
    two = gate.condense(looks)
    right = f"{two[cell]:%d/%m/%Y}" if cell.endswith("date") else two[cell]
    gone = without(looks, cell)
    assert decided(gone, "null") == "PERSON"
    assert decided(gone, say(name, right)) == "GO"
    assert decided(gone, say(usual, right)) == "PERSON"  # the looks would have found it there, so it is covered or struck out
    assert decided(gone, say(other, right)) == "PERSON"  # a box that holds something else
    assert decided(gone, say(name, right), "null") == "PERSON"  # both answers must be the same
    assert decided(without(looks, cell, altered=True), say(name, right)) == "PERSON"
    wrong = "31/12/2027" if cell.endswith("date") else "MH01ZZ0001" if cell.endswith("vehicle_number") else "SYN/1"
    assert decided(gone, say(name, wrong)) != "GO"  # what was found is judged by the same rules
    assert decided(gone, say(name, "unclear")) == "PERSON"


def test_the_words_of_the_questions():
    assert "vehicle" in gate.ask_for("e2", "vehicle_number") and "lorry" in gate.ask_for("e2", "box:vehicle_number") and '"label"' in gate.ask_for("e3", "box:dispatch_date")


def with_copy(looks: dict, paper: str, rows: list) -> str:
    """Patram copies the page; every other question finds nothing."""
    return gate.decide(looks, lambda b, key, n: json.dumps(rows) if key == "copy" and b == paper else "null")[1]["outcome"]


def test_the_copy_of_a_page():
    looks = clean_truck()
    number, day = gate.condense(looks)["e2.invoice_number"], gate.condense(looks)["e2.invoice_date"]
    gone = without(looks, "e2.invoice_number")
    assert with_copy(gone, "e2", [["Supply paper", number]]) == "GO"  # another paper shows this number for certain, and it stands here too
    assert with_copy(gone, "e2", [["Supply paper", number + "9"]]) == "PERSON"  # another number accuses nobody
    assert with_copy(gone, "e2", [["Invoice No.", number]]) == "PERSON"  # its usual box: the looks would have found it there
    assert with_copy(gone, "e2", [["Supply paper", None]]) == "PERSON"  # covered
    assert with_copy(without(looks, "e2.invoice_number", altered=True), "e2", [["Supply paper", number]]) == "PERSON"
    gone = without(looks, "e2.invoice_date")
    made = gate.condense(looks)["e2.generated_date"]
    want = "PERSON" if made == day else "GO"  # the day of the bill itself does not stand in for a covered day of the invoice
    assert with_copy(gone, "e2", [["Its date", f"{day:%d/%m/%Y}"]]) == want
    assert gate.room("copy") > gate.room("vehicle_number")

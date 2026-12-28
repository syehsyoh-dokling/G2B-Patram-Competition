"""Save the answers of a hosted run that was stopped, so that the next run asks Patram only for the rest.

  python suite/scenarios/keep.py <data folder of the run>
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def keep(folder: Path) -> int:
    return add(HERE / "answers.jsonl", folder / "patram" / "answers.jsonl") + add(HERE / "library_answers.jsonl", folder / "library" / "answers.jsonl")


def add(demo: Path, new: Path) -> int:
    known = HERE.parent / "demo_answers.jsonl" if demo.name == "answers.jsonl" else HERE.parent / "samples" / "archive" / "answers.jsonl"
    have = {json.loads(x)["key"] for f in (demo, known) if f.exists() for x in f.read_text(encoding="utf-8").splitlines()}
    more = {json.loads(x)["key"]: x for x in new.read_text(encoding="utf-8").splitlines() if x.endswith("}")} if new.exists() else {}
    more = [x for k, x in more.items() if k not in have]
    with open(demo, "a", encoding="utf-8", newline="\n") as fh:
        fh.writelines(x + "\n" for x in more)
    return len(more)


if __name__ == "__main__":
    print(keep(Path(sys.argv[1])), "answers saved")

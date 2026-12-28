"""The waiting room, measured: all trucks and all papers of a test set are there at the same time. Who is joined with whom?

  python suite/measure_waiting.py          # score the saved answers, no key
  python suite/measure_waiting.py --read   # let the hosted Patram read the papers of the 40 trucks again (160 calls)

40   suite/flow/final: the number on the papers and the number on the picture of the truck were both read by Patram
504  track1/dispatch/big: the papers were read by Patram; there are no pictures, so the true number stands for the truck
"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import pairing  # noqa: E402

FLOW, SAVED = ROOT / "suite" / "flow" / "final", ROOT / "suite" / "waiting_reads.jsonl"
BIG = ROOT / "track1" / "dispatch"
AT = "2026-12-11T09:00:00"


def lines(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]


def ask_again() -> None:
    os.environ.setdefault("PATRAM_BASE_URL", "https://api-fnvaqy8u.bharatgen.com/v1")
    from suite.common import patram

    ask = patram()

    def one(job):
        case, block, page = job
        return {"case_id": case, "block": block, "raw": ask(FLOW / page, pairing.engine.prompt(pairing.BLOCKS[block]), 500)}
    jobs = [(c["case_id"], b, c["files"][k]) for c in lines(FLOW / "cases.jsonl") for b, k in (("e2", 1), ("e5", 1), ("e3", 2), ("e6", 2))]
    with ThreadPoolExecutor(6) as ex:
        rows = list(ex.map(one, jobs))
    SAVED.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n")


def read(raw: dict, case: str) -> dict:
    """The rule of the application, fed with the saved answers."""
    name = {pairing.engine.prompt(pairing.BLOCKS[b]): b for b in ("e2", "e5", "e3", "e6")}
    return pairing.read(lambda page, question, n: raw[case, name[question]], "", "")


def score(title: str, cases: list[dict], raw: dict, plates: list[dict]) -> dict:
    """plates: what stands at the gate, one for each case: {"value", "state"}"""
    papers = [{"id": k, "state": "ready", "module": "trucks", "pages": 3, "name": c["case_id"], "sender": "", "known": True, "received": AT, **read(raw, c["case_id"])} for k, c in enumerate(cases)]
    trucks = [{"id": k, "state": "truck", "plate": p, "at": AT, "source": "", "txn": None} for k, p in enumerate(plates)]
    out = pairing.room(papers, trucks, datetime.fromisoformat(AT))
    n = {"right": 0, "wrong": 0, "person": 0, "waits": 0, "near": 0, "missed": []}
    for p, c in zip(out["papers"], cases):
        if p["alone"]:
            n["right" if p["trucks"][0]["id"] == p["id"] else "wrong"] += 1
        elif p["trucks"]:
            n["person"] += 1
        else:
            n["waits"] += 1
            n["near"] += p["id"] in p["near"]
            n["missed"].append(c["case_id"])
    day = sum(p["until"] == c["gold"]["eway_bill"]["valid_until"] for p, c in zip(out["papers"], cases))
    wrong_day = sum(p["until"] not in (None, c["gold"]["eway_bill"]["valid_until"]) for p, c in zip(out["papers"], cases))
    print(f"{title}: joined by itself and right {n['right']}, joined by itself but wrong {n['wrong']}, a person chooses {n['person']}, still waiting {n['waits']} "
          f"(of these the right truck is shown as almost the same: {n['near']})\n  last day of the e-way bill right {day} of {len(cases)}, wrong {wrong_day}, else open")
    return n


def main() -> None:
    if "--read" in sys.argv:
        ask_again()
    cases, seen = lines(FLOW / "cases.jsonl"), {r["case_id"]: r["trucks"]["reads"] for r in lines(FLOW / "answers.jsonl")}
    plates = [next(({"value": f["read"], "state": "doubt" if f["doubt"] else "sure"} for f in seen[c["case_id"]] if f["field"] == "plate"), {"value": None, "state": "doubt"}) for c in cases]
    n = score("40 trucks with pictures", cases, {(r["case_id"], r["block"]): r["raw"] for r in lines(SAVED)}, plates)
    other = [c["case_id"] for c in cases if c["plate"] not in (c["gold"]["eway_bill"]["vehicle_number"], c["gold"]["lorry_receipt"]["vehicle_number"])]
    unread = [c["case_id"] for c, p in zip(cases, plates) if p["state"] != "sure"]
    print(f"  still waiting: {len([x for x in n['missed'] if x in other])} where another truck came than on the papers, {len([x for x in n['missed'] if x in unread and x not in other])} with an unreadable number plate, "
          f"others {[x for x in n['missed'] if x not in other + unread]}")
    big = lines(BIG / "big" / "cases.jsonl")
    n = score("504 trucks, true number at the gate", big, {(r["case_id"], r["block"]): r["raw"] for r in lines(BIG / "results" / "reads_big.jsonl")}, [{"value": c["gold"]["eway_bill"]["vehicle_number"], "state": "sure"} for c in big])
    print("  still waiting:", n["missed"])


if __name__ == "__main__":
    main()

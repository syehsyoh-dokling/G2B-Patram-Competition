"""How well does the gate camera work? 28 drawn films: 16 with trucks (18 trucks), 12 without a truck.

  python suite/make_cctv.py --test FILMS            draw the films (some minutes; --part K 4 for four at the same time)
  python suite/measure_cctv.py FILMS                engine + Patram (hosted key or PATRAM_BASE_URL); writes suite/cctv_results.jsonl
  python suite/measure_cctv.py                      count the saved results again: no films, no key
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "suite" / "cctv_results.jsonl"


def measure(folder: Path) -> list[dict]:
    import cv2

    from suite import cctv, placement
    from suite import plate as gate
    from suite.common import patram

    os.environ.setdefault("PATRAM_BASE_URL", placement.HOSTED)
    ask = patram()
    gold = sorted((g for f in folder.glob("gold_*.json") for g in json.loads(f.read_text(encoding="utf-8"))), key=lambda g: g["file"])

    def one(g: dict) -> dict:
        shots = []
        for s in cctv.look_through(str(folder / g["file"])):
            x0, y0, x1, y1 = s.box
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "truck.png"
                cv2.imencode(".png", s.frame[y0:y1, x0:x1])[1].tofile(p)
                kind = cctv.kind_of(ask(p, cctv.QUESTION, 12))
                shots.append({"at": round(s.at, 1), "why": s.why, "kind": kind, "plate": gate.read(ask, p, Path(tmp)) if kind == "TRUCK" else None})
        return {**g, "shots": shots}

    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(one, gold))


def main() -> None:
    if len(sys.argv) > 1:
        got = measure(Path(sys.argv[1]))
        OUT.write_text("".join(json.dumps(r) + "\n" for r in got), encoding="utf-8", newline="\n")
    got = [json.loads(x) for x in OUT.read_text(encoding="utf-8").splitlines()]
    with_, none = [r for r in got if r["plates"]], [r for r in got if not r["plates"]]
    real, seen, sure, wrong = sum(len(r["plates"]) for r in with_), 0, 0, 0
    for r in with_:
        trucks = [s for s in r["shots"] if s["kind"] == "TRUCK"]
        seen += min(len(trucks), len(r["plates"]))
        for s, p in zip(trucks, r["plates"]):
            sure += s["plate"]["state"] == "sure" and s["plate"]["value"] == p
            wrong += s["plate"]["state"] == "sure" and s["plate"]["value"] != p
        if len(trucks) != len(r["plates"]) or any(s["plate"]["value"] != p or s["plate"]["state"] != "sure" for s, p in zip(trucks, r["plates"])):
            print(f"  {r['file']} ({r['what']}, {r['view']}): wanted {r['plates']}, got {[(s['kind'], s['plate'] and (s['plate']['state'], s['plate']['value'])) for s in r['shots']]}")
    false = [r["file"] for r in none if any(s["kind"] == "TRUCK" for s in r["shots"])]
    print(f"trucks photographed and recognised: {seen}/{real}")
    print(f"number read for sure and right: {sure}/{real}; for sure but wrong: {wrong}; the rest goes to a person")
    print(f"films without a truck in which a truck was reported: {len(false)}/{len(none)} {false or ''}")


if __name__ == "__main__":
    main()

"""Questions in five Indian languages to the archive that whole_test.py left behind: three sets.

  python suite/languages_test.py --go <data folder of whole_test>   # copies the folder, starts the application on the copy with the hosted Patram and asks once
  python suite/languages_test.py                                    # scores the saved answers; no key

seen   12 questions of the first try; suite/words.py (a word list and the names of the companies) was written with them
new    22 questions, written before words.py was first used. After them the total, packages, vehicle and last valid day of one invoice come out of what the gate has
       checked (words.one_value), and are not searched any more
third  20 questions, written and frozen before the first of them was asked (FROZEN_languages3.txt): only these say how good it is now
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT, PORT = ROOT / "suite" / "whole", 8560
SETS = {"third": "questions_languages3.json", "new": "questions_languages2.json", "seen": "questions_languages.json"}
SAVE = OUT / "answers_languages2.jsonl"
sys.path[:0] = [str(ROOT), str(ROOT / "suite" / "scenarios")]


def load(name: str) -> list[dict]:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def asked() -> list[dict]:
    """Every question with its right answer; the values of a truck come from the drawn papers."""
    gold = {int(c["case_id"][1:]): c["gold"] for c in map(json.loads, (OUT / "cases.jsonl").read_text(encoding="utf-8").splitlines())}
    out = [{**q, "set": s} for s, name in SETS.items() for q in load(name)]
    for q in out:
        if "case" in q:
            g = gold[q["case"]]
            q["must"] = {"packages": str(g["invoice"]["packages"]), "total": f"{g['invoice']['grand_total']:.2f}", "vehicle": g["lorry_receipt"]["vehicle_number"]}[q["field"]]
    return out


def right(q: dict, r: dict) -> bool:
    if q["must"] is None:
        return r["answer"] is None
    flat = lambda s: re.sub(r"[\s,]", "", str(s or "")).upper()  # noqa: E731
    want = flat(q["must"])
    return any(flat(n) == want or re.fullmatch(r"[\d.]+", want) and re.fullmatch(r"[\d.]+", flat(n)) and abs(float(flat(n)) - float(want)) < 0.005
               for n in re.findall(r"\d[\d,]*(?:\.\d+)?|[A-Z]{2} ?\d{2} ?[A-Z]{1,3} ?\d{4}", str(r["answer"] or "")))


def go(data: Path, per_minute: int) -> None:
    from play import App

    have = {json.loads(x)["q"] for x in SAVE.read_text(encoding="utf-8").splitlines()} if SAVE.exists() else set()
    folder = Path(tempfile.mkdtemp(prefix="g2b_languages_")) / "data"
    shutil.copytree(data, folder)
    p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted", "--no-login", "--data", str(folder), "--port", str(PORT), "--per-minute", str(per_minute)], cwd=ROOT, stdout=subprocess.DEVNULL)
    app = App(f"http://127.0.0.1:{PORT}")
    try:
        for _ in range(120):
            try:
                app.get("/api/library/v1/documents")
                break
            except Exception:  # noqa: BLE001
                time.sleep(1)
        with open(SAVE, "a", encoding="utf-8", newline="\n") as fh:
            for q in asked():
                if q["q"] in have:
                    continue
                r = app.post("/api/library/v1/records", ok=(404,), json={"question": q["q"]})
                x = r.get("result") or {"answer": None, "sources": []}
                row = {"q": q["q"], "set": q["set"], "outcome": r.get("outcome", "NOT FOUND"), "answer": x["answer"], "sources": [f"{s.get('file') or s.get('title')}, page {s['page']}" for s in x["sources"]]}
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                print(q["set"], q["kind"], "right" if right(q, row) else "NOT RIGHT", row["answer"], "|", q["must"], flush=True)
    finally:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True) if sys.platform == "win32" else p.terminate()


def score() -> dict:
    got = {r["q"]: r for r in map(json.loads, SAVE.read_text(encoding="utf-8").splitlines())}
    out = {}
    for s in SETS:
        rows = [(q, got[q["q"]]) for q in asked() if q["set"] == s and q["q"] in got]
        ok = sum(right(q, r) for q, r in rows)
        shown = [(q, r) for q, r in rows if r["answer"] is not None and not right(q, r)]
        out[s] = {"n": len(rows), "right": ok, "wrong_shown": len(shown)}
        print(f"{s:5} {ok} of {len(rows)} right, {len(shown)} wrong answers shown")
        for q, r in rows:
            if not right(q, r):
                print("   ", q["kind"], q["q"], "->", r["answer"], "| right:", q["must"])
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--go", type=Path)
    ap.add_argument("--per-minute", type=int, default=90)
    a = ap.parse_args()
    if a.go:
        go(a.go, a.per_minute)
    score()

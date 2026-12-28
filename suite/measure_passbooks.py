"""How well does Patram read the bank details on invented passbooks and cheques? Scores the same prompts and rules the application uses.

  python suite/measure_passbooks.py                 # from the saved answers in suite/<set>/answers.json
  python suite/measure_passbooks.py --ask           # asks the hosted Patram again (60 calls; the pictures are invented)
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import payable  # noqa: E402



def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ask", action="store_true")
    ap.add_argument("--set", default="passbooks_check", choices=["passbooks", "passbooks_check"], help="passbooks: used to choose the way of reading; passbooks_check: the test")
    a = ap.parse_args()
    HERE = ROOT / "suite" / a.set
    truth, saved = json.loads((HERE / "truth.json").read_text(encoding="utf-8")), HERE / "answers.json"
    if a.ask:
        from patram_orch.reader import PatramOpenAI

        r = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto")
        with ThreadPoolExecutor(6) as ex, tempfile.TemporaryDirectory() as tmp:
            look = lambda f, k: r._chat(str(payable.larger(HERE / f, Path(tmp) / f) if k else HERE / f), payable.PROOF_PROMPTS[k], False, 200)  # noqa: E731
            jobs = {t["file"]: [ex.submit(look, t["file"], k) for k in (0, 1)] for t in truth}
            answers = {f: [j.result() for j in two] for f, two in jobs.items()}
        saved.write_text(json.dumps(answers, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    answers = json.loads(saved.read_text(encoding="utf-8"))
    count, rows, alone = Counter(), [], 0
    for t in truth:
        got = payable.bank(answers[t["file"]])
        right = got["account"] == t["account_number"] and got["ifsc"] == t["ifsc"]
        kind = "asked a person" if got["state"] != "sure" else "right" if right and t["readable"] else "WRONG"
        first = payable.bank([answers[t["file"]][0]] * 2)
        alone += first["state"] == "sure" and (first["account"], first["ifsc"]) != (t["account_number"], t["ifsc"])
        count[kind] += 1
        count["name right"] += kind == "right" and payable.plain(got["holder"]) == payable.plain(t["account_holder"])
        rows.append((t["file"], kind, "" if kind == "right" else f"read {got['account']} {got['ifsc']}, printed {t['account_number']} {t['ifsc']}" + ("" if t["readable"] else " (digits hidden)")))
    for r in rows:
        if r[1] != "right":
            print(*r, sep="  ")
    print(f"{len(truth)} pictures: {count['right']} right, {count['asked a person']} to a person, {count['WRONG']} wrong but taken as sure; name right on {count['name right']}; "
          f"one look alone would take {alone} wrong")


if __name__ == "__main__":
    main()

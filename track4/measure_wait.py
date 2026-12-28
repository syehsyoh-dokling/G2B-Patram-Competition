"""How long does a person wait for one bill? The same questions one after the other, and at the same time (bills.ahead). Hosted Patram, no saved answers.

  python track4/measure_wait.py            about two minutes, about 100 calls

Every bill is read in both ways, in changing order, so that a busy minute of the server does not favour one of them.
The API is shared by all teams and the network counts too: these are waiting times of the application, not the speed of a GPU.
"""
from __future__ import annotations

import json
import statistics
import time
from datetime import date, datetime
from pathlib import Path

import bills as B
import readers

HERE = Path(__file__).resolve().parent
PAGES = [f"demo/bills/bill_{k:02d}.{'png' if k in (2, 4) else 'jpg'}" for k in range(1, 7)] + [f"hindi/pages/hi_{k:03d}.jpg" for k in (1, 2, 5, 6)]


def once(path: Path, parallel: bool) -> dict:
    ask = readers.Live(READ, None).page(path)
    t = time.time()
    use = B.ahead(ask) if parallel else ask
    B.check_lines(use, B.read_bill(use, date(2026, 12, 18)))
    return {"wait": round(time.time() - t, 2), "sum": round(sum(ask.sec.values()), 2), "questions": len(ask.sec)}


READ = readers.E.openai_reader(readers.HOSTED)
if __name__ == "__main__":
    out = []
    for k, p in enumerate(PAGES):
        r = {"page": p}
        for parallel in ((False, True) if k % 2 else (True, False)):
            r["together" if parallel else "one by one"] = once(HERE / p, parallel)
        out.append(r)
        print(p, r["one by one"], r["together"], flush=True)
    med = {w: {m: round(statistics.median(r[w][m] for r in out), 2) for m in ("wait", "sum", "questions")} | {"longest": max(r[w]["wait"] for r in out)} for w in ("one by one", "together")}
    (HERE / "results" / "wait_hosted.json").write_text(json.dumps({"when": datetime.now().isoformat(timespec="minutes"), "median": med, "pages": out}, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(med, indent=1))

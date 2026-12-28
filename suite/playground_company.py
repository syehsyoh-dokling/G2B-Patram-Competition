"""Puts the 291 trucks of the Playground into G2B as purchases that can be opened one by one. Every truck is sent through the address of the application, as a person would do it.

  python suite/run.py --mode hosted --no-login --data suite/data/playground --port 8300 --per-minute 75     # needs a key; leave it running
  python suite/playground_company.py --port 8300                                                            # can be stopped and started again; about 55 minutes

The title of a purchase says what must happen to the truck, as it was written down before anything was read. G2B is not told: titles stay in the table of transactions, which Patram never sees.
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "suite"), str(ROOT / "suite" / "scenarios")]
import playground_test as trucks  # noqa: E402
from play import App  # noqa: E402

MUST = {"GO": "may leave", "HOLD": "must be held", "PERSON": "a person must look"}
SAY = {"GO": ("ok", "Go-ahead given: the truck may drive"), "HOLD": ("stop", "On hold"), "PERSON": ("person", "Needs a person")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8300)
    ap.add_argument("--leave", nargs="*", default=["pack_01", "pack_06", "pack_12"], help="trucks to leave out, to send by hand on the page")
    a = ap.parse_args()
    app = App(f"http://127.0.0.1:{a.port}")
    have = {t["links"][0]["title"].split(":")[0] if "title" in t["links"][0] else t["title"].split(":")[0] for t in app.get("/api/transactions/v1/transactions") if t["links"]}
    todo = [(s, e) for s in reversed(trucks.SETS) for e in trucks.rows(trucks.D / s / "expected.csv") if e["case_id"] not in have and e["case_id"] not in a.leave]
    print(len(have), "there,", len(todo), "to send,", " ".join(a.leave), "left for the page", flush=True)

    def one(job: tuple) -> tuple:
        s, e = job
        i = e["case_id"]
        r = app.post("/api/trucks/v1/records", files=[("files", (f"{i}.pdf", (trucks.D / s / "pdf" / f"{i}.pdf").read_bytes(), "application/pdf"))], data={"arrived": "ahead"}, ok=(422,))
        if "refused" in r:
            return i, e["expected"], "REFUSED", r["why"]
        app.txn("trucks", r["id"], f"{i}: {e['what'].replace('_', ' ')}, {MUST[e['expected']]}")
        r = app.wait(f"/api/trucks/v1/records/{r['id']}", lambda x: x["state"] in ("ready", "failed"), 1800)
        app.status("trucks", r["id"], *(SAY[r["outcome"]] if r["state"] == "ready" else ("failed", r["error"] or "")))
        return i, e["expected"], r["outcome"], ""

    right = n = 0
    with ThreadPoolExecutor(6) as ex:
        for i, must, got, why in ex.map(one, todo):
            n, right = n + 1, right + (must == got)
            print(time.strftime("%H:%M"), i, must, got, why, "" if must == got else "<<<", f"{right}/{n}", flush=True)


if __name__ == "__main__":
    main()

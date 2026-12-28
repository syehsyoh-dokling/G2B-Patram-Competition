"""The whole way of a note: drawn papers of five trucks come in through a folder, are checked, and are compared with the reports from outside.

  python suite/news_flow.py --draw FOLDER    draws the papers, one PDF for each truck
  python suite/news_flow.py --run FOLDER     starts the application with new data and the hosted Patram, connects FOLDER (for example one of Google Drive for desktop),
                                             reads the two reports in news_cases/sources.json, and saves what happened to news_cases/flow.json

Three trucks carry a number that a report or a ruling names. One differs from such a number in the last digit, and one is named nowhere: these two must get no note.
The papers are invented; only the three numbers are printed in the public reports.
"""
from __future__ import annotations

import copy
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track1" / "dispatch"), str(ROOT)]
from suite.make_trip import CASE, DAY  # noqa: E402

PORT, OUT = 8320, ROOT / "suite" / "news_cases" / "flow.json"
TRUCKS = [("AS01KC9625", "TWO TRUCKS"), ("HR58E3030", "WRONG PLATE"), ("HR58C4623", "WRONG PAPER"), ("AS01KC9628", None), ("MH19CB4071", None)]  # expected, written before the first run


def draw(folder: Path) -> None:
    import make_cases as m

    folder.mkdir(parents=True, exist_ok=True)
    for k, (number, _) in enumerate(TRUCKS, 1):
        c, rng = copy.deepcopy(CASE), random.Random(100 + k)
        invoice, bill, receipt = f"SYN/26-27/{4100 + k}", f"41882730{5200 + k}", f"LR-{42000 + k}"
        for p in ("invoice", "eway_bill", "lorry_receipt"):
            c[p]["invoice_number"] = invoice
        c["eway_bill"]["bill_number"] = c["lorry_receipt"]["bill_number"] = bill
        c["lorry_receipt"]["receipt_number"] = receipt
        c["eway_bill"]["vehicle_number"] = c["lorry_receipt"]["vehicle_number"] = number
        pages = [m.draw_invoice(c, rng).img, m.draw_bill(c, rng).img, m.draw_receipt(c, rng, False).img]
        pages[0].save(folder / f"truck_{k}.pdf", save_all=True, append_images=pages[1:], resolution=150, quality=88)
    print(len(TRUCKS), "trucks drawn")


def run(folder: Path) -> None:
    import socket
    if socket.socket().connect_ex(("127.0.0.1", PORT)) == 0:
        sys.exit(f"Port {PORT} is in use")
    base, sources = f"http://127.0.0.1:{PORT}", json.loads((OUT.parent / "sources.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data:
        p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted", "--no-login", "--day", DAY, "--data", data, "--port", str(PORT)], cwd=ROOT, env=dict(os.environ))
        try:
            c = httpx.Client(base_url=base, headers={"x-suite": "1"}, timeout=300)

            def until(path: str, ok, seconds: int = 420):
                end = time.time() + seconds
                while True:
                    try:
                        got = c.get(path).raise_for_status().json()
                        if ok(got):
                            return got
                    except httpx.HTTPError:
                        got = "no answer"
                    if time.time() > end:
                        raise TimeoutError(f"{path}: {str(got)[:600]}")
                    time.sleep(1)

            until("/api/health", lambda h: all(m["ok"] for m in h["modules"].values()), 90)
            c.post("/api/company", json={"name": "Tapti Wholesale"}).raise_for_status()
            for s in sources:
                r = c.post("/api/library/v1/news", json={"url": s["url"]})
                print("report", r.status_code, [(n["printed"], n["kind"]) for n in r.json().get("numbers", [])] or r.text, flush=True)
            c.post("/api/inbox/v1/sources", json={"kind": "folder", "address": str(folder), "minutes": 1}).raise_for_status()
            items = until("/api/inbox/v1/items", lambda x: sum(i["state"] in ("ready", "unclear", "started") for i in x) >= len(TRUCKS))
            print("papers from the folder", [(i["state"], i["vehicles"]) for i in items], flush=True)
            txn = {}
            for i in items:
                txn[c.post(f"/api/start/{i['id']}", json={"ahead": True}).raise_for_status().json()["txn_id"]] = i["vehicles"]
            gate = until("/api/trucks/v1/gate", lambda x: len(x) >= len(TRUCKS))
            time.sleep(12)  # the application looks for reports every few seconds; wait also for a note that must not come
            wanted = sum(k is not None for _, k in TRUCKS)
            notes = until("/api/library/v1/news/notes", lambda x: len(x) >= wanted, 120)
            time.sleep(8)
            notes = c.get("/api/library/v1/news/notes").json()
            out = []
            for number, kind in TRUCKS:
                g = next((g for g in gate if number in g["vehicles"]), None)
                mine = [n for n in notes if n["number"] == number]
                out.append({"number": number, "expected": kind, "papers": g and g["outcome"], "notes": [{k: n[k] for k in ("kind", "site", "date", "url", "text", "by")} for n in mine],
                            "right": bool(g) and [n["kind"] for n in mine] == ([kind] if kind else []),
                            "diary": [e["text"] for n in mine for e in c.get(f"/api/transactions/v1/transactions/{n['txn']}/events").json() if e["kind"] == "news"]})
                print(json.dumps(out[-1], ensure_ascii=False), flush=True)
            first = notes[-1]
            r1, r2 = (c.post(f"/api/library/v1/news/notes/{first['id']}/looked", json={"remark": "Chassis number compared with the registration certificate: the same."}).status_code for _ in range(2))
            print("a person looked", r1, "and a second time", r2)
            OUT.write_text(json.dumps({"day": time.strftime("%Y-%m-%d"), "way": "Google Drive for desktop" if folder.drive.upper() == "G:" else "folder", "trucks": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
            print(sum(x["right"] for x in out), "of", len(out), "trucks as expected")
        finally:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
            else:
                p.terminate()
                p.wait(20)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("--draw", "--run"):
        sys.exit(__doc__)
    (draw if sys.argv[1] == "--draw" else run)(Path(sys.argv[2]))

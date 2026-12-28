"""The three purchases of whole_test.py that waited at the books, after the repair of "maybe entered twice" (two_deliveries in modules/ui.py).

  python suite/whole_after.py --go <data folder of whole_test>   # a copy of the folder, hosted Patram, the local test bank; no real money
  python suite/whole_after.py                                    # the saved result

W14 and W18 are in order and must be paid. W37 has another bank account and must not be paid: before the repair the books held it, now Pay has to see it.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "suite" / "scenarios"), str(ROOT / "suite"), str(ROOT)]
OUT, PORT = ROOT / "suite" / "whole", 8580
WANT = {"W14": "paid", "W18": "paid", "W37": "stopped"}


def go(data: Path) -> None:
    from play import App

    folder = Path(tempfile.mkdtemp(prefix="g2b_after_")) / "data"
    shutil.copytree(data, folder)
    p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted", "--no-login", "--day", "2026-12-18", "--data", str(folder), "--port", str(PORT), "--per-minute", "30"], cwd=ROOT, stdout=subprocess.DEVNULL)
    app = App(f"http://127.0.0.1:{PORT}")
    try:
        for _ in range(120):
            try:
                if all(m["ok"] for m in app.get("/api/health")["modules"].values()):
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(1)
        rows = []
        for t in app.get("/api/transactions/v1/transactions"):
            case = t["title"][:3]
            if case not in WANT:
                continue
            i = next(x["record_id"] for x in t["links"] if x["module"] == "books")
            b = app.wait(f"/books/api/bills/{i}", lambda b: b["state"] == "done" or not b["duplicate"], 60)
            if b["state"] == "review" and not b["doubt"]:
                b = app.post(f"/books/api/bills/{i}/done", json={})
            v = b["values"]
            bill = {k: v[k] for k in ("supplier_name", "supplier_gstin", "invoice_number", "invoice_date")} | {"grand_total": float(v["grand_total"]), "accepted_on": "2026-12-16", "accepted_from": "arrival",
                                                                                                              "steps": {"trucks": "ok", "invoices": "ok", "books": "ok"}}
            r = app.post("/api/payments/v1/records", files=[("files", (f"{t['txn_id']}.jpg", app.http.get(f"/books/api/bills/{i}/image").content))], data={"bill": json.dumps(bill), "txn": t["txn_id"]})
            r = app.wait(f"/api/payments/v1/records/{r['id']}", lambda q: q["state"] not in ("new", "queued", "running", "approved", "sent", "paying"), 200)
            rows.append({"case": case, "want": WANT[case], "got": "paid" if r["state"] == "paid" else "stopped", "state": r["state"], "automatic": bool(r["auto"]), "why": r["result"]["why"], "need": bool(r["result"].get("need"))})
        (OUT / "after.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    finally:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True) if sys.platform == "win32" else p.terminate()


if __name__ == "__main__":
    if "--go" in sys.argv:
        go(Path(sys.argv[sys.argv.index("--go") + 1]))
    for x in json.loads((OUT / "after.json").read_text(encoding="utf-8")):
        print(x["case"], "as it should" if x["got"] == x["want"] else "NOT AS IT SHOULD", x["state"], "automatic" if x["automatic"] else "", *x["why"])

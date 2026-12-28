"""Save Patram's answers for the way of the samples through the application, from the truck to the payment. Runs the real modules against the hosted Patram.

  python suite/make_demo_notes.py     # a few calls; adds the new answers to suite/demo_answers.jsonl
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
TRUCKS, INVOICES, BOOKS, PAY = (f"http://127.0.0.1:{p}" for p in (8301, 8302, 8304, 8307))  # not the usual ports, so that it can run beside the application
DAY = "2026-12-18"  # the day of the demo


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data:
        p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted", "--only", "patram", "trucks", "invoices", "books", "payments",
                              "--day", DAY, "--data", data, "--port", "8300"], cwd=ROOT, env={**os.environ, "SUITE_SAMPLES": "1"})
        try:
            for url in (TRUCKS, INVOICES, BOOKS, PAY):
                for _ in range(120):
                    if p.poll() is not None:
                        raise SystemExit("the modules did not start; the message is above")
                    try:
                        httpx.get(url + "/health", timeout=1)
                        break
                    except httpx.HTTPError:
                        time.sleep(0.5)

            def run(url: str, name: str, data: bytes, **form) -> dict:
                r = httpx.post(url + "/v1/records", files={"files": (name, data)}, data=form, timeout=60).json()
                while r["state"] not in ("ready", "failed"):
                    time.sleep(1)
                    r = httpx.get(f"{url}/v1/records/{r['id']}", timeout=30).json()
                print(name, r["state"], r["result"] and (r["result"]["outcome"], r["result"]["note"]), flush=True)
                return r

            def pay(name: str, data: bytes, arrived: str | None, steps: dict) -> None:
                """The same calls as the page: the bill into the books, then its values and its picture to the payments."""
                i = httpx.post(BOOKS + "/api/bills", files={"files": (name, data)}, headers={"x-bills": "1"}, timeout=60).json()["ids"][0]
                b = {"state": "queued"}
                while b["state"] in ("queued", "reading"):
                    time.sleep(1)
                    b = httpx.get(f"{BOOKS}/api/bills/{i}", timeout=30).json()
                v = b["values"]
                print("books", name, b["state"], b["doubt"], b["itc"], flush=True)
                bill = {k: v[k] for k in ("supplier_name", "supplier_gstin", "invoice_number", "invoice_date")} | {"grand_total": v["grand_total"] and float(v["grand_total"])}
                bill |= {"accepted_on": arrived or v["invoice_date"], "accepted_from": "arrival" if arrived else "invoice", "steps": steps | {"books": "ok"}}
                r = run(PAY, "pay " + name, httpx.get(f"{BOOKS}/api/bills/{i}/image", timeout=30).content, bill=json.dumps(bill))
                if name != "invoice_4.jpg":
                    return

                def then(what: str, **kw) -> None:
                    httpx.post(f"{PAY}/v1/records/{r['id']}/{what}", timeout=60, **kw).raise_for_status()
                    x = {"state": "queued"}
                    while x["state"] not in ("ready", "failed"):
                        time.sleep(0.5)
                        x = httpx.get(f"{PAY}/v1/records/{r['id']}", timeout=30).json()
                    print("  then", what, x["state"], x["proof"], x["result"].get("proof"), x["result"]["note"], flush=True)

                for f in ("cheque_1.jpg", "passbook_1.jpg"):
                    then("proof", files={"files": (f, (samples / f).read_bytes())})
                then("account", json={"holder": "Konkan Supplies", "account": "990200117284821", "ifsc": "SYNB0004208", "size": "small", "how": "sample"})

            samples = ROOT / "suite" / "samples"
            index = json.loads((samples / "index.json").read_text(encoding="utf-8"))
            trucks = [run(TRUCKS, s["file"], (samples / s["file"]).read_bytes(), arrived=s["arrived"]) for s in index if s["module"] == "trucks"]
            for f in sorted(samples.glob("invoice_*.jpg")):
                r = run(INVOICES, f.name, f.read_bytes())
                if r["outcome"] == "APPROVE":
                    pay(f.name, httpx.get(f"{INVOICES}/v1/records/{r['id']}/pages/1", timeout=30).content, None, {"invoices": "ok"})
            for f in sorted(samples.glob("bill_*")):
                pay(f.name, f.read_bytes(), None, {})
            for r in trucks:
                if r["outcome"] == "GO":  # the page hands the invoice of this truck to the invoice module
                    x = run(INVOICES, "invoice of " + r["name"], httpx.get(f"{TRUCKS}/v1/records/{r['id']}/pages/1", timeout=30).content)
                    pay("bill of " + r["name"], httpx.get(f"{INVOICES}/v1/records/{x['id']}/pages/1", timeout=30).content, r["arrived"], {"trucks": "ok", "invoices": "ok"})
        finally:
            if sys.platform == "win32":  # the whole tree: run.py would start a stopped module again
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
            else:
                p.send_signal(signal.SIGINT)
                p.wait(20)
        new = Path(data) / "patram" / "answers.jsonl"
        demo = ROOT / "suite" / "demo_answers.jsonl"
        have = {json.loads(x)["key"] for x in demo.read_text(encoding="utf-8").splitlines()}
        rows = [x for x in new.read_text(encoding="utf-8").splitlines() if json.loads(x)["key"] not in have] if new.exists() else []
        with open(demo, "a", encoding="utf-8", newline="\n") as fh:
            fh.writelines(x + "\n" for x in rows)
        print(len(rows), "answers added")


if __name__ == "__main__":
    main()

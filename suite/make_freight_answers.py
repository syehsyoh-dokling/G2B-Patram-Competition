"""The way of the transport once through the real application with the hosted Patram; the answers are saved for the demo. Synthetic papers only.

  python suite/make_freight_answers.py     # about 40 calls; adds new answers to suite/demo_answers.jsonl

Trucks 1 to 5 and the sample trip arrive, the contract is read, the price is saved, one transport is paid in the local sandbox bank.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "suite" / "samples" / "archive" / "General" / "Freight" / "Transport contract Sagar Goods Carriers 2026.pdf"
RATE_CARD = ROOT / "suite" / "samples" / "outside" / "office" / "Purchasing" / "Transport" / "Rate card Narmada Roadlines 2026.pdf"


def walk(c: httpx.Client) -> None:
    def until(path: str, ok, tries: int = 600):
        for _ in range(tries):
            try:
                if ok(x := c.get(path).raise_for_status().json()):
                    return x
            except (httpx.HTTPError, ValueError, KeyError):
                pass
            time.sleep(0.5)
        raise TimeoutError(path)

    until("/api/health", lambda h: all(m["ok"] for m in h["modules"].values()))
    index = [s for s in json.loads((ROOT / "suite" / "samples" / "index.json").read_text(encoding="utf-8")) if s["module"] == "trucks"]
    trucks = [(s["file"], s["arrived"]) for s in index] + [("trip_papers.pdf", "2026-12-18")]
    for file, arrived in trucks:
        i = c.post("/api/trucks/v1/records", files={"files": (file, (ROOT / "suite" / "samples" / file).read_bytes())}, data={"arrived": arrived}).raise_for_status().json()["id"]
        c.post("/api/transactions/v1/transactions", json={"module": "trucks", "record_id": i, "title": file}).raise_for_status()
    ready = lambda x: len(x) == len(trucks) and all(j["state"] in ("ready", "failed") for j in x)  # noqa: E731

    def show(title: str) -> list[dict]:
        time.sleep(1)
        x = until("/api/freight/v1/trips", ready)
        print("---", title)
        for j in reversed(x):
            print(j["txn"], j["truck"], j["state"], {k: v for k, v in j["read"].items() if k not in ("looks",)}, "|", j["result"]["outcome"], j["result"]["amount"], j["result"]["why"], "|", j["result"]["note"]["by"], j["result"]["note"]["text"], flush=True)
        return x

    show("before any price")
    for f in (CONTRACT, RATE_CARD):
        c.post("/api/freight/v1/readings", files={"files": (f.name, f.read_bytes())}, data={"name": f.name}).raise_for_status()
    got = until("/api/freight/v1/rates", lambda x: len(x["readings"]) == 2 and all(r["state"] not in ("new", "queued", "running") for r in x["readings"]))
    for r in got["readings"]:
        print(r["name"], r["state"], r["result"], flush=True)
    x = next(r for r in got["readings"] if "Sagar" in r["name"])["result"]
    for p in x["rows"]:
        c.post("/api/freight/v1/rates", json={**{k: x[k] for k in ("transporter", "valid_from", "valid_until")}, **{k: p[k] for k in ("from_place", "to_place", "per", "price")}, "source": CONTRACT.name}).raise_for_status()
    trips = show("with the contract")
    j = next(j for j in reversed(trips) if j["result"]["outcome"] == "READY")
    print(c.post(f"/api/freight-pay/{j['id']}").raise_for_status().json(), flush=True)
    p = until("/api/payments/v1/records", lambda x: x and x[0]["state"] in ("ready", "failed"))[0]
    print("payment:", p["result"]["outcome"], p["result"]["why"], p["result"]["note"], flush=True)
    c.post(f"/api/payments/v1/records/{p['id']}/approve", json={"pay": True, "bank": "local"}).raise_for_status()
    print("paid:", until(f"/api/payments/v1/records/{p['id']}", lambda x: x["state"] in ("paid", "returned"))["state"], flush=True)
    until("/api/freight/v1/trips", lambda x: any(y["pay_state"] == "paid" for y in x))
    show("after the payment")


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data:
        p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted", "--no-login", "--samples", "--day", "2026-12-18", "--data", data, "--port", "8340"], cwd=ROOT)
        try:
            walk(httpx.Client(base_url="http://127.0.0.1:8340", headers={"x-suite": "1"}, timeout=120))
        finally:
            if sys.platform == "win32":  # the whole tree: run.py would start a stopped module again
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
            else:
                p.terminate()
                p.wait(20)
        new, demo = Path(data) / "patram" / "answers.jsonl", ROOT / "suite" / "demo_answers.jsonl"
        have = {json.loads(x)["key"] for x in demo.read_text(encoding="utf-8").splitlines()}
        rows = [x for x in new.read_text(encoding="utf-8").splitlines() if json.loads(x)["key"] not in have] if new.exists() else []
        with open(demo, "a", encoding="utf-8", newline="\n") as fh:
            fh.writelines(x + "\n" for x in rows)
        print(len(rows), "answers added")


if __name__ == "__main__":
    main()

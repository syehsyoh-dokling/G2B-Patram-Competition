"""The trucks of the example camera cloud, the three sample papers of Manual Gate Clearance, and Patram's saved answers for both.

  python suite/make_gate_samples.py           draws the pictures into suite/samples (no network)
  python suite/make_gate_samples.py --ask     shows them once to the hosted Patram through the real modules, and adds its answers to suite/demo_answers.jsonl
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SAMPLES, PAPERS = ROOT / "suite" / "samples", ("invoice", "eway", "lorry")
PORT, OTHERS = 8320, ("GJ19AB4826", "MH43CE7105")  # trucks that nobody expects


def road() -> list[str]:
    """The trucks of the demo company that got their go-ahead and still drive (suite/company)."""
    cases = [json.loads(x) for x in (ROOT / "suite" / "company" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    return [c["true"]["eway_bill"]["vehicle_number"] for c in cases if c["end"] == "road" and not c["fault"]]


def draw() -> None:
    from suite import truck_photo
    from suite.common import to_images

    (SAMPLES / "cloud").mkdir(exist_ok=True)
    numbers = [n for pair in zip(road(), (*OTHERS, None, None)) for n in pair if n]
    for k, n in enumerate(numbers):
        truck_photo.draw(n, ("day", "far", "day", "rain", "day", "tilt")[k % 6], 900 + k).convert("RGB").save(SAMPLES / "cloud" / f"truck_{k + 1}.jpg", quality=80)
    for name, img in zip(PAPERS, to_images([("truck_1.pdf", (SAMPLES / "truck_1.pdf").read_bytes())])):
        img.save(SAMPLES / f"gate_paper_{name}.png", optimize=True)
    index = SAMPLES / "index.json"
    rows = [r for r in json.loads(index.read_text(encoding="utf-8")) if r["module"] != "manual"]
    rows += [{"module": "manual", "file": f"gate_paper_{n}.png", "title": f"Sample {n}", "arrived": "2026-12-11"} for n in PAPERS]
    index.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(numbers)


def ask() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data:
        p = subprocess.Popen([sys.executable, "suite/run.py", "--mode", "hosted", "--only", "patram", "camera", "inbox", "trucks", "--day", "2026-12-18", "--data", data, "--port", str(PORT)], cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"})
        from suite import run as r
        at = {n: f"http://127.0.0.1:{q - r.MODULES['ui'] + PORT}" for n, q in r.MODULES.items()}
        try:
            for n in ("camera", "inbox", "trucks"):
                for _ in range(120):
                    try:
                        httpx.get(at[n] + "/health", timeout=1)
                        break
                    except httpx.HTTPError:
                        time.sleep(0.5)
            for f in sorted((SAMPLES / "cloud").glob("*.jpg")):
                httpx.post(at["camera"] + "/v1/photos", files=[("files", (f.name, f.read_bytes()))], data={"source": "Cloud"}, timeout=60).raise_for_status()
            files = [("files", (f"{n}.png", (SAMPLES / f"gate_paper_{n}.png").read_bytes())) for n in PAPERS]
            httpx.post(at["inbox"] + "/v1/manual", files=files, data={"kinds": ["INVOICE", "EWAY", "LORRY"], "day": "2026-12-18"}, timeout=60).raise_for_status()
            httpx.post(at["trucks"] + "/v1/records", files=files, data={"arrived": "2026-12-18"}, timeout=60).raise_for_status()
            end = time.time() + 240
            while time.time() < end:
                seen, item, rec = httpx.get(at["camera"] + "/v1/sightings").json(), httpx.get(at["inbox"] + "/v1/items").json()[0], httpx.get(at["trucks"] + "/v1/records").json()[0]
                if all(s["state"] not in ("asking", "reading") for s in seen) and item["state"] in ("ready", "unclear") and item["vehicles"] is not None and rec["state"] in ("ready", "failed"):
                    break
                time.sleep(2)
            for s in reversed(seen):
                print(s["state"], s["plate"] and (s["plate"]["value"], s["plate"]["state"]))
            print(item["state"], item["kinds"], item["order"], item["vehicles"], item["why"], "|", rec["state"], rec.get("outcome"))
            demo = ROOT / "suite" / "demo_answers.jsonl"
            have = {json.loads(x)["key"] for x in demo.read_text(encoding="utf-8").splitlines()}
            new = [x for f in Path(data).rglob("answers.jsonl") for x in f.read_text(encoding="utf-8").splitlines() if json.loads(x)["key"] not in have]
            with open(demo, "a", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(x + "\n" for x in new))
            print(len(new), "new answers kept")
        finally:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True) if sys.platform == "win32" else p.terminate()


if __name__ == "__main__":
    ask() if "--ask" in sys.argv else draw()

"""The scenes of the video for the two pages of Live Archive: Ask Patram and Document Library. Anybody can play them again, without a key and without a network.

  python suite/record_scenes.py            starts the demo with its own data, fills it, prints the scenes, and stays open at http://127.0.0.1:8400
  python suite/record_scenes.py --check    the same, then plays every scene, compares it with what must appear, and stops
  python suite/record_scenes.py --again    begins with empty data

The papers are the synthetic ones of suite/samples. The answers are those that the hosted Patram gave to these pages before; the demo keeps them.
The status of a truck is no saved answer: the program works it out from the records each time.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "suite" / "scenarios")]
from play import App  # noqa: E402

from suite.ask_menus import right  # noqa: E402

INVOICE = "SYN/26-27/2991"  # its price is higher than the price memo
DATA, PAPERS = ROOT / "suite" / "data" / "scenes", ROOT / "suite" / "samples"
TRUCKS = [("truck_1.pdf", "2026-12-11", "Papers agree"), ("truck_2.pdf", "2026-10-10", "Vehicle numbers differ"), ("truck_3.pdf", "2026-10-14", "A value is covered"), ("trip_papers.pdf", "ahead", "Papers sent before the drive")]
TRUCK = {"seen": "MH19CB4071", "held": "RJ17BJ1605", "unknown": "UP32AB1234", "ruling": "HR58C4623"}  # one that the camera saw, one on hold, one that nobody knows, one from a court ruling
SAY = {"GO": ("ok", "Go-ahead given: the truck may drive"), "HOLD": ("stop", "On hold"), "PERSON": ("person", "Needs a person")}

# what a person types on Ask Patram, what must stand in the answer (None: Patram must say that the archive does not hold it), and what the scene shows
ASK = [
    ("Until which day does the supply contract with Konkan Supplies run?", "31 March 2027", "an answer with its page; open the page"),
    ("टूटे हुए पैकेज की सूचना कितने घंटे के अंदर देनी है?", "48", "a question in Hindi about an English contract"),
    ("सूरत से जलगांव का नया भाड़ा कितना है?", "2,340", "a question in Hindi about a notice in Hindi: the new freight, not the old one"),
    ("What does a pallet of cement cost?", None, "the archive does not hold it, and Patram says so"),
]
FIND = [  # what a person types on Document Library, and the paper that must come first
    ("damaged 48 hours", "Supply contract KS-TW-2026-04.pdf", "the paper appears while you type, with its page"),
    ("fastners", "", "a typing mistake is understood: shown for fasteners"),
    ("भाड़ा", "Freight notice (Hindi).jpg", "a word in Hindi"),
]
IN_FOLDER = ("What did one package of steel fasteners cost under the price memo of June 2025?", "3,090", "a question asked in the library")


def fill(app: App) -> None:
    app.post("/api/library/v1/documents/samples", json={})
    have = {t["links"][0]["title"] for t in app.get("/api/transactions/v1/transactions") if t["links"]}
    for name, day, title in TRUCKS:
        if title in have:
            continue
        i = app.post("/api/trucks/v1/records", files=[("files", (name, (PAPERS / name).read_bytes(), "application/pdf"))], data={"arrived": day})["id"]
        app.txn("trucks", i, title)
        r = app.wait(f"/api/trucks/v1/records/{i}", lambda x: x["state"] in ("ready", "failed"))
        app.status("trucks", i, *(SAY[r["outcome"]] if r["state"] == "ready" else ("failed", r["error"] or "")))
    if not any(((s["plate"] or {}).get("value") or "") == TRUCK["seen"] for s in app.get("/api/camera/v1/sightings")):
        app.post("/api/camera/v1/photos", files=[("files", ("gate_1.jpg", (PAPERS / "gate_1.jpg").read_bytes()))], data={"source": "Gate 1"})
    if "Asks for another bank account" not in have:  # its price is higher than the memo: Document Library shows both papers side by side
        i = app.post("/api/invoices/v1/records", files={"files": ("invoice_4.jpg", (PAPERS / "invoice_4.jpg").read_bytes())})["id"]
        app.txn("invoices", i, "Asks for another bank account")
        app.wait(f"/api/invoices/v1/records/{i}", lambda x: x["state"] in ("ready", "failed"))
    app.wait("/api/library/v1/documents", lambda x: not x["busy"])
    app.wait("/api/arrivals?since=2026-01-01&until=2026-12-31", lambda x: any(r["plate"] == TRUCK["seen"] and r["state"] == "go" and r["trips"] for r in x["rows"]), 120)
    app.wait("/api/library/v1/matches", lambda x: any(f["state"] == "HIGHER" and f["invoice"]["number"] == INVOICE for f in x["found"]), 120)


def scenes() -> list[tuple[str, str]]:
    t = TRUCK
    return [("Ask Patram", ""), *((q, shows) for q, _, shows in ASK), (f"What is the status of truck {t['seen']}?", "a truck with a history: papers, gate and camera"),
            (f"What is the status of truck {t['held']}?", "a truck on hold, and why"), (f"What is the status of truck {t['unknown']}?", "no history: G2B says so and names public places to look"),
            (f"What is the status of truck {t['ruling']}?", "no history here, but a court ruling prints this number"),
            ("Document Library", ""), *((q, shows) for q, _, shows in FIND), (IN_FOLDER[0], IN_FOLDER[2]), ("Suppliers > Konkan Supplies > Contracts", "walk through the folders, open the contract"),
            ("Does not fit", "the invoice asks more than the price memo; press “See both papers”")]


def check(app: App) -> int:
    bad = 0

    def say(ok: bool, what: str, got) -> None:
        nonlocal bad
        bad += not ok
        print("ok   " if ok else "WRONG", what, "->", str(got)[:600], flush=True)

    t = TRUCK
    for q, must, _ in (*ASK, IN_FOLDER):
        r = app.post("/api/library/v1/records", json={"question": q})["result"]
        say(right(must, r), q, r["answer"])
    for kind, words in {"seen": ("gate camera saw truck", "Papers in order"), "held": ("on hold", "RJ17BJ4605", "different truck numbers"), "unknown": ("no history", "not found"), "ruling": ("no history", "public text")}.items():
        r = app.post("/api/truck", json={"question": f"What is the status of truck {t[kind]}?"})
        say(r["known"] == (kind in ("seen", "held")) and all(w.lower() in " ".join(r["facts"]).lower() for w in words) and TRUCK[kind] in r["text"] and bool(r["public"]) == (kind == "ruling"), t[kind], r["text"])
    for q, first, _ in FIND:
        hits = app.http.get("/api/library/v1/find", params={"q": q}).json()
        say(bool(hits["hits"]) and (hits["hits"][0]["name"] == first or not first and "fasteners" in str(hits["read_as"])), q, [h["name"] for h in hits["hits"]][:3])
    f = [f for f in app.get("/api/library/v1/matches")["found"] if f["state"] == "HIGHER" and f["invoice"]["number"] == INVOICE]
    say(len(f) == 1 and bool(f[0]["paper"]), "Does not fit", f and f[0]["text"])
    print("all scenes as they must be" if not bad else f"{bad} scenes are wrong")
    return bad


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # the scenes in Hindi, also in a window of Windows
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8400)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--again", action="store_true", help="begin with empty data")
    ap.add_argument("--visitors", action="store_true", help="for the button \"Demo only\" of a G2B on the internet (run.py --demo-at): with a login, always with fresh data, and without any key")
    a = ap.parse_args()
    data = DATA.with_name("scenes_open") if a.visitors else DATA  # a check must not empty the data that visitors use
    if a.again or a.check or a.visitors:
        shutil.rmtree(data, ignore_errors=True)
    p = subprocess.Popen([sys.executable, "suite/run.py", "--mode", "demo", *([] if a.visitors else ["--no-login"]), "--data", str(data), "--port", str(a.port)], cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1", **({"G2B_KEYS": str(data / "no_keys")} if a.visitors else {})}, stdout=subprocess.DEVNULL)
    try:
        if a.visitors:  # they see a company in full work: more than 100 purchases (suite/simulate.py)
            import simulate

        app = simulate.company_app(f"http://127.0.0.1:{a.port}") if a.visitors else App(f"http://127.0.0.1:{a.port}")
        for _ in range(90):
            try:
                if a.visitors:
                    app.http.post("/api/demo", json={})
                if app.http.get("/api/health").status_code == 200 and all(m["ok"] for m in app.http.get("/api/health").json()["modules"].values()):
                    break
            except httpx.HTTPError:
                pass
            time.sleep(1)
        if a.visitors:
            simulate.tell(app, simulate.fill(app))
        else:
            fill(app)
        if a.check:
            return int(bool(check(app)))
        for what, shows in scenes():
            print(f"  {what}\n      {shows}" if shows else f"\n{what}", flush=True)
        print(f"\nOpen http://127.0.0.1:{a.port}/#/library and http://127.0.0.1:{a.port}/#/archive. Ctrl+C stops it.", flush=True)
        p.wait()
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
        else:
            p.terminate()


if __name__ == "__main__":
    sys.exit(main())

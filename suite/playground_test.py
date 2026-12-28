"""Every truck of the Playground, sent to G2B itself: the same PDF files, through the address that the page and the phone use.

  python suite/playground_test.py --go          # starts the application with the hosted Patram and asks it about every truck that has no answer yet
  python suite/playground_test.py --log         # scores the saved answers again and writes suite/playground/LOG.md; no key

Three answers for the same truck are compared with the outcome that was written down before:
  Patram alone   three full pages and all rules in one question (track1/dispatch/baseline.py)
  Playground     our workflow in the BharatGen Playground, copied from its screen; the newest version that has run with this truck
  G2B            POST /api/trucks/v1/records with "ahead": may this truck leave? A PDF without all three papers is refused: a person has to add the paper

Most of these trucks were seen while the program was built. So this shows that G2B treats them as the Playground does; it is no fresh test of accuracy.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D, OUT, PORT = ROOT / "track1" / "dispatch", ROOT / "suite" / "playground", 8500
sys.path[:0] = [str(ROOT), str(ROOT / "suite" / "scenarios"), str(D)]
# set: the tables copied from the Playground, newest version first; what the set is about
SETS = {"three": (["results/playground_three_v1.csv"], "one layout, first try"), "five": (["playground_five.csv"], "one layout"), "final": (["playground_final.csv"], "one layout"),
        "seven": (["playground_seven.csv"], "one layout, bad scans and changed values"), "gaps": (["playground_gaps.csv"], "missing papers, blank sheets, wrong order"),
        "pack": (["playground_pack_v6.csv", "playground_pack_v5.csv"], "the 15 trucks to try yourself"),
        "layouts": (["playground_layouts_v5.csv"], "three other layouts"), "layouts2": (["playground_layouts2_v6.csv"], "layouts never seen before")}
NEW = ("runs2", "runs")  # drawn for the repairs of 28 December, G2B only
SAY = {"passes every check": "GO", "does not pass": "HOLD", "marked for human review": "PERSON"}


def rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    if path.suffix == ".csv":
        with open(path, encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def go(per_minute: int, new: bool = False) -> None:
    """new: the 48 trucks of track1/dispatch/runs and the 48 of runs2, page by page, into answers_runs.jsonl"""
    from play import App

    OUT.mkdir(exist_ok=True)
    save = OUT / ("answers_runs.jsonl" if new else "answers.jsonl")
    have = {r["case_id"] for r in rows(save)}
    fresh = {c["case_id"]: list(c["files"].values()) for s in NEW for c in rows(D / s / "cases.jsonl")}
    todo = [(i.split("_")[0], i) for i in fresh if i not in have] if new else [(s, r["case_id"]) for s in reversed(SETS) for r in rows(D / s / "expected.csv") if r["case_id"] not in have]
    folder = Path(tempfile.mkdtemp(prefix="g2b_playground_"))
    p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted", "--no-login", "--data", str(folder), "--port", str(PORT), "--per-minute", str(per_minute)], cwd=ROOT, stdout=subprocess.DEVNULL)
    app = App(f"http://127.0.0.1:{PORT}")
    try:
        for _ in range(120):
            try:
                app.get("/api/health")
                break
            except Exception:  # noqa: BLE001
                time.sleep(1)
        time.sleep(3)

        def one(job: tuple[str, str]) -> dict:
            s, i = job
            t = time.time()
            files = [(f, (D / s / f).read_bytes(), "image/jpeg") for f in fresh[i]] if new else [(f"{i}.pdf", (D / s / "pdf" / f"{i}.pdf").read_bytes(), "application/pdf")]
            data = b"".join(f[1] for f in files)
            out = {"case_id": i, "set": s, "pdf": hashlib.sha256(data).hexdigest()[:16]}
            try:
                r = app.post("/api/trucks/v1/records", ok=(422,), files=[("files", (Path(a).name, b, c)) for a, b, c in files], data={"arrived": "ahead"})
                if "refused" in r:
                    return {**out, "outcome": "PERSON", "why": [r["why"]], "refused": True}
                r = app.wait(f"/api/trucks/v1/records/{r['id']}", lambda x: x["state"] in ("ready", "failed"), 1500)
                x = r["result"] or {}
                return {**out, "outcome": r["outcome"] or "NOT READ", "why": x.get("why", []), "again": [f["key"] for f in x.get("fields", []) if f.get("again")], "read": x.get("read"), "seconds": x.get("seconds"),
                        "waited": round(time.time() - t, 1), **({"error": r["error"]} if r.get("error") else {})}
            except Exception as exc:  # noqa: BLE001
                return {**out, "error": str(exc)[:200]}

        with ThreadPoolExecutor(6) as ex, open(save, "a", encoding="utf-8", newline="\n") as fh:
            for r in ex.map(one, todo):
                if "error" not in r:
                    fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
                    fh.flush()
                print(r["case_id"], r.get("outcome"), r.get("why"), r.get("error", ""), flush=True)
    finally:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True) if sys.platform == "win32" else p.terminate()


def score() -> list[dict]:
    """One row for each truck."""
    import baseline

    got, out = {r["case_id"]: r for r in rows(OUT / "answers.jsonl")}, []
    for s, (tables, _) in SETS.items():
        play: dict = {}
        for t in reversed(tables):  # the newest version that has run counts
            play |= {r["case_id"]: r for r in rows(D / t)}
        alone = {r["case_id"]: baseline.decision(r["raw"]) for r in rows(D / "results" / f"baseline_{s}.jsonl") if r["block"] == "think"}
        papers = {c["case_id"]: [f for f in c["files"].values() if f] for c in rows(D / s / "cases.jsonl")}
        for e in rows(D / s / "expected.csv"):
            i, g, w = e["case_id"], got.get(e["case_id"], {}), play.get(e["case_id"], {})
            out.append({"id": i, "set": s, "what": e["what"], "expected": e["expected"], "alone": alone.get(i), "playground": SAY.get(w.get("decision", "").strip().lower()), "g2b": g.get("outcome"),
                        "why": g.get("why", []), "pages": papers[i]})
    return out


def new_trucks() -> list[dict]:
    got = {r["case_id"]: r for r in rows(OUT / "answers_runs.jsonl")}
    return [{"id": c["case_id"], "what": c["what"], "expected": c["expected"], "g2b": got.get(c["case_id"], {}).get("outcome"), "why": got.get(c["case_id"], {}).get("why", [])} for s in NEW for c in rows(D / s / "cases.jsonl")]


def count(b: list[dict], k: str) -> dict:
    b = [r for r in b if r[k]]
    bad, good = [r for r in b if r["expected"] != "GO"], [r for r in b if r["expected"] == "GO"]
    return {"n": len(b), "right": sum(r[k] == r["expected"] for r in b), "let_go": sum(r[k] == "GO" for r in bad), "bad": len(bad), "stopped": sum(r[k] != "GO" for r in good), "good": len(good)}


def log() -> None:
    b = score()
    both = [r for r in b if r["playground"] and r["g2b"]]
    pass_ = lambda r, k: r[k] == "GO"  # noqa: E731
    line = lambda name, c: f"| {name} | {c['right']} of {c['n']} | {c['let_go']} of {c['bad']} | {c['stopped']} of {c['good']} |"  # noqa: E731
    out = ["# The trucks of the Playground, sent to G2B itself", "",
           f"{len(b)} trucks: every set that ran in the BharatGen Playground, and eight of the set `three` that only G2B got: the Playground had reached its daily limit. G2B got the same PDF files through its own address. Made by `suite/playground_test.py`; `--log` scores the saved answers again without a key.", "",
           "Most of these trucks were seen while the program was built. This shows that G2B treats them as the Playground does; it is no fresh test of accuracy.", "",
           f"**The {len(both)} trucks that ran in both:** the same answer (GO, HOLD or PERSON) for {sum(r['playground'] == r['g2b'] for r in both)}; the same for the driver (may leave or not) for {sum(pass_(r, 'playground') == pass_(r, 'g2b') for r in both)}.", "",
           "| Those trucks | Right decision | Problem trucks let go | Clean trucks stopped |", "|---|---|---|---|",
           line("Patram alone", count(both, "alone")), line("Our workflow in the Playground", count(both, "playground")), line("**G2B**", count(both, "g2b")), "",
           f"## All {len(b)} trucks, by set", "", "| Set | | Patram alone | Playground | G2B |", "|---|---|---|---|---|"]
    for s, (_, about) in SETS.items():
        m = [r for r in b if r["set"] == s]
        cell = lambda k: (lambda c: f"{c['right']} of {c['n']} right, {c['let_go']} of {c['bad']} let go, {c['stopped']} of {c['good']} stopped" if c["n"] else "not run")(count(m, k))  # noqa: E731, B023
        out.append(f"| `{s}` | {about} | {cell('alone')} | {cell('playground')} | {cell('g2b')} |")
    out += ["", "## G2B not as expected", ""] + ([f"- {r['id']} ({r['what']}): must be {r['expected']}, G2B {r['g2b']}, Playground {r['playground'] or 'not run'}. {'; '.join(r['why'][:3])}" for r in b if r["g2b"] and r["g2b"] != r["expected"]] or ["None."])
    out += ["", "## Another answer than the Playground", ""] + [f"- {r['id']} ({r['what']}): must be {r['expected']}, Playground {r['playground']}, G2B {r['g2b']}" for r in both if r["playground"] != r["g2b"]]
    n = [r for r in new_trucks() if r["g2b"]]
    if n:
        c = count(n, "g2b")
        out += ["", "## 48 new trucks, sent to G2B only (`track1/dispatch/make_runs.py`)", "",
                "Drawn on 28 December for two repairs: e-way bill numbers with a digit several times in a row, and a fourth page behind the three papers. Not run in the Playground.", "",
                f"{c['right']} of {c['n']} as written before, {c['let_go']} of {c['bad']} that must be stopped let go, {c['stopped']} of {c['good']} good ones stopped.", ""]
        out += [f"- {r['id']} ({r['what']}): must be {r['expected']}, G2B {r['g2b']}. {'; '.join(r['why'][:3])}" for r in n if r["g2b"] != r["expected"]]
    (OUT / "LOG.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--new", action="store_true", help="with --go: the 48 trucks of track1/dispatch/runs")
    ap.add_argument("--per-minute", type=int, default=72)
    a = ap.parse_args()
    if a.go:
        go(a.per_minute, a.new)
    log()

"""One command for all results of Track 3: works every table out again from the saved answers of Patram. No key, no model, no GPU.

  python track3/evaluate.py            # all sets, also written to track3/results/ALL.md
  python track3/evaluate.py --full     # with the long table of every set

Each set is scored with the version of the steps that was frozen before the set was read. A set whose pages are not on this computer (public2, public3)
is scored too: the pictures are only needed to read them again.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SETS = [  # set, folder of the saved answers, version frozen before it was read, what it holds
    ("fresh4", "final_new", 1, "own invoices, six kinds of damage"), ("public2", "final_new", 1, "public, all correct"),
    ("fresh5", "final_v2/a", 2, "own invoices, six kinds of damage"), ("rates", "final_v2/b", 2, "several GST rates"), ("public3", "final_v3", 2, "public, all correct"),
    ("fresh6", "final_v4/a", 3, "own invoices, six kinds of damage"), ("rates2", "final_v4/b", 3, "several GST rates"),
    ("fresh7", "final_v5/a", 4, "own invoices, six kinds of damage"), ("rates3", "final_v5/b", 4, "several GST rates"),
    ("discounts", "final_v6", 6, "discounts in the rows"),
    ("shapes", "final_v7", 7, "three other layouts"), ("discounts2", "final_v7", 7, "discounts in the rows"),
    ("fresh8", "final_v7", 7, "own invoices, six kinds of damage"), ("rates4", "final_v7", 7, "several GST rates"),
    ("shapes2", "final_v8", 8, "three other layouts; 12 with a check digit that only looks right"), ("fresh9", "final_v8", 8, "own invoices, six kinds of damage"),
    ("discounts3", "final_v9", 9, "discounts in the rows, two kinds of table"),
    ("discounts4", "final_v10", 10, "discounts, half of the errors: printed but not taken off"),
]


def upper(k: int, n: int) -> float:
    """Upper end of the exact 95% interval of k in n."""
    from math import comb
    lo, hi = k / n, 1.0
    for _ in range(50):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if sum(comb(n, i) * m ** i * (1 - m) ** (n - i) for i in range(k + 1)) > 0.025 else (lo, m)
    return hi


def run(job) -> dict:
    name, reads, version, what = job
    with tempfile.TemporaryDirectory() as tmp:
        x = subprocess.run([sys.executable, str(HERE / "run_trust.py"), "--from-reads", str(ROOT / "results" / reads), "--sets", name, "--version", str(version), "--out", tmp],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
        if x.returncode:
            return {"set": name, "error": x.stderr[-600:]}
        rows = {r["case_id"]: r for r in map(json.loads, open(Path(tmp) / f"reviews_{name}.jsonl", encoding="utf-8"))}
        out = dict.fromkeys(("values", "accepted", "wrong", "alone", "good_values", "good_accepted"), 0) | {"set": name, "version": version, "what": what, "text": x.stdout, "pages": len(rows)}
        for f in map(json.loads, open(Path(tmp) / f"fields_{name}.jsonl", encoding="utf-8")):
            bad = f["status"] == "ACCEPT" and not f["right"]
            if f["policy"] == "single":
                out["alone"] += bad
            elif f["policy"] == "reviewed":
                good = rows[f["case_id"]]["expected"] == "APPROVE"
                out["values"] += 1
                out["accepted"] += f["status"] == "ACCEPT"
                out["wrong"] += bad
                out["good_values"] += good
                out["good_accepted"] += good and f["status"] == "ACCEPT"
    got = [(r["expected"], r["decision"]) for r in rows.values()]
    out |= {"good": sum(e == "APPROVE" for e, _ in got), "good_approved": sum(e == d == "APPROVE" for e, d in got), "called_wrong": sum((e, d) == ("APPROVE", "FLAG") for e, d in got)}
    out |= {"faulty": len(got) - out["good"], "faulty_approved": sum(e != "APPROVE" == d for e, d in got)}
    return out


def table(rows: list[dict]) -> str:
    pct = lambda a, b: f"{100 * a / b:.1f}%" if b else "-"
    total = {k: sum(r[k] for r in rows) for k, v in rows[0].items() if isinstance(v, int) and k != "version"} | {"set": "**together**", "version": "", "what": ""}
    out = ["| set | version | pages | wrong invoices approved | correct invoices approved | correct ones called wrong | values accepted: correct invoices | all invoices | accepted and wrong | Patram alone: wrong |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in [*rows, total]:
        out.append(f"| {r['set']}{', ' + r['what'] if r['what'] else ''} | {r['version']} | {r['pages']} | {r['faulty_approved']} of {r['faulty']} | {r['good_approved']} of {r['good']} | {r['called_wrong']} | "
                   f"{pct(r['good_accepted'], r['good_values'])} | {pct(r['accepted'], r['values'])} | {r['wrong']} of {r['values']} | {r['alone']} |")
    n, k = total["faulty"], total["faulty_approved"]
    return "\n".join(out) + f"\n\nWrong invoices approved: {k} of {n} ({100 * k / n:.1f}%, at most {100 * upper(k, n):.1f}% with 95% confidence)."


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with ThreadPoolExecutor(3) as pool:  # three at a time, so that a laptop stays usable
        got = list(pool.map(run, SETS))
    ok, bad = [r for r in got if "error" not in r], [r for r in got if "error" in r]
    text = "# Track 3: every set with the version that was frozen before it was read\n\n" + table(ok) + "\n"
    cord = ROOT / "results" / "cord" / "summary_test.json"
    if cord.exists():
        x = subprocess.run([sys.executable, str(HERE / "run_cord.py"), "--from-reads", str(cord.parent)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        text += "\n# CORD-v2, public receipts\n\n```\n" + (x.stdout.strip() or x.stderr[-600:]) + "\n```\n"
    long = "".join(f"\n# {r['set']}\n\n```\n{r['text'].strip()}\n```\n" for r in ok)
    (HERE / "results" / "ALL.md").write_text(text + long, encoding="utf-8", newline="\n")
    print(text + (long if a.full else ""))
    for r in bad:
        print(f"FAILED {r['set']}\n{r['error']}")
    print(f"{len(ok)} of {len(got)} sets done; everything is in track3/results/ALL.md")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

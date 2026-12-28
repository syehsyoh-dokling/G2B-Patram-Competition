"""One command for all results of Track 1: works every table out again from the saved answers. No key, no model, no GPU.

  python track1/dispatch/evaluate.py            # the summary, also written to track1/dispatch/results/ALL.md
  python track1/dispatch/evaluate.py --full     # with the wrong trucks of every set

"API": the saved answers of Patram, decided again with the workflow file. "Playground": the decisions copied from its screen, compared with the outcomes
that were written down before. A set whose Playground table does not exist yet is named as not run.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
API, PLAY = "run_cases.py", "score_playground.py"
JOBS = [  # name in the table, script, arguments
    ("`workflow7.json`, Playground: `runs2`, trucks with a fourth page, first run", PLAY, "--set runs2 --version 7"),
    ("`workflow7.json`, new look through the API, the rest saved", "page4_test.py", ""),
    ("`workflow6.json`, Playground: `layouts2`, new trucks, first run", PLAY, "--set layouts2 --version 6"),
    ("`workflow6.json`, Playground: `pack`, first run", PLAY, "--set pack --version 6"),
    ("Patram alone, Playground: `layouts2`, first run", PLAY, "--set layouts2 --alone"),
    ("Patram alone, Playground: `pack`, first run", PLAY, "--set pack --alone"),
    ("`workflow6.json`, API: `layouts2`, all 60 trucks, read once", API, "--set layouts2 --flow workflow6.json"),
    ("`workflow6.json`, API: `pack`", API, "--set pack --flow workflow6.json"),
    ("`workflow6.json`, API: `layouts`, read before", API, "--set layouts --flow workflow6.json"),
    ("`workflow5.json`, API: `layouts`, other layouts, read once", API, "--set layouts --flow workflow5.json"),
    ("`workflow5.json`, API: `six`, read before", API, "--set six --flow workflow5.json"),
    ("`workflow5.json`, API: `test`, read before", API, "--set test --flow workflow5.json"),
    ("`workflow5.json`, API: `gaps`, read before", API, "--set gaps --flow workflow5.json"),
    ("`workflow5.json`, API: `pack`, read before", API, "--set pack --flow workflow5.json"),
    ("`workflow5.json`, API: `hidden`, read before", API, "--set hidden --flow workflow5.json"),
    ("`workflow5.json`, Playground: `layouts`", PLAY, "--set layouts --version 5"),
    ("`workflow5.json`, Playground: `pack`", PLAY, "--set pack --version 5"),
    ("`workflow4.json`, Playground: `seven`", PLAY, "--set seven"),
    ("`workflow4.json`, Playground: `gaps`", PLAY, "--set gaps"),
    ("`workflow4.json`, Playground: `pack`", PLAY, "--set pack"),
    ("`workflow4.json`, API: `six`, read once", API, "--set six --flow workflow4.json"),
    ("`workflow4.json`, API: `gaps`, read once", API, "--set gaps --flow workflow4.json"),
    ("`workflow4.json`, API: `layouts`, other layouts", API, "--set layouts --flow workflow4.json"),
    ("`workflow3.json`, Playground: `five`", PLAY, "--set five"),
    ("`workflow.json`, Playground: `final`", PLAY, "--set final"),
    ("Patram alone, three ways", "baseline.py", "--set layouts2 layouts six"),
    ("What each step adds, `six`", "stages.py", ""),
    ("Gate of the application: `layouts5`, new box names, read once", "gate_test.py", "--set layouts5"),
    ("Gate of the application: `layouts4`, read before", "gate_test.py", "--set layouts4"),
    ("Gate of the application: `layouts3`, read before", "gate_test.py", "--set layouts3"),
    ("Patram alone on the same trucks", "baseline.py", "--set layouts5 layouts4 layouts3 --way think"),
    ("Gate of the application: 504 trucks", "gate_test.py", "--set big"),
    ("Application, older reader: 504 trucks", "big_test.py", ""),
    ("Three official e-way bills", "official_bills.py", ""),
    ("The notes for the clerk", "explain.py", "--set notes --from-cache"),
]


def run(job) -> dict:
    name, script, args = job
    args = args.split()
    if script == PLAY and not (HERE / f"playground_{args[1]}{'_alone' if '--alone' in args else '_v' + args[3] if len(args) > 3 else ''}.csv").exists():
        return {"name": name, "script": script, "text": "not run in the Playground yet", "error": None, "missing": True}
    x = subprocess.run([sys.executable, str(HERE / script), *args, *(["--from-cache"] if script == API else [])], cwd=HERE.parents[1], capture_output=True,
                       text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
    return {"name": name, "script": script, "text": x.stdout.strip(), "error": x.stderr[-600:] or "it stopped" if x.returncode else None if x.stdout.strip() else "it printed nothing", "missing": False}


def row(r: dict) -> list | None:
    """Right, problem trucks let go and clean trucks stopped, from the last result line of a script."""
    if r["script"] not in (API, PLAY) or r["missing"] or r["error"]:
        return None
    lines = r["text"] if r["script"] == PLAY else [x for x in r["text"].splitlines() if x.startswith("Workflow")][-1]
    right, gone, stopped = (re.search(p + r" +(\d+)/ ?(\d+)", lines) for p in ("right(?: outcome)?", "let go", "stopped"))
    return [[int(x) for x in m.groups()] for m in (right, gone, stopped)]


def at_most(k: int, n: int) -> float:
    """The true share is below this with 95% confidence (exact, one-sided)."""
    from math import comb
    lo, hi = k / n, 1.0
    for _ in range(50):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if sum(comb(n, i) * m ** i * (1 - m) ** (n - i) for i in range(k + 1)) > 0.05 else (lo, m)
    return hi


def table(results: list[dict]) -> str:
    out = ["| Trucks | Right outcome | Problem trucks let go | Clean trucks stopped |", "|---|---|---|---|"]
    for r in results:
        if r["missing"]:
            out.append(f"| {r['name']} | {r['text']} | | |")
        elif (x := row(r)):
            (a, n), (g, p), (s, c) = x
            out.append(f"| {r['name']} | {a} of {n} ({100 * a / n:.1f}%) | {g} of {p}{f' (true share below {100 * at_most(g, p):.0f}%)' if p else ''} | {s} of {c} |")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with ThreadPoolExecutor(3) as pool:  # three at a time, so that a laptop stays usable
        got = list(pool.map(run, JOBS))
    bad = [r for r in got if r["error"]]
    short = "# Track 1: every result, worked out again from the saved answers\n\n" + table(got) + "\n"
    short += "".join(f"\n## {r['name']}\n\n```\n{r['text']}\n```\n" for r in got if r["script"] in ("baseline.py", "stages.py") and not r["error"])
    long = "".join(f"\n## {r['name']}, in full\n\n```\n{r['text']}\n```\n" for r in got if r["script"] not in ("baseline.py", "stages.py") and not r["error"])
    (HERE / "results" / "ALL.md").write_text(short + long, encoding="utf-8", newline="\n")
    print(short + (long if a.full else ""))
    for r in bad:
        print(f"FAILED {r['name']}\n{r['error']}")
    print(f"{len(got) - len(bad)} of {len(got)} parts done; everything is in track1/dispatch/results/ALL.md")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

"""One command for all results of Track 2: works every table out again from the saved answers of Patram. No key, no model, no GPU.

  python track2/evaluate.py            # all tables, also written to track2/results/ALL.md
  python track2/evaluate.py --short    # only the headline of each part

Parts that need files we may not publish (the public benchmark, the truck circulars) are skipped with a message if these files are not on the computer.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE / "benchmark" / "vidore_hr"
PARTS = [  # title, command, a file it needs
    ("100 questions, eleven systems", ["run_track2.py", "--from-cache"], None),
    ("Newest questions, set 6, run once: system V", ["run_careful.py", "--set", "fresh6", "--from-cache"], HERE / "fresh6" / "FROZEN.txt"),
    ("Questions, set 5: system V, seen since then: today's program. The first reading stands in the README", ["run_careful.py", "--set", "fresh5", "--from-cache"], HERE / "fresh5" / "FROZEN.txt"),
    ("New rules questions, set 4: system R", ["run_careful.py", "--set", "fresh4", "--from-cache"], HERE / "fresh4" / "FROZEN.txt"),
    ("Questions, set 3, seen since then: today's program. The first reading stands in the README", ["run_careful.py", "--set", "fresh3", "--from-cache"], None),
    ("Questions, set 2, seen since then: today's program. The first reading stands in the README", ["run_careful.py", "--set", "fresh2", "--from-cache"], None),
    ("Questions, set 1, seen since then: today's program. The first reading stands in the README", ["run_careful.py", "--set", "fresh", "--from-cache"], None),
    ("Questions with a calculation", ["run_tables.py", "--set", "final", "--from-cache"], None),
    ("40 questions in Hindi", ["run_hindi.py", "--split", "test", "--from-cache"], None),
    ("Public benchmark, clean and worn pages", ["benchmark_worn.py", "--score", "--from-cache"], BENCH / "qrels"),
    ("Open weights against the hosted API", ["compare_open.py", "../results/open_weights"], None),
]


def run(part) -> tuple[str, str, float]:
    title, cmd, needs = part
    if needs is not None and not needs.exists():
        return title, f"(skipped: {needs.relative_to(HERE).as_posix()} is not on this computer; see README)", 0.0
    t = time.time()
    x = subprocess.run([sys.executable, *cmd], cwd=HERE, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    lines = x.stdout.splitlines()
    first = next((i for i, ln in enumerate(lines) if ln.startswith(("#", "|"))), 0)
    body = "\n".join(lines[first:]).strip()
    return title, body if x.returncode == 0 else f"FAILED ({' '.join(cmd)})\n{x.stderr[-800:]}", time.time() - t


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--short", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with ThreadPoolExecutor(3) as pool:  # three at a time, so that a laptop stays usable
        got = list(pool.map(run, PARTS))
    text = "".join(f"\n# {t}\n\n{b}\n" for t, b, _ in got)
    (HERE / "results" / "ALL.md").write_text(text.lstrip(), encoding="utf-8", newline="\n")
    print(text if not a.short else "".join(f"\n# {t}  ({s:.0f} s)\n" + "\n".join(b.splitlines()[:9]) + "\n" for t, b, s in got))
    bad = [t for t, b, _ in got if b.startswith("FAILED")]
    left = [t for t, b, _ in got if b.startswith("(skipped")]
    print(f"\n{len(got) - len(bad) - len(left)} of {len(got)} parts done; everything is in track2/results/ALL.md" + (f"; skipped, files not here: {', '.join(left)}" if left else "") + (f"; failed: {', '.join(bad)}" if bad else ""))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

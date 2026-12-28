"""How long the 11 looks at one truck took through the hosted API, from the saved answers: python track1/dispatch/timing.py

The time of a look runs from the request to the answer, so waiting for the network and for a busy server is in it.
"""
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

for name in ("six", "gaps", "pack"):
    trucks = defaultdict(list)
    for line in (Path(__file__).parent / f"results/reads_{name}.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["block"] != "alone":  # Patram asked to decide by itself: not a part of the workflow
            trucks[r["case_id"]].append(r["seconds"])
    assert all(len(t) == 11 for t in trucks.values())
    print(f"{name}: {len(trucks)} trucks, one look {median(s for t in trucks.values() for s in t):.1f} s, "
          f"11 looks one after another {median(map(sum, trucks.values())):.0f} s, slowest look of a truck {median(map(max, trucks.values())):.1f} s (medians)")

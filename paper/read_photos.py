"""Photos of the truck papers T01 to T10 (make_paper.py), read by the workflow of Track 1 as they are: not cropped, not straightened.

A photo is named after its sheet: T03-2.jpg is the e-way bill of truck 3. A truck is decided when all three photos are there; the values of the other
sheets are counted too.

  python paper/read_photos.py --photos ../CETAK/foto --set screen --base-url https://.../v1        # needs a key; answers are saved
  python paper/read_photos.py --set screen                                                         # scores the saved answers again
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parent / "track1" / "dispatch"
sys.path[:0] = [str(HERE.parent), str(D)]
import run_cases as E  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, help="name of these photos, e.g. screen or paper")
    ap.add_argument("--photos", type=Path)
    ap.add_argument("--flow", default="workflow5.json")
    ap.add_argument("--base-url")
    ap.add_argument("--workers", type=int, default=2, help="more at once with photos of 2 MB made the hosted server hang")
    a = ap.parse_args()
    flow = json.loads((D / a.flow).read_text(encoding="utf-8"))
    looks = [b for b in flow["blocks"] if b["type"] == "extract"]
    cases = {f"T{i:02d}": c for i, c in enumerate(map(json.loads, (HERE / "trucks" / "cases.jsonl").read_text(encoding="utf-8").splitlines()), 1)}
    path = HERE / f"reads_{a.set}.jsonl"
    rows = {(r["sheet"], r["block"]): r["raw"] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines() if path.exists() else ())}
    if a.photos and a.base_url:
        from patram_orch.reader import PatramOpenAI
        model = PatramOpenAI(base_url=a.base_url, model_id="auto")
        jobs = [(p, b) for p in sorted(a.photos.glob("T*-?.jpg")) for b in looks if p.stem[-1] == b["pages"]["list"] and (p.stem, b["id"]) not in rows]
        with ThreadPoolExecutor(a.workers) as pool, open(path, "a", encoding="utf-8", newline="\n") as fh:
            for (p, b), raw in zip(jobs, pool.map(lambda j: model._chat(j[0], E.prompt(j[1]), False, max_tokens=500), jobs)):
                rows[p.stem, b["id"]] = raw
                fh.write(json.dumps({"sheet": p.stem, "block": b["id"], "raw": raw}, ensure_ascii=False) + "\n")
    sheets = sorted({s for s, _ in rows})
    right = total = 0
    for s in sheets:
        gold = cases[s[:3]]["gold"][E.DOCS[s[-1]]]
        for b in looks:
            if (s, b["id"]) not in rows or b["id"] not in ("e1", "e2", "e3"):
                continue
            got = E.parse(rows[s, b["id"]])
            for f in b["fields"]:
                struck = cases[s[:3]]["what"] == "altered_vehicle" and s[-1] == "3" and f["key"] == "vehicle_number"  # two numbers stand there
                if f["key"] in gold and f["key"] != "document_title" and not struck:
                    ok = E.clean(got.get(f["key"]), f["kind"]) == E.clean(gold[f["key"]], f["kind"])
                    right, total = right + ok, total + 1
                    if not ok:
                        print(f"  {s} {f['key']}: read {got.get(f['key'])!r}, on the sheet {gold[f['key']]!r}")
    print(f"{a.set}: {len(sheets)} photos, values right at the first look {right}/{total} = {right / max(1, total):.1%}")
    for t, c in cases.items():
        if all(f"{t}-{k}" in sheets for k in "123"):
            v = E.case_values(c, flow, {(c["case_id"], b["id"]): {"raw": rows[f"{t}-{b['pages']['list']}", b["id"]]} for b in looks}, False)
            r = E.run_checks(flow, v)
            print(f"  {t} {c['what'] or 'clean papers'}: expected {c['expected']}, got {r['outcome']}", (r["failed"] + r["flagged"])[:4])


if __name__ == "__main__":
    main()

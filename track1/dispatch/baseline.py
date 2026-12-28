"""Patram alone, with a fair chance: the three pages in full size, all rules told, room to compare the values one by one before it decides.

run_cases.py asks Patram for one word about a reduced picture of the three papers. This script asks the same trucks properly, in the two ways a person would try:

  think    three full pages in one message; it copies the values that must agree, checks every rule, then writes DECISION: GO, HOLD or PERSON
  values   the values that Patram read at the first look of the workflow, as text, with the same rules; no picture

  python track1/dispatch/baseline.py --set layouts six --base-url https://.../v1 --model auto
  python track1/dispatch/baseline.py --set layouts six            (scores the saved answers again, no key)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_cases as E  # noqa: E402

RULES = """The truck may leave only if all of this holds:
1. The vehicle number is the same on the e-way bill and the lorry receipt.
2. The invoice number is the same on all three papers, and the invoice date is the same on the invoice and the e-way bill.
3. The e-way bill number is the same on the e-way bill and the lorry receipt and has 12 digits.
4. The GSTIN of the seller and the GSTIN of the buyer are the same on the invoice and the e-way bill.
5. The total of the invoice is the same as the value on the e-way bill (1 rupee difference is allowed).
6. The number of packages is the same on the invoice and the lorry receipt.
7. The dispatch date is not before the date of the e-way bill and not after its last valid day.
8. The e-way bill is valid for at most 1 day for each 200 km or part of it.
9. The invoice is not older than 180 days when the e-way bill is made.
"""
END = """Compare the values one by one, character by character. Then decide:
GO: every rule holds and every value can be read.
HOLD: two papers contradict each other or a rule is broken.
PERSON: a value is covered, struck out, missing or not readable, or a paper is the wrong one.
End with one line: DECISION: GO, DECISION: HOLD or DECISION: PERSON."""
THINK = "These are the three papers of one truck: tax invoice, e-way bill and lorry receipt.\n" + RULES + "\nFirst copy the values that must agree from each paper. " + END
VALUES = "These values were read from the three papers of one truck (null: not readable).\n{values}\n\n" + RULES + "\n" + END


def ask(model, images: list, prompt: str) -> str:
    from patram_orch.reader import _image_data_url
    content = [{"type": "image_url", "image_url": {"url": _image_data_url(str(p))}} for p in images] + [{"type": "text", "text": prompt}]
    r = model.client.chat.completions.create(model=model.model_id, temperature=0, max_tokens=2000, messages=[{"role": "user", "content": content}])
    return r.choices[0].message.content or ""


def decision(raw: str) -> str:
    """The last decision it wrote; an answer without one goes to a person."""
    found = re.findall(r"DECISION[^A-Za-z]*(GO|HOLD|PERSON)\b", raw.upper())
    return found[-1] if found else "PERSON"


def load(path: Path) -> dict:
    rows = map(json.loads, path.read_text(encoding="utf-8").splitlines()) if path.exists() else ()
    return {(r["case_id"], r["block"]): r["raw"] for r in rows}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", nargs="+", default=["layouts", "six"])
    ap.add_argument("--base-url")
    ap.add_argument("--model", default="auto")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--way", nargs="+", default=["think", "values"], choices=["think", "values"])
    a = ap.parse_args()
    for name in a.set:
        cases = [json.loads(x) for x in (HERE / name / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
        path, looks = HERE / "results" / f"baseline_{name}.jsonl", load(HERE / "results" / f"reads_{name}.jsonl")
        looks |= load(HERE / "results" / ("workflow6" if name == "layouts2" else "workflow5") / f"reads_{name}.jsonl")
        have = load(path)
        jobs = [(c, w) for w in a.way for c in cases if (c["case_id"], w) not in have]
        if a.base_url and jobs:
            from patram_orch.reader import PatramOpenAI
            model = PatramOpenAI(base_url=a.base_url, model_id=a.model)

            def one(job):
                c, way = job
                if way == "think":
                    return c["case_id"], way, ask(model, [HERE / name / f for f in c["files"].values() if f], THINK)
                got = {paper: E.parse(looks[c["case_id"], b]) for b, paper in (("e1", "invoice"), ("e2", "e-way bill"), ("e3", "lorry receipt"))}
                return c["case_id"], way, ask(model, [], VALUES.format(values=json.dumps(got, indent=1, ensure_ascii=False)))

            with ThreadPoolExecutor(a.workers) as pool, open(path, "a", encoding="utf-8", newline="\n") as fh:
                for i, way, raw in pool.map(one, jobs):
                    fh.write(json.dumps({"case_id": i, "block": way, "raw": raw}, ensure_ascii=False) + "\n")
                    fh.flush()
                    have[i, way] = raw
        print(f"\n{name}: Patram alone")
        word = {c["case_id"]: (re.search("GO|HOLD|PERSON", looks.get((c["case_id"], "alone"), "").upper()) or ["PERSON"])[0] for c in cases}
        if any((c["case_id"], "alone") in looks for c in cases):
            E.table("one word, one picture", word, cases)
        for way in a.way:
            done = [c for c in cases if (c["case_id"], way) in have]
            if done:
                E.table({"think": "full pages, step by step", "values": "its own values, step by step"}[way], {c["case_id"]: decision(have[c["case_id"], way]) for c in done}, done)


if __name__ == "__main__":
    main()

"""Reference run of the Track 1 workflow in code, with Patram, so results are reproducible.

It does what the Playground workflow does (Extract -> rules -> APPROVE / FLAG / REVIEW),
plus two comparisons for the write-up:
  baseline   Patram looks at the page and decides by itself (no rules)
  single     one Extract, then rules.py
  dual       two independent Extracts; if they disagree on any number or GSTIN, REVIEW;
             otherwise rules.py (the same "agree or abstain" idea as the Track 3 orchestrator)

Usage:
  python track1/run_reference.py --reader mock                 # pipeline test, no GPU
  python track1/run_reference.py --reader hf --dtype float16    # Patram via Transformers
  python track1/run_reference.py --reader vllm --base-url http://localhost:8000/v1
Results go to track1/results/<mode>.jsonl and are scored with score.py.
"""
from __future__ import annotations

import argparse
import copy
import json
import random
import re
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import rules  # noqa: E402
import score as scoring  # noqa: E402

CHECK_DATE = date(2026, 12, 18)


def extract_prompt(variant: str) -> str:
    body = (HERE / "extract_prompt.md").read_text(encoding="utf-8").split("\n", 2)[2]
    schema = (HERE / "invoice_schema.json").read_text(encoding="utf-8")
    extra = {"A": "", "B": "\nFirst look at every number on the page, then fill the JSON. Re-check each GSTIN character by character.\n"}[variant]
    return body + extra + "\nSchema:\n" + schema


BASELINE_PROMPT = (
    "You are checking one GST tax invoice for approval. Decide one of: APPROVE (everything is correct), "
    "FLAG (the invoice has an error: wrong line maths, totals, tax split, tax amount, GST rate or GSTIN), "
    "or REVIEW (a required value is missing or unreadable, or the page is not a tax invoice). Reply with one word: APPROVE, FLAG or REVIEW."
)


def first_object(text: str) -> dict | None:
    """The first JSON object in a model answer; anything written after it is ignored."""
    i = (text or "").find("{")
    try:
        return json.JSONDecoder().raw_decode(text, i)[0] if i >= 0 else None
    except json.JSONDecodeError:
        return None


def parse_json(text: str) -> dict | None:
    out = first_object(text)
    return None if out is None else rules.prepare(out)


class MockInvoiceReader:
    """Reads the gold fields, sometimes misreading one number or one GSTIN character. Pipeline test only."""

    def __init__(self, gold_by_image: dict, p_misread: float, seed: int):
        self.gold, self.p, self.rng = gold_by_image, p_misread, random.Random(seed)

    def generate(self, image: str, prompt: str) -> str:
        if prompt is BASELINE_PROMPT:
            return self.rng.choice(["APPROVE", "APPROVE", "FLAG"])
        f = copy.deepcopy(self.gold[image])
        if self.rng.random() < self.p:
            k = self.rng.choice(["taxable_value", "grand_total", "cgst", "igst", "supplier_gstin", "line"])
            if k == "supplier_gstin" and f.get(k):
                g = f[k]
                f[k] = g[:7] + ("8" if g[7] != "8" else "3") + g[8:]
            elif k == "line":
                f["line_items"][0]["amount"] = round(f["line_items"][0]["amount"] * 10, 2)
            elif f.get(k):
                f[k] = round(f[k] * 10, 2)
        return json.dumps(f)


def make_reader(a, cases):
    if a.reader == "mock":
        gold = {str(HERE / "cases" / c["image"]): c["gold_fields"] for c in cases}
        return MockInvoiceReader(gold, a.mock_misread, a.seed).generate
    from patram_orch.reader import PatramHF, PatramOpenAI
    if a.reader == "hf":
        r = PatramHF(dtype=a.dtype)
        return r._generate
    r = PatramOpenAI(base_url=a.base_url)
    return lambda image, prompt: r._chat(image, prompt, schema=False)


def key_view(f: dict) -> dict:
    keys = ["document_title", "invoice_number", "supplier_gstin", "buyer_gstin", "place_of_supply_state_code", "gst_rate_percent", "taxable_value",
            "cgst", "sgst", "igst", "round_off", "grand_total"]
    v = {k: f.get(k) for k in keys}
    v["lines"] = [(li.get("quantity"), li.get("rate"), li.get("amount")) for li in f.get("line_items") or []]
    return v


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reader", choices=["mock", "hf", "vllm"], default="mock")
    ap.add_argument("--base-url", default="http://localhost:8000/v1")
    ap.add_argument("--dtype", default="float16")
    ap.add_argument("--cases", default=str(HERE / "cases" / "cases.jsonl"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--mock-misread", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--out", default=str(HERE / "results"))
    a = ap.parse_args()

    cases = [json.loads(x) for x in Path(a.cases).read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.limit:
        cases = cases[: a.limit]
    gen = make_reader(a, cases)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = {"baseline": [], "single": [], "dual": []}
    reads = []
    t0 = time.time()
    for c in cases:
        img = str(Path(a.cases).parent / c["image"])
        fa = parse_json(gen(img, extract_prompt("A")))
        fb = parse_json(gen(img, extract_prompt("B")))
        reads.append((c, fa, fa is not None and fb is not None and key_view(fa) == key_view(fb)))
        if not a.no_baseline:
            word = re.search(r"APPROVE|FLAG|REVIEW", gen(img, BASELINE_PROMPT).upper())
            rows["baseline"].append({"case_id": c["case_id"], "decision": word.group(0) if word else "NONE",
                                     "failed_rules": []})
        print(f"{c['case_id']}: read", flush=True)
    # Rules run over the whole batch, so a repeated invoice (R10) is caught too.
    singles = rules.check_batch([fa or {} for _, fa, _ in reads], today=CHECK_DATE)
    for (c, fa, agree), res in zip(reads, singles):
        if fa is None:
            res = {"decision": "REVIEW", "failed_rules": [], "review_reasons": ["output was not valid JSON"]}
        rows["single"].append({"case_id": c["case_id"], **res, "fields": fa})
        dual = res if agree else {"decision": "REVIEW", "failed_rules": [], "review_reasons": ["two reads disagree"]}
        rows["dual"].append({"case_id": c["case_id"], **dual, "fields": fa})
        print(f"{c['case_id']}: expected {c['expected_decision']:7s} single {res['decision']:7s} dual {dual['decision']}")
    secs = (time.time() - t0) / max(1, len(cases))
    summary = {"reader": a.reader, "seconds_per_case": secs}
    if a.reader == "mock":
        print("\nMOCK READER: these numbers only test the pipeline. They say nothing about Patram.")
    for mode, rs in rows.items():
        if not rs:
            continue
        p = out / f"{mode}.jsonl"
        p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rs), encoding="utf-8")
        s = scoring.score(cases, scoring.load_results(p))
        s.pop("per_case")
        summary[mode] = s
        print(f"\n== {mode} ==  accuracy {100 * s['decision_accuracy']:.1f}%  silent approvals {s['silent_approvals']}"
              f"  wrong flags on clean {s['wrong_flags_on_clean']}")
    print(f"\nseconds per case (all reads): {secs:.1f}")
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

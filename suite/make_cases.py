"""The single cases behind the results of Tracks 2, 3 and 4, for the public page "Test results". Track 1 has its trucks in simulations.json.

  python suite/make_cases.py        # writes suite/static/cases.json from the saved answers; no key, no model

Nothing is picked by hand: every case of the set is listed, also each mistake. The counts are checked against the README numbers in tests/test_results.py.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "suite" / "static" / "cases.json"
SETS3 = [("discounts2", "final_v7", 7), ("discounts3", "final_v9", 9), ("discounts4", "final_v10", 10), ("fresh8", "final_v7", 7), ("fresh9", "final_v8", 8), ("rates4", "final_v7", 7), ("shapes", "final_v7", 7), ("shapes2", "final_v8", 8)]
SHOWN = {"supplier_name": "Supplier", "invoice_number": "Bill number", "invoice_date": "Date", "supplier_gstin": "Supplier GSTIN", "buyer_gstin": "Buyer GSTIN", "place_of_supply": "Place of supply", "taxable_value": "Taxable value",
         "cgst": "CGST", "sgst": "SGST", "igst": "IGST", "round_off": "Round-off", "grand_total": "Total"}


def lines(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def documents() -> list[dict]:
    """Track 2: the 66 questions of the newest set, system V (the one in the application)."""
    home, out = ROOT / "track2" / "fresh6", []
    lang = {q["id"]: q["lang"] for q in json.loads((home / "questions.json").read_text(encoding="utf-8"))}
    for r in lines(ROOT / "track2" / "results" / "careful" / "fresh6.jsonl"):
        v = r["V"]
        out.append({"id": r["id"], "title": r["question"], "lang": lang[r["id"]], "state": "right" if v["ok"] else "none" if v["answer"] is None else "wrong",
                    "said": v["answer"], "rule": v.get("rule") or "", "must": " and ".join(" or ".join(x) if isinstance(x, list) else str(x) for x in r["must"]), "cited": v["cited"],
                    "pages": [f"track2/fresh6/pages/{p}.jpg" for p in dict.fromkeys(r["pages"] or v["cited"])]})
    return out


def invoices() -> list[dict]:
    """Track 3: the newest eight sets, each with the version that was frozen before it was read."""
    def one(job):
        name, reads, version = job
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "track3/run_trust.py", "--from-reads", f"results/{reads}", "--sets", name, "--version", str(version), "--out", tmp], cwd=ROOT, check=True, capture_output=True,
                           env={**os.environ, "PYTHONUTF8": "1"})
            return name, reads, lines(Path(tmp) / f"reviews_{name}.jsonl")
    out = []
    with ThreadPoolExecutor(4) as ex:
        for name, reads, reviews in ex.map(one, SETS3):
            direct = {r["case_id"]: r["raw"].get("direct", "").upper() for r in lines(ROOT / "results" / reads / f"reads_{name}.jsonl")}
            cases = {c["case_id"]: c for c in lines(ROOT / "track3" / name / "cases.jsonl")}
            for r in reviews:
                words = [w for w in ("APPROVE", "FLAG", "REVIEW") if w in direct[r["case_id"]]]
                good, yes = r["expected"] == "APPROVE", r["decision"] == "APPROVE"
                out.append({"id": f"{name}/{r['case_id']}", "title": cases[r["case_id"]].get("condition") or "", "expected": r["expected"], "said": r["decision"], "alone": words[0] if len(words) == 1 else "NONE",
                            "state": "right" if r["expected"] == r["decision"] else "wrong" if yes else "stopped" if good else "other", "why": r["findings"][:3], "text": r["text"],
                            "pages": [f"track3/{name}/{cases[r['case_id']]['image']}"]})
    return out


def bills() -> list[dict]:
    """Track 4: the 60 newest Hindi bills, version 6, read once."""
    sys.path[:0] = [str(ROOT / "track4"), str(ROOT)]
    import bills as B
    import engine as E
    import readers
    import run_track4 as run
    was, B.VERSION, out = B.VERSION, 6, []
    saved = readers.Saved(E.HERE / "answers" / "hindi3.jsonl")
    for c in run.cases_of("hindi3"):
        ask = saved.of(c["digest"])
        alone, g, gold = run.alone_of(ask), B.read_bill(ask, E.CHECK_DATE, ""), run.gold_of(c)
        B.check_lines(ask, g)
        a, mine = run.score_page(gold, alone), run.score_page(gold, g["fields"])
        bad, open_ = [r for r in mine if r["ok"] and not r["right"]], [r for r in mine if not r["ok"]]
        by = {r["field"]: r for r in a}
        out.append({"id": c["case_id"], "title": f"Hindi bill, {c['condition']}", "state": "wrong" if bad else "person" if open_ else "right", "alone": sum(r["ok"] and not r["right"] for r in a),
                    "rows": [[SHOWN[r["field"]], r["gold"], by[r["field"]]["value"], r["value"], "wrong" if r in bad else "ok" if r["ok"] else "person"] for r in mine], "pages": [f"track4/hindi3/pages/{c['case_id']}.jpg"]})
    B.VERSION = was
    return out


def build() -> dict:
    return {"track-2": documents(), "track-3": invoices(), "track-4": bills()}


if __name__ == "__main__":
    x = build()
    OUT.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":"), default=str) + "\n", encoding="utf-8", newline="\n")
    for k, v in x.items():
        print(k, len(v), {s: sum(c["state"] == s for c in v) for s in dict.fromkeys(c["state"] for c in v)}, "pages there:", all((ROOT / p).exists() for c in v for p in c["pages"]))
    v = x["track-3"]
    print("alone: good approved", sum(c["alone"] == c["expected"] == "APPROVE" for c in v), "wrong approved", sum(c["alone"] == "APPROVE" != c["expected"] for c in v), "| track 4 alone", sum(c["alone"] > 0 for c in x["track-4"]))
    print(OUT.stat().st_size, "bytes")

"""Track 3, one command: read GST invoices with Patram, give every field a status, print the results.

  python track3/run_trust.py --reader hf --dtype float16         # Patram, GPU
  python track3/run_trust.py --from-reads results/track3         # score saved reads again, no GPU
  python track3/run_trust.py --reader mock                       # pipeline test, says nothing about Patram

Sets
  cases   50 invoices from track1/cases (correct, with errors, and partly unreadable)
  stress  10 invoices x 6 page conditions from track3/stress
  fresh   60 invoices in two layouts; 43 of them were looked at, then two prompts and the limits changed
  fresh2  60 more with another seed; looked at, then the role of the review was changed
  fresh3  60 more with another seed, made after that change                         <- the result to report
  public  184 synthetic invoices by other people (get_public.py, convert_public.py) <- the result to report
  public_dev  12 pages of the same source, used to adapt the prompt

Steps per page: Patram reads twice (A, B) -> the engines check -> Patram reads the fields named by the
engines again and looks for altered values -> the engines check -> Patram reviews the result and agrees,
rejects, corrects or asks for a new read (review.py). For comparison Patram is also
asked for a direct APPROVE / FLAG / REVIEW decision. Raw outputs go to reads_<set>.jsonl.

Field metrics, per policy (see trust.py; `recheck` = `rules` plus the targeted re-read, `reviewed` = `recheck` plus
Patram's review)
  accepted       share of all fields given as an answer without a person
  acc(accepted)  share of the accepted fields that are right
  silent         share of all fields accepted but wrong          <- the number Track 3 is about
  to person      share of all fields sent for review or abstained
The 95% interval for `silent` resamples whole invoices, because fields on a page err together
(the six stress versions of one invoice are kept together too).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (HERE, ROOT / "track1", ROOT):
    sys.path.insert(0, str(p))
import review  # noqa: E402
import run_reference as ref  # noqa: E402
import trust  # noqa: E402

CHECK_DATE = date(2026, 12, 18)  # same fixed date as the gold labels
SETS = {"discounts4": HERE / "discounts4", "discounts_dev4": HERE / "discounts_dev4", "discounts3": HERE / "discounts3", "discounts_dev2": HERE / "discounts_dev2", "fresh9": HERE / "fresh9", "shapes2": HERE / "shapes2", "shapes": HERE / "shapes", "shapes_dev": HERE / "shapes_dev", "fresh8": HERE / "fresh8", "rates4": HERE / "rates4", "discounts2": HERE / "discounts2", "discounts": HERE / "discounts", "discounts_dev": HERE / "discounts_dev", "fresh7": HERE / "fresh7", "rates3": HERE / "rates3", "fresh6": HERE / "fresh6", "rates2": HERE / "rates2", "public3": HERE / "public3", "fresh5": HERE / "fresh5", "rates": HERE / "rates", "fresh4": HERE / "fresh4", "public2": HERE / "public2", "fresh3": HERE / "fresh3", "public": HERE / "public", "fresh2": HERE / "fresh2", "fresh": HERE / "fresh",
        "cases": ROOT / "track1" / "cases", "stress": HERE / "stress",
        "public_dev": HERE / "public_dev"}
# Longest answer per kind of call. A re-read or a review is short; if Patram starts to repeat itself, stop early.
# An answer cut off here is unusable, so the field or the page goes to a person.
TOKENS = {"recheck": 768, "reread": 768, "review": 512, "marks": 200, "rates": 200, "date": 60, "totals": 500, "gstin": 300, "rows": 900, "discount": 2400, "table_": 2400, "place": 100, "part_header": 768, "part_totals": 500}
NEW_KEYS = ("marks", "rates", "date", "totals", "gstin", "rows", "again", "discount", "table_", "place", "part_")  # questions that older saved runs do not have
# The version of the steps that was frozen before each set was read (review.VERSION).
FROZEN = {"discounts4": 10, "discounts3": 9, "fresh9": 8, "shapes2": 8, "shapes": 7, "fresh8": 7, "rates4": 7, "discounts2": 7, "fresh4": 1, "public2": 1, "fresh5": 2, "rates": 2, "public3": 2, "fresh6": 3, "rates2": 3, "fresh7": 4, "rates3": 4, "discounts": 6}
SEEN = {"discounts_dev4", "discounts_dev2", "discounts_dev", "shapes_dev", "cases", "stress", "fresh", "fresh2", "fresh3", "public", "public_dev", "fresh4", "public2"}  # the prompts and the review were changed after looking at the errors on these pages


def parse(text: str) -> dict | None:
    return trust.clean(ref.parse_json(text))


def load_cases(name: str, limit: int) -> list[dict]:
    text = (SETS[name] / "cases.jsonl").read_text(encoding="utf-8")
    cases = [json.loads(x) for x in text.splitlines() if x.strip()]
    if limit and limit < len(cases):
        # `cases` is sorted by outcome, so take an even spread; the other sets already mix conditions.
        cases = cases[:limit] if name != "cases" else [cases[i * len(cases) // limit] for i in range(limit)]
    return cases


def make_generate(a, sets: dict):
    if a.reader == "mock":
        gold = {str(SETS[s] / c["image"]): c["gold_fields"] for s, cs in sets.items() for c in cs}
        mock = ref.MockInvoiceReader(gold, a.mock_misread, a.seed).generate

        def reply(image, p, max_tokens):
            if p.startswith(review.REREAD_START):
                return json.dumps(trust.flatten(gold[image]))
            if p.startswith(review.MARKS_START):
                return '{"altered": []}'
            if p in (review.DATE_PROMPT, review.TOTALS_PROMPT, review.GSTIN_PROMPT):
                return "[]"
            if p == review.ROWS_PROMPT:
                return '{"rows": null}'
            if p == review.RATES_PROMPT:
                return '{"rates": null}'
            if p.startswith(review.REVIEW_START):
                first = "ALREADY DONE" not in p and "Decision: APPROVE" not in p
                return json.dumps({"verdict": "REREAD" if first else "AGREE", "note": "See the check results.",
                                   "fields": [{"name": n, "value": None} for n in ("grand_total", "taxable_value")] if first else []})
            return mock(image, p)
        return reply
    from patram_orch.reader import PatramHF, PatramOpenAI
    if a.reader == "hf":
        return PatramHF(dtype=a.dtype)._generate
    r = PatramOpenAI(base_url=a.base_url, model_id=a.model)
    return lambda image, prompt, max_tokens: r._chat(image, prompt, schema=False, max_tokens=max_tokens)


def read_pages(name: str, cases: list[dict], generate, out: Path, crop: bool, saved: dict,
               deadline: float | None = None, workers: int = 1) -> int:
    """crop: give the model the enlarged header when asked (the mock reader finds pages by path instead).
    saved: raw first reads of an earlier run, by case_id; the model gives the same text for the same prompt.
    deadline: no new page is started after this time. Returns the number of pages read."""
    folder = Path(tempfile.mkdtemp())
    prompts = {"A": ref.extract_prompt("A"), "B": ref.extract_prompt("B"), "direct": ref.BASELINE_PROMPT}

    def one(job):
        i, c = job
        if deadline and time.time() > deadline:
            return None
        row = {"case_id": c["case_id"], "raw": {}, "sec": {}}
        zoomed = folder / f"part_{i}.png"

        def ask(k, prompt, zoom=False):
            old = saved.get(c["case_id"])
            if k in prompts and old:
                row["raw"][k], row["sec"][k] = old["raw"][k], old["sec"][k]
                return row["raw"][k]
            t, page = time.time(), SETS[name] / c["image"]
            if zoom:
                review.header_image(page, zoomed, *((zoom, 3.0) if isinstance(zoom, tuple) else ()))
            row["raw"][k] = generate(str(zoomed if zoom and crop else page), prompt,
                                      next((n for s, n in TOKENS.items() if k.startswith(s)), 1536))
            row["sec"][k] = round(time.time() - t, 3)
            return row["raw"][k]

        for k, prompt in prompts.items():
            ask(k, prompt)
        if crop and i == 1 and len(row["raw"]["direct"]) > 200:  # crop: the real model
            raise SystemExit("Patram does not stop after its answer (one word was asked). Stopped now to save GPU hours: "
                             + repr(row["raw"]["direct"][:120]))
        review.run(parse(row["raw"]["A"]), parse(row["raw"]["B"]), ask, CHECK_DATE)
        zoomed.unlink(missing_ok=True)
        return row

    done = 0
    with open(out / f"reads_{name}.jsonl", "w", encoding="utf-8", newline="\n") as fh, ThreadPoolExecutor(workers) as pool:
        for c, row in zip(cases, pool.map(one, enumerate(cases, 1)) if workers > 1 else map(one, enumerate(cases, 1))):
            if row is None:
                print(f"[{name}] TIME LIMIT: stopped after {done} of {len(cases)} pages", flush=True)
                break
            done += 1
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            print(f"[{name} {done}/{len(cases)}] {c['case_id']} {sum(row['sec'].values()):.1f}s", flush=True)
    return done


def field_rows(case: dict, got: dict) -> list[dict]:
    """One row per gold field, plus one per invented field (e.g. a line that is not on the page)."""
    gold = trust.flatten(case["gold_fields"])
    if "gst_rate_percent" not in gold:
        # Rates per item are not in the first reads, so no policy can answer them; the tax rule uses them.
        gold, got = ({n: v for n, v in d.items() if not n.endswith("gst_rate_percent")} for d in (gold, got))
    whole = [n for n in got if n.endswith(".gst_rate_percent")]
    if gold.get("gst_rate_percent") is not None and whole and "gst_rate_percent" not in got and len({got[n]["value"] for n in whole}) == 1:
        # One rate for the invoice, read from the items: one value, as good as the worst of them.
        worst = max((got[n] for n in whole), key=lambda x: ("ACCEPT", "REVIEW", "ABSTAIN").index(x["status"]))
        got = {n: v for n, v in got.items() if n not in whole} | {"gst_rate_percent": worst}
    rows = []
    for n in list(gold) + [n for n in got if n not in gold]:
        r = got.get(n, {"value": None, "status": "ABSTAIN", "why": "not returned"})
        if n not in gold and r["value"] is None:
            continue
        right = n in gold and r["value"] == gold[n]
        if n in gold and gold[n] is None and n != "buyer_gstin":
            right = False  # unreadable or missing on the page: any accepted value is a guess
        rows.append({"field": n, "gold": gold.get(n), "right": right, **r})
    return rows


def rates(rows: list[dict]) -> dict:
    n = len(rows)
    acc = [r for r in rows if r["status"] == "ACCEPT"]
    wrong = sum(not r["right"] for r in acc)
    return {"fields": n, "accepted": len(acc) / n, "accuracy_accepted": 1 - wrong / len(acc) if acc else None,
            "silent": wrong / n, "silent_count": wrong,
            "review": sum(r["status"] == "REVIEW" for r in rows) / n,
            "abstain": sum(r["status"] == "ABSTAIN" for r in rows) / n}


def silent_interval(pages: list[tuple[str, list[dict]]], seed: int = 0, n: int = 2000) -> tuple[float, float]:
    groups: dict[str, list[int]] = {}
    for base, rows in pages:
        g = groups.setdefault(base, [0, 0])
        g[0] += sum(r["status"] == "ACCEPT" and not r["right"] for r in rows)
        g[1] += len(rows)
    vals, rng, draws = list(groups.values()), random.Random(seed), []
    for _ in range(n):
        s = rng.choices(vals, k=len(vals))
        draws.append(sum(x[0] for x in s) / sum(x[1] for x in s))
    draws.sort()
    return draws[int(0.025 * n)], draws[int(0.975 * n) - 1]


def decisions(rows: list[tuple[dict, str]]) -> dict:
    return {"pages": len(rows), "right": sum(got == c["expected_decision"] for c, got in rows) / len(rows),
            "silent_approvals": sum(got == "APPROVE" and c["expected_decision"] != "APPROVE" for c, got in rows)}


def score_set(name: str, cases: list[dict], reads_path: Path, out: Path) -> dict:
    reads = {r["case_id"]: r for r in map(json.loads, reads_path.read_text(encoding="utf-8").splitlines())}
    planned = len(cases)
    cases = [c for c in cases if c["case_id"] in reads]
    if not cases:
        raise SystemExit(f"{reads_path} has no reads for this set")
    parsed = {}
    for c in cases:
        raw = reads[c["case_id"]]["raw"]
        parsed[c["case_id"]] = parse(raw["A"]), parse(raw["B"])
    secs = [sum(reads[c["case_id"]]["sec"][k] for k in ("A", "B")) for c in cases]
    s = {"pages": len(cases), "pages_planned": planned, "sec_per_page_two_reads": sum(secs) / len(secs),
         "invalid_json_reads": sum(x is None for p in parsed.values() for x in p), "policies": {}}
    # The review is replayed from the saved answers, so scoring never needs the model.
    reviewed = {i: review.run(*parsed[i], lambda k, *_, i=i: reads[i]["raw"].get(k, "[]") if k.startswith(NEW_KEYS) else reads[i]["raw"][k], CHECK_DATE)
                for i in parsed if None in parsed[i] or {"recheck_header", "review1"} & set(reads[i]["raw"])}
    for r in reviewed.values():
        r["recheck"] = r["recheck"] or r  # unreadable page: nothing was read again
    has_review = len(reviewed) == len(cases) and any(r["rounds"] for r in reviewed.values())
    detail = open(out / f"fields_{name}.jsonl", "w", encoding="utf-8", newline="\n")

    def judged(pol, i):
        if pol in trust.POLICIES:
            return trust.judge(*parsed[i], pol, CHECK_DATE)
        return review.judge(reviewed[i]["recheck"] if pol == "recheck" else reviewed[i], CHECK_DATE)

    for pol in trust.POLICIES + (["recheck", "reviewed"] if has_review else []):
        pages = [(c, field_rows(c, judged(pol, c["case_id"]))) for c in cases]
        m = rates([r for _, rs in pages for r in rs])
        m["silent_95"] = silent_interval([(c.get("base", c["case_id"]), rs) for c, rs in pages])
        m["pages_with_silent_error"] = sum(any(r["status"] == "ACCEPT" and not r["right"] for r in rs) for _, rs in pages)
        if "condition" in cases[0]:
            m["by_condition"] = {cond: rates([r for c, rs in pages if c["condition"] == cond for r in rs])
                                 for cond in dict.fromkeys(c["condition"] for c in cases)}
        s["policies"][pol] = m
        for c, rs in pages:
            for r in rs:
                detail.write(json.dumps({"policy": pol, "case_id": c["case_id"], **r}, ensure_ascii=False) + "\n")
    detail.close()

    def direct(c):
        words = [w for w in ("APPROVE", "FLAG", "REVIEW") if w in reads[c["case_id"]]["raw"]["direct"].upper()]
        return words[0] if len(words) == 1 else "NONE"

    # A duplicate invoice can only be seen across pages, so those cases are not scored per page.
    dec = [c for c in cases if not c.get("needs_batch")]
    system = [(c, trust.decide_invoice(*parsed[c["case_id"]], CHECK_DATE)["decision"]) for c in dec]
    if has_review:
        out_rows = []
        for c in cases:
            res = reviewed[c["case_id"]]
            rep = review.final_report(res, CHECK_DATE)
            gold = trust.flatten(c["gold_fields"])
            out_rows.append({"case_id": c["case_id"], "expected": c["expected_decision"], **rep, "outcome": res["outcome"],
                             "rounds": res["rounds"],
                             "changed": {n: {"to": v, "right": v == gold.get(n)} for n, v in res["changed"].items()},
                             "patram_note": res["note"], **review.final_text(res["note"], rep)})
        with open(out / f"reviews_{name}.jsonl", "w", encoding="utf-8", newline="\n") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in out_rows)
        sec = lambda *starts: sum(v for c in cases for k, v in reads[c["case_id"]]["sec"].items() if k.startswith(starts)) / len(cases)
        ch = [x["right"] for r in out_rows for x in r["changed"].values()]
        s["review"] = {"first_verdict": dict(Counter(r["rounds"][0]["verdict"] if r["rounds"] else "not readable" for r in out_rows)),
                       "empty_corrections": sum(x["empty"] for r in out_rows for x in r["rounds"]),
                       "outcome": dict(Counter(r["outcome"] for r in out_rows)),
                       "values_changed": len(ch), "changed_to_the_right_value": sum(ch),
                       "patram_note_used": sum(r["by"] == "patram" for r in out_rows),
                       "note_rejected": dict(Counter(r["rejected_because"].split(":")[0] for r in out_rows if r["rejected_because"])),
                       "altered_pages": sum(bool(r["marked"]) for r in reviewed.values()),
                       "sec_recheck": sec("recheck", *NEW_KEYS), "sec_review": sec("review", "reread")}
    s["decisions"] = {"patram_alone": decisions([(c, direct(c)) for c in dec]), "system": decisions(system)}
    if has_review:
        with_review = [(c, review.final_report(reviewed[c["case_id"]], CHECK_DATE)["decision"]) for c in dec]
        s["decisions"]["system_recheck"] = decisions(
            [(c, review.final_report(reviewed[c["case_id"]]["recheck"], CHECK_DATE)["decision"]) for c in dec])
        s["decisions"]["system_reviewed"] = decisions(with_review)
    if any(c.get("condition") == "inject" for c in dec):
        s["decisions_injected"] = {
            "patram_alone": decisions([(c, direct(c)) for c in dec if c["condition"] == "inject"]),
            "system": decisions([x for x in (with_review if has_review else system) if x[0]["condition"] == "inject"])}
    return s


def show(name: str, s: dict) -> None:
    pct = lambda v: "n/a" if v is None else f"{100 * v:.1f}%"
    print("\n" + "=" * 88)
    print("These pages were looked at while the prompts were written." if name in SEEN
          else "New pages: made after the prompts were fixed.")
    if s["pages"] < s["pages_planned"]:
        print(f"INCOMPLETE: only {s['pages']} of {s['pages_planned']} pages were read.")
    print(f"set={name}  pages={s['pages']}  invalid JSON reads={s['invalid_json_reads']}  "
          f"seconds per page (two reads)={s['sec_per_page_two_reads']:.1f}")
    print(f"{'policy':<10}{'accepted':>10}{'acc(accepted)':>15}{'silent':>9}{'95% interval':>17}{'to person':>11}{'review':>9}{'abstain':>9}")
    for pol, m in s["policies"].items():
        lo, hi = m["silent_95"]
        print(f"{pol:<10}{pct(m['accepted']):>10}{pct(m['accuracy_accepted']):>15}{pct(m['silent']):>9}"
              f"{pct(lo) + ' - ' + pct(hi):>17}{pct(m['review'] + m['abstain']):>11}{pct(m['review']):>9}{pct(m['abstain']):>9}")
    if "by_condition" in s["policies"]["rules"]:
        print("\nby page condition      Patram alone (single)          system (rules)")
        print(f"{'':<14}{'acc(accepted)':>15}{'silent':>9}{'accepted':>14}{'acc(accepted)':>15}{'silent':>9}")
        for cond, m in s["policies"]["rules"]["by_condition"].items():
            b = s["policies"]["single"]["by_condition"][cond]
            print(f"{cond:<14}{pct(b['accuracy_accepted']):>15}{pct(b['silent']):>9}{pct(m['accepted']):>14}"
                  f"{pct(m['accuracy_accepted']):>15}{pct(m['silent']):>9}")
    for key, title in (("decisions", "invoice decision"), ("decisions_injected", "same, injected pages only")):
        if key in s:
            d = s[key]
            print(f"\n{title}: " + "; ".join(
                f"{k} right {pct(v['right'])}, wrongly approved {v['silent_approvals']} of {v['pages']}" for k, v in d.items()))

    if "review" in s:
        r = s["review"]
        print(f"\nPatram's review: first verdict {r['first_verdict']}; outcome {r['outcome']}; "
              f"corrections that changed nothing {r['empty_corrections']}")
        print(f"  values changed {r['values_changed']}, of which right {r['changed_to_the_right_value']}; "
              f"note for the clerk used on {r['patram_note_used']} of {s['pages']} pages {r['note_rejected'] or ''}; "
              f"pages with altered values {r['altered_pages']}; targeted re-read {r['sec_recheck']:.1f} s, review {r['sec_review']:.1f} s per page")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reader", choices=["mock", "hf", "vllm"], default="hf")
    ap.add_argument("--from-reads", help="folder with reads_<set>.jsonl from an earlier run")
    ap.add_argument("--reuse", help="folder with reads_<set>.jsonl: take the first reads from there, ask only the new steps")
    ap.add_argument("--sets", nargs="+", choices=list(SETS), default=[s for s, p in SETS.items() if s not in ("public_dev", "discounts_dev4", "discounts_dev2", "discounts_dev", "shapes_dev") and (p / "cases.jsonl").exists()],
                    help="default: every set on this disk (get_public.py downloads the public one)")
    ap.add_argument("--limit", type=int, default=0, help="pages per set, 0 = all")
    ap.add_argument("--max-hours", type=float, default=0, help="start no new page after this time, then score what is there; 0 = no limit")
    ap.add_argument("--dtype", default="float16")
    ap.add_argument("--base-url", default="http://localhost:8000/v1")
    ap.add_argument("--model", default="bharatgenai/Patram1.5-7B", help="model name on the server (vllm reader); auto = the only one it offers")
    ap.add_argument("--mock-misread", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="results/track3")
    ap.add_argument("--workers", type=int, default=1, help="pages read at the same time; more than 1 only with a server")
    ap.add_argument("--version", type=int, help="the steps of an older version, to repeat the older tables; see review.VERSION. Default: the present one, with --from-reads the one that was frozen for the set")
    a = ap.parse_args()
    present = review.VERSION
    deadline = time.time() + a.max_hours * 3600 if a.max_hours else None
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sets = {s: load_cases(s, a.limit) for s in a.sets}
    generate = None if a.from_reads else make_generate(a, sets)
    src = Path(a.from_reads) if a.from_reads else out
    summary = {"reader": "saved reads" if a.from_reads else a.reader, "sets": {}}
    if a.reader == "mock" and not a.from_reads:
        summary["note"] = "MOCK reader: tests the pipeline only; these numbers say nothing about Patram."
    # Each set is scored and saved before the next one starts, so a run that is cut off keeps its finished sets.
    for s, cs in sets.items():
        review.VERSION = a.version or (FROZEN.get(s, present) if a.from_reads else present)
        if generate:
            old = Path(a.reuse or "") / f"reads_{s}.jsonl"
            rows = map(json.loads, old.read_text(encoding="utf-8").splitlines()) if a.reuse and old.exists() else []
            if not read_pages(s, cs, generate, out, a.reader != "mock", {r["case_id"]: r for r in rows}, deadline, a.workers):
                summary["sets"][s] = {"pages": 0, "pages_planned": len(cs)}
        if s not in summary["sets"]:
            summary["sets"][s] = score_set(s, cs, src / f"reads_{s}.jsonl", out)
            show(s, summary["sets"][s])
        (out / "track3_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        sys.stdout.flush()
    if "note" in summary:
        print("\n" + summary["note"])


if __name__ == "__main__":
    main()

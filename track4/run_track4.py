"""Track 4, one command: all numbers of the product, from saved Patram answers. No key, no GPU, no network.

  python track4/run_track4.py                       # test sets, prints tables, writes track4/results/track4.json
  python track4/run_track4.py --version 1           # the older tables
  python track4/run_track4.py --sets public_dev fresh --errors

Systems, on the same pages and the same first answer:
  alone    Patram copies the fields once and every value is taken over (the baseline)
  bills    this product: checks in code, a second look at the header, one more question only where a check fails
  track3   the Track 3 pipeline (two full reads, re-reads, review), for comparison, if its saved answers are there

  right    the value offered is what is printed        accepted  taken over without a person
  silent   accepted but wrong, over all fields         touch     fields per bill a person must look at
95% intervals resample whole pages.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
from collections import Counter
from pathlib import Path

import bills as B
import books
import collect
import engine as E
import readers

TEST = {7: ["hindi3"], 6: ["hindi3"], 5: ["hindi2", "public2", "own2", "rates5"], 4: ["hindi"], 3: ["public3", "fresh5", "rates"], 2: ["public3", "fresh5", "rates"], 1: ["public", "fresh3"]}  # the pages each version was tested on
TRACK3_READS = {"public": "final_public/reads_public.jsonl", "fresh3": "final_fresh3/reads_fresh3.jsonl"}
TARGET = {"thermal": "thermal receipt", "handwritten": "handwritten-style bill book", "classic": "printed, ruled", "minimal": "printed, plain"}
# Seconds of work: (low, middle, high). Assumptions, not measured with real users; see README.
WORK = {"type_field": (4, 7, 10), "open_bill": (8, 12, 20),              # typing everything
        "photo": (5, 8, 15), "glance": (3, 6, 12), "confirm": (2, 4, 7), "fix": (6, 10, 16), "rows": (15, 30, 60)}  # with the app


def gold_of(c: dict) -> dict:
    g = c["gold_fields"]
    out = {n: g.get(n) for n in B.FIELDS if n != "place_of_supply"}
    out["place_of_supply"] = g["place_of_supply_state_code"]
    return out


def same(n: str, x, y) -> bool:
    if x is None or y is None:
        return x is None and y is None
    if n == "supplier_name":  # upper case, points and a missing addition at the end do not matter, for no system
        a, b = sorted((B._name(x), B._name(y)), key=len)
        return a == b or (len(a) >= 8 and b.startswith(a))
    return E.norm(n, x) == E.norm(n, y)


def score_page(gold: dict, got: dict) -> list[dict]:
    """got: {field: {"value", "status"}}. A value that cannot be read on the page has gold None: any accepted value is a guess."""
    out = []
    for n, y in gold.items():
        if n in got:
            f = got[n]
            readable = y is not None or n == "buyer_gstin"
            out.append({"field": n, "right": readable and same(n, f["value"], y), "ok": f["status"] == "ok", "gold": y, **f})
    return out


def interval(pages: list[list[dict]], f, seed=0, n=2000) -> tuple[float, float]:
    rng, draws = random.Random(seed), []
    stats = [f(p) for p in pages]
    for _ in range(n):
        s = rng.choices(stats, k=len(stats))
        draws.append(sum(a for a, _ in s) / sum(b for _, b in s))
    draws.sort()
    return draws[int(0.025 * n)], draws[int(0.975 * n) - 1]


def exact(k: int, n: int) -> tuple[float, float]:
    """Exact 95% interval (Clopper-Pearson) for k of n bills; unlike resampling it is not zero wide when k is 0."""
    def solve(f):  # f falls from 1 to 0 as p grows
        lo, hi = 0.0, 1.0
        for _ in range(50):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) > 0.025 else (lo, mid)
        return lo

    def at_most(k, p):
        return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))
    return (0.0 if k == 0 else 1 - solve(lambda q: 1 - at_most(k - 1, 1 - q))), (1.0 if k == n else solve(lambda p: at_most(k, p)))


def faults(cases: list[dict], got: list[dict]) -> dict:
    """Bills with a printed error (or an unreadable part): does the app stop them? A wrong quantity x price needs check_lines()."""
    out = {"faulty": 0, "stopped": 0, "missed": [], "good": 0, "good_stopped": 0}
    for c, g in zip(cases, got):
        gold, rules = gold_of(c), [r for r in c["expected_failed_rules"]]
        bad = bool(rules) or any(gold[n] is None for n in B.FIELDS if n != "buyer_gstin")
        stopped = bool(B.problems(B.values(g), g["items"], E.CHECK_DATE)) or any(f["status"] != "ok" for f in g["fields"].values())
        out["faulty"] += bad
        out["stopped"] += bad and stopped
        out["good"] += not bad
        out["good_stopped"] += stopped and not bad
        if bad and not stopped:
            out["missed"].append(f"{c['case_id']} {'/'.join(rules)}")
    return out


def summary(pages: list[list[dict]]) -> dict:
    rows = [r for p in pages for r in p]
    acc = [r for r in rows if r["ok"]]
    silent = sum(not r["right"] for r in acc)
    return {"pages": len(pages), "fields": len(rows), "right": sum(r["right"] for r in rows) / len(rows), "accepted": len(acc) / len(rows),
            "right_of_accepted": (len(acc) - silent) / len(acc) if acc else None, "silent": silent / len(rows), "silent_count": silent,
            "silent_95": interval(pages, lambda p: (sum(r["ok"] and not r["right"] for r in p), len(p))),
            "pages_with_silent": (bad := sum(any(r["ok"] and not r["right"] for r in p) for p in pages)), "pages_with_silent_95": exact(bad, len(pages)),
            "touch": (len(rows) - len(acc)) / len(pages), "touch_95": interval(pages, lambda p: (sum(not r["ok"] for r in p), 1)),
            "pages_without_touch": sum(all(r["ok"] for r in p) for p in pages) / len(pages)}


def minutes(pages: list[list[dict]], rows_to_fix: int = 0) -> dict:
    """Minutes per 100 bills. low/high combine the assumptions in the way that is worst / best for the app."""
    n = len(pages)
    rows = rows_to_fix / n  # bills on which a person must also correct the item rows to get the split by rate
    confirm = sum(not r["ok"] and r["right"] for p in pages for r in p) / n
    fix = sum(not r["ok"] and not r["right"] for p in pages for r in p) / n
    typed = lambda i: 100 / 60 * (WORK["open_bill"][i] + len(B.FIELDS) * WORK["type_field"][i])
    app = lambda i: 100 / 60 * (WORK["photo"][i] + WORK["glance"][i] + confirm * WORK["confirm"][i] + fix * WORK["fix"][i] + rows * WORK["rows"][i])
    return {"confirm_per_bill": confirm, "fix_per_bill": fix, "rows_per_bill": rows, "typing": [typed(i) for i in range(3)], "app": [app(i) for i in range(3)],
            "saved_middle": 1 - app(1) / typed(1), "saved_worst": 1 - app(2) / typed(0), "saved_best": 1 - app(0) / typed(2)}


def register_check(cases: list[dict], pages: list[list[dict]], got: list[dict], person: bool) -> dict:
    """Doubtful fields are set right, accepted fields stay. Is the register then right?

    person: the app also shows the bills it cannot split by GST rate, and a person corrects the item rows of those."""
    def groups(rows):
        out = Counter()
        for r in rows:
            for k in ("taxable", *B.TAXES):
                out[r["month"], r["rate"], k] += r[k]
        return out

    mine, true, bad_rows, no_split, faulty = [], [], 0, 0, 0
    for i, (c, p, g) in enumerate(zip(cases, pages, got)):
        gold = gold_of(c)
        lines = c["gold_fields"]["line_items"]
        per_line = lines and all(x.get("gst_rate_percent") is not None for x in lines)
        rate = None if per_line else c["gold_fields"].get("gst_rate_percent")
        if any(gold[k] is None for k in B.AMOUNTS) or gold["invoice_date"] is None:
            continue  # no true row exists for this page
        v = {r["field"]: r["value"] if r["ok"] else r["gold"] for r in p}
        if set(c["expected_failed_rules"]) - {"R1_SUPPLIER_GSTIN", "R2_BUYER_GSTIN", "R3_LINE_MATH", "R9_DATE"}:
            faulty += 1  # the bill contradicts itself, so there is no true split by rate; its credit is on hold
            continue
        truth_items = [[x["amount"], x["gst_rate_percent"] if per_line else rate] for x in lines]
        unsplit = B.rate_split(v, g["items"])[0] is None
        no_split += unsplit
        a = books.lines({"id": i, "values": v, "items": truth_items if unsplit and person else g["items"], "itc": "claim", "itc_why": []})
        b = books.lines({"id": i, "values": gold, "items": truth_items, "itc": "claim", "itc_why": []})
        mine, true = mine + a, true + b
        identity = ("supplier_gstin", "buyer_gstin", "invoice_number", "invoice_date")
        bad_rows += groups(a) != groups(b) or any(not same(n, v[n], gold[n]) for n in identity)
    m, t = groups(mine), groups(true)
    cells = set(m) | set(t)
    tot = lambda g, ks: sum(v for (_, _, k), v in g.items() if k in ks)
    return {"bills": len({r["id"] for r in true}), "bills_with_a_wrong_line": bad_rows, "bills_without_rate_split": no_split, "left_out_faulty": faulty,
            "cells": len(cells), "cells_right": sum(abs(m[c] - t[c]) < 0.05 for c in cells),
            "taxable_true": tot(t, ["taxable"]), "taxable_error": tot(m, ["taxable"]) - tot(t, ["taxable"]),
            "tax_true": tot(t, B.TAXES), "tax_error": tot(m, B.TAXES) - tot(t, B.TAXES)}


def cases_of(name: str) -> list[dict]:
    """Labels and picture fingerprints of a set. They are kept in track4/answers/cases_<set>.jsonl, so scoring needs no download."""
    kept = E.HERE / "answers" / f"cases_{name}.jsonl"
    if not kept.exists():
        keys = ("case_id", "condition", "layout", "digits", "level", "expected_failed_rules", "gold_fields")
        rows = [{**{k: c[k] for k in keys if k in c}, "digest": readers.digest(c["path"])} for c in collect.load(name)]
        with open(kept, "w", encoding="utf-8", newline="\n") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    return [json.loads(x) for x in kept.read_text(encoding="utf-8").splitlines()]


def alone_of(ask) -> dict:
    raw = E.first_object(ask("read", B.READ_PROMPT, None)) or {}
    v = {"supplier_name": B._text(raw.get("supplier_name")), "invoice_number": B._text(raw.get("invoice_number")),
         "invoice_date": E.printed_date(raw.get("invoice_date") or ""), "place_of_supply": B._state(raw.get("place_of_supply_code")),
         "supplier_gstin": B._gstin(raw.get("supplier_gstin")), "buyer_gstin": B._gstin(raw.get("buyer_gstin"))}
    v.update({k: E.norm(k, raw.get(k)) for k in B.AMOUNTS})
    if raw:
        v.update({k: v[k] or 0.0 for k in (*B.TAXES, "round_off")})
    return {n: {"value": v[n], "status": "ok" if v[n] is not None or (n == "buyer_gstin" and raw) else "unread"} for n in B.FIELDS}


def run_set(name: str, show_errors: bool, no_lines: bool = False, own: bool = False) -> dict:
    saved = readers.Saved(E.HERE / "answers" / f"{name}.jsonl")
    planned = cases_of(name)
    cases, sys_pages, got, calls, out_chars, secs = [], {"alone": [], "bills": []}, [], [], [], []
    for c in planned:
        try:
            ask = saved.of(c["digest"])
            alone = alone_of(ask)
            g = B.read_bill(ask, E.CHECK_DATE, (c["gold_fields"].get("buyer_gstin") or "") if own else "")
            if not no_lines:
                B.check_lines(ask, g)
        except readers.NoSavedAnswer:
            continue
        cases.append(c)
        got.append(g)
        gold = gold_of(c)
        sys_pages["alone"].append(score_page(gold, alone))
        sys_pages["bills"].append(score_page(gold, g["fields"]))
        calls.append(len(ask.sec))
        secs.append(sum(ask.sec.values()))
        out_chars.append(ask.chars)
    if not cases:
        raise SystemExit(f"no saved answers for {name}")
    s = {"pages": len(cases), "pages_planned": len(planned), "calls_per_page": sum(calls) / len(calls),
         "calls": dict(sorted(Counter(calls).items())), "api_seconds_p50": st.median(secs), "answer_characters": sum(out_chars) / len(out_chars)}
    path, source = E.HERE / "answers" / f"track3_{name}.jsonl", E.ROOT / "results" / TRACK3_READS.get(name, "-")
    if not path.exists() and source.is_file():
        path.write_bytes(source.read_bytes())  # results/ is not part of the repository
    if path.exists():
        reads = {r["case_id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
        t3 = []
        for c in cases:
            if c["case_id"] in reads:
                _, full = E.track3_fields(reads[c["case_id"]]["raw"])
                f = {("place_of_supply" if n == "place_of_supply_state_code" else n):
                     {"value": x["value"], "status": {"ACCEPT": "ok", "REVIEW": "check"}.get(x["status"], "unread")} for n, x in full.items()}
                t3.append(score_page(gold_of(c), {n: f.get(n, {"value": None, "status": "unread"}) for n in B.FIELDS if n != "supplier_name"}))
        sys_pages["track3"] = t3
        r = [reads[c["case_id"]] for c in cases if c["case_id"] in reads]
        s["track3_calls_per_page"] = sum(len(x["sec"]) - ("direct" in x["sec"]) for x in r) / len(r)
        s["track3_answer_characters"] = sum(len(v) for x in r for k, v in x["raw"].items() if k != "direct") / len(r)
        s["track3_api_seconds_p50"] = st.median(sum(v for k, v in x["sec"].items() if k != "direct") for x in r)
        no_name = [[x for x in p if x["field"] != "supplier_name"] for p in sys_pages["bills"]]
        s["bills_without_supplier_name"] = summary(no_name)
    s["systems"] = {k: summary(p) for k, p in sys_pages.items()}
    s["fields"] = {n: {k: summary([[r for r in p if r["field"] == n] for p in sys_pages[k]]) for k in ("alone", "bills")} for n in B.FIELDS}
    s["groups"] = {}
    for key in ("layout", "level", "condition", "digits"):
        for val in dict.fromkeys(c.get(key) for c in cases if c.get(key)):
            at = [i for i, c in enumerate(cases) if c.get(key) == val]
            s["groups"][f"{key}={val}"] = {k: summary([sys_pages[k][i] for i in at]) for k in ("alone", "bills")}
    s["register"] = register_check(cases, sys_pages["bills"], got, True)
    s["work"] = minutes(sys_pages["bills"], s["register"]["bills_without_rate_split"])
    s["register_alone"] = register_check(cases, sys_pages["alone"], got, False)
    s["faults"] = faults(cases, got)
    s["reasons"] = dict(Counter(f"{r['field']}: {r['why']}" for p in sys_pages["bills"] for r in p if not r["ok"]).most_common())
    if show_errors:
        for c, p in zip(cases, sys_pages["bills"]):
            for r in p:
                if not r["ok"] or not r["right"]:
                    print(c["case_id"], c["condition"], c.get("level", ""), "SILENT" if r["ok"] else r["status"], r["field"],
                          "right" if r["right"] else f"gold {r['gold']}", "| read", r["value"], "| other", r.get("other"), "|", r.get("why"))
    return s


pct = lambda x: "n/a" if x is None else f"{100 * x:.1f}%"


def show(name: str, s: dict) -> None:
    print("\n" + "=" * 100)
    print(f"{name}: {s['pages']} of {s['pages_planned']} pages, {len(B.FIELDS)} register fields each")
    print(f"{'system':<9}{'right':>8}{'accepted':>10}{'right of accepted':>19}{'silent':>8}{'95% interval':>16}{'bills with one':>16}{'touch/bill':>12}{'95% interval':>14}{'no touch':>10}")
    for k, m in s["systems"].items():
        print(f"{k:<9}{pct(m['right']):>8}{pct(m['accepted']):>10}{pct(m['right_of_accepted']):>19}{pct(m['silent']):>8}"
              f"{pct(m['silent_95'][0]) + ' - ' + pct(m['silent_95'][1]):>16}{m['pages_with_silent']:>16}{m['touch']:>12.2f}"
              f"{m['touch_95'][0]:>8.2f} - {m['touch_95'][1]:.2f}{pct(m['pages_without_touch']):>10}")
    if "bills_without_supplier_name" in s:
        m = s["bills_without_supplier_name"]
        print(f"(track3 has no supplier name; bills on the same 11 fields: silent {pct(m['silent'])}, touch/bill {m['touch']:.2f})")
    for k in ("alone", "bills"):
        m = s["systems"][k]
        print(f"{k}: a wrong value got through on {m['pages_with_silent']} of {m['pages']} bills (exact 95% interval {pct(m['pages_with_silent_95'][0])} - {pct(m['pages_with_silent_95'][1])})")
    f = s["faults"]
    print(f"bills with a printed error or an unreadable part: {f['stopped']} of {f['faulty']} stopped for a person" + (f" (missed: {', '.join(f['missed'])})" if f["missed"] else "")
          + f"; correct bills: {f['good'] - f['good_stopped']} of {f['good']} went through without a person")
    print(f"\n{'field':<18}{'alone: right':>13}{'silent':>8}   {'bills: right':>13}{'silent':>8}{'to person':>11}")
    for n, m in s["fields"].items():
        print(f"{n:<18}{pct(m['alone']['right']):>13}{pct(m['alone']['silent']):>8}   {pct(m['bills']['right']):>13}{pct(m['bills']['silent']):>8}{pct(1 - m['bills']['accepted']):>11}")
    print(f"\n{'pages':<24}{'n':>4}{'alone silent':>14}{'bills silent':>14}{'touch/bill':>12}")
    for g, m in s["groups"].items():
        print(f"{g:<24}{m['bills']['pages']:>4}{pct(m['alone']['silent']):>14}{pct(m['bills']['silent']):>14}{m['bills']['touch']:>12.2f}")
    w = s["work"]
    print(f"\nWork per 100 bills (assumed seconds per action, low - middle - high): typing {' - '.join(f'{x:.0f}' for x in w['typing'])} min, "
          f"with the app {' - '.join(f'{x:.0f}' for x in w['app'])} min")
    print(f"  saved: middle {pct(w['saved_middle'])}, worst case for the app {pct(w['saved_worst'])}, best {pct(w['saved_best'])}; "
          f"per bill {w['confirm_per_bill']:.2f} fields to confirm, {w['fix_per_bill']:.2f} to correct, item rows on {w['rows_per_bill']:.2f}")
    for k, label in (("register", "app, doubtful fields and item rows set right by a person"), ("register_alone", "Patram alone, only empty fields filled in")):
        r = s[k]
        print(f"Register ({label}): {r['bills'] - r['bills_with_a_wrong_line']} of {r['bills']} bills entirely right ({r['bills_without_rate_split']} had item rows that give no split by rate; {r['left_out_faulty']} faulty bills left out); {r['cells_right']} of {r['cells']} "
              f"month x rate totals right; taxable value off by {r['taxable_error']:,.2f} of {r['taxable_true']:,.2f}; tax off by {r['tax_error']:,.2f} of {r['tax_true']:,.2f}")
    print(f"Patram calls per bill {s['calls_per_page']:.2f} {s['calls']}; hosted API seconds per bill (median) {s['api_seconds_p50']:.1f}"
          + (f"; Track 3 pipeline {s['track3_calls_per_page']:.1f} calls, {s['track3_api_seconds_p50']:.1f} s" if "track3_calls_per_page" in s else ""))
    print(f"Text Patram writes per bill: {s['answer_characters']:.0f} characters" + (f"; Track 3 pipeline {s['track3_answer_characters']:.0f}" if "track3_answer_characters" in s else ""))
    print("  (API seconds include the network and a shared server. They are not the speed or cost of a self-hosted model.)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", nargs="+", choices=list(collect.SETS), help="default: the test pages of the version")
    ap.add_argument("--errors", action="store_true", help="list every doubtful or wrong field")
    ap.add_argument("--version", type=int, choices=[1, 2, 3, 4, 5, 6, 7], default=2, help="2: the version that was frozen and tested; 1: the one before it; 3: with the repair made after the test; see VERSION in bills.py; 4: the Hindi bills; 5: the 288 bills of 26 December; 6: the 60 Hindi bills of 27 December; 7: with the repair made after that test, used in the app")
    ap.add_argument("--own", action="store_true", help="the shop has entered its own GSTIN")
    ap.add_argument("--out", help="default: track4/results/track4.json (other versions: track4_version<n>.json)")
    a = ap.parse_args()
    B.VERSION = a.version
    out = {"work_seconds_assumed": WORK, "sets": {}}
    for name in a.sets or TEST[a.version]:
        out["sets"][name] = run_set(name, a.errors, a.version == 1, a.own)
        show(name, out["sets"][name])
    bench = sorted((E.HERE / "results").glob("bench_*.json"))
    print("\nGPU speed and cost: " + (", ".join(p.name for p in bench) if bench else "NOT MEASURED YET (track4/bench_gpu.py has not run on a GPU)."))
    p = Path(a.out or E.HERE / "results" / ("track4.json" if a.version == 2 else f"track4_version{a.version}.json"))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("written:", p)


if __name__ == "__main__":
    main()

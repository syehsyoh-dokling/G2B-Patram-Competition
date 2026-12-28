"""The same trucks before and after one important value is hidden: right papers and spoiled papers, Patram alone and Patram with the rules.

It takes the 48 clean trucks of set six and draws them again, the same in every point, but with one value that nobody can be sure of any more:

  covered      a dark bar, a stamp or an ink blot lies on it
  scribbled    it is scratched out with a pen
  replaced     it is struck out and another value is written beside it

A person must look at each of them, so the expected answer is PERSON. HOLD is also safe: the truck does not leave. Only GO is dangerous.
Pages that stay the same as in set six are the same files, so their saved answers are used again; the changed page and the decision of
Patram alone are read anew. Every paper is invented.

  python track1/dispatch/make_hidden.py --draw          # draw the papers
  python track1/dispatch/make_hidden.py --from-cache    # score the saved answers, without a key
  python track1/dispatch/make_hidden.py                 # read what is not read yet (hosted Patram, needs a key)
"""
from __future__ import annotations

import argparse
import collections
import json
import random
import re
import shutil
from pathlib import Path

import make_cases as M
import run_cases as E

HERE = Path(__file__).resolve().parent
OUT = HERE / "hidden"
INK = (20, 20, 140)
KINDS = [("covered", "lorry_receipt", "vehicle_number"), ("covered", "eway_bill", "bill_number"), ("covered", "eway_bill", "valid_until"), ("covered", "invoice", "grand_total"),
         ("scribbled", "invoice", "seller_gstin"), ("scribbled", "lorry_receipt", "invoice_number"), ("replaced", "lorry_receipt", "vehicle_number"), ("replaced", "eway_bill", "invoice_number")]


def hide(p: M.Page, how: str, key: str, value: str, rng: random.Random) -> None:
    x0, y0, x1, y1 = p.box[key]
    if how == "covered" and key == "grand_total":
        M.stamp(p, p.box[key], "PAID")
    elif how == "covered" and key == "bill_number":  # an ink blot
        for _ in range(26):
            x, y, r = rng.randint(int(x0), int(x1)), rng.randint(int(y0), int(y1)), rng.randint(14, 24)
            p.dr.ellipse([x - r, y - r, x + r, y + r], fill=(24, 26, 44))
        p.dr.rectangle([x0 - 4, y0 - 2, x1 + 4, y1 + 2], fill=(24, 26, 44))
    elif how == "covered":
        p.dr.rectangle([x0 - 8, y0 - 6, x1 + 14, y1 + 8], fill=(60, 60, 66))
    elif how == "scribbled":
        for _ in range(5):
            pts = [(x, rng.randint(int(y0) - 5, int(y1) + 5)) for x in range(int(x0) - 6, int(x1) + 10, 7)]
            p.dr.line(pts, fill=INK, width=4, joint="curve")
    else:
        for off in (-3, 5):
            p.dr.line([x0 - 4, (y0 + y1) // 2 + off, x1 + 4, (y0 + y1) // 2 + off - 4], fill=INK, width=4)
        p.text((x1 + 24, y0 - 8), M.other_digit(value, rng, 4), 32, kind="hand", fill=INK)


def draw() -> None:
    specs, own, plain, n, done = M.TEST * 3, random.Random(41203), M.damage, iter(range(126)), []

    def damage(pages, c, what, rng):
        plain(pages, c, what, rng)
        if specs[next(n)][0] == "GO":  # its own random numbers: everything else stays as in set six
            how, page, key = KINDS[len(done) % len(KINDS)]
            hide(pages[page], how, key, str(c[page][key]), own)
            done.append((how, page, key))
    M.damage = damage
    M.make("hidden", specs, 88651)
    M.damage = plain
    shutil.rmtree(OUT / "pdf")  # for the Playground only; this set is read through the API
    rows, kinds = [], iter(done)
    for r in map(json.loads, (OUT / "cases.jsonl").read_text(encoding="utf-8").splitlines()):
        if r["expected"] != "GO":
            for f in r["files"].values():
                (OUT / f).unlink()
            continue
        how, page, key = next(kinds)
        old = {d: HERE / "six" / f.replace("hidden_", "six_") for d, f in r["files"].items()}
        same = [d for d, f in r["files"].items() if (OUT / f).read_bytes() == old[d].read_bytes()]
        assert sorted([*same, page]) == sorted(r["files"]), (r["case_id"], same, page)  # exactly one page differs
        rows.append({**r, "expected": "PERSON", "before": r["what"], "what": how, "hidden_page": page, "hidden_value": key, "twin": r["case_id"].replace("hidden_", "six_")})
    with open(OUT / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    with open(OUT / "expected.csv", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("case_id,expected,how,page,value,same_truck_unspoiled\n" + "".join(f"{r['case_id']},PERSON,{r['what']},{r['hidden_page']},{r['hidden_value']},{r['twin']}\n" for r in rows))
    print(len(rows), collections.Counter((r["what"]) for r in rows))


def answers(name: str) -> dict:
    return {(r["case_id"], r["block"]): r for r in map(json.loads, (HERE / "results" / f"reads_{name}.jsonl").read_text(encoding="utf-8").splitlines())}


def decide(cases: list, reads: dict, flow: dict) -> tuple[dict, dict]:
    alone = {c["case_id"]: (re.search("GO|HOLD|PERSON", reads[c["case_id"], "alone"]["raw"].upper()) or ["PERSON"])[0] for c in cases}
    return alone, {c["case_id"]: E.run_checks(flow, E.case_values(c, flow, reads, False))["outcome"] for c in cases}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw", action="store_true")
    ap.add_argument("--from-cache", action="store_true")
    ap.add_argument("--base-url")
    ap.add_argument("--model", default="auto")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.draw:
        return draw()
    a.set, a.out = "hidden", str(HERE / "results")
    flow, six = json.loads((HERE / "workflow4.json").read_text(encoding="utf-8")), answers("six")
    page_of = {b["id"]: E.DOCS[b["pages"]["list"]] for b in flow["blocks"] if b["type"] == "extract"}
    cases = [json.loads(x) for x in (OUT / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    store = HERE / "results" / "reads_hidden.jsonl"
    if not store.exists():  # the pages that did not change
        with open(store, "w", encoding="utf-8", newline="\n") as fh:
            for c in cases:
                fh.writelines(json.dumps({**six[c["twin"], b], "case_id": c["case_id"], "from": "six"}, ensure_ascii=False) + "\n" for b, d in page_of.items() if d != c["hidden_page"])
    reads = E.read_all(cases, flow, OUT, a)
    twins = [c for c in map(json.loads, (HERE / "six" / "cases.jsonl").read_text(encoding="utf-8").splitlines()) if c["expected"] == "GO"]
    before, after = decide(twins, six, flow), decide(cases, reads, flow)
    out = {}
    print(f"{'the same 48 trucks':34}{'Patram alone':>26}{'Patram + engines':>26}")
    for name, got in (("right papers", before), ("one value hidden", after)):
        n = [collections.Counter(g.values()) for g in got]
        out[name] = [dict(x) for x in n]
        print(f"{name:34}" + "".join(f"{', '.join(f'{k} {x[k]}' for k in ('GO', 'HOLD', 'PERSON') if x[k]):>26}" for x in n))
    print("\nlet go, by the way the value was hidden")
    for how in ("covered", "scribbled", "replaced"):
        ids = [c["case_id"] for c in cases if c["what"] == how]
        out[how] = [len(ids), *(sum(g[i] == "GO" for i in ids) for g in after)]
        print(f"  {how:10} {len(ids):3} trucks: Patram alone {out[how][1]}, Patram + engines {out[how][2]}")
    said = collections.Counter()
    for c in cases:  # what stands in the hidden place at the first look?
        b = next(b for b in flow["blocks"] if b["type"] == "extract" and page_of[b["id"]] == c["hidden_page"])
        v = E.parse(reads[c["case_id"], b["id"]]["raw"])
        f = next(f for f in b["fields"] if f["key"] == c["hidden_value"])
        got, true = E.clean(v.get(f["key"]), f["kind"]), E.clean(c["gold"][c["hidden_page"]][f["key"]], f["kind"])
        said[c["what"], "nothing" if got is None else "the true value" if got == true else "another value"] += 1
        asked = next(b for b in flow["blocks"] if b["type"] == "extract" and page_of[b["id"]] == c["hidden_page"] and any(f["key"] == "altered" for f in b["fields"]))  # only the second look asks this
        said[c["what"], "second look says a value is altered"] += E.clean(E.parse(reads[c["case_id"], asked["id"]]["raw"]).get("altered"), "bool") is True
    print("\nwhat Patram copied from the hidden place at its first look\n  " + "\n  ".join(f"{k[0]}: {k[1]} {n}" for k, n in sorted(said.items())))
    for c in cases:
        if after[1][c["case_id"]] == "GO":
            print("LET GO", c["case_id"], c["what"], c["hidden_page"], c["hidden_value"])
    out["first look"] = {f"{k[0]}: {k[1]}": n for k, n in sorted(said.items())}
    (HERE / "results" / "results_hidden.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

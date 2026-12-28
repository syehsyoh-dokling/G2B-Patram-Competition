"""Write workflow4.json: workflow3.json plus one short look at the codes alone, and a softer verdict on a doubtful GSTIN.

What still stopped clean trucks with three looks was nearly always a GSTIN with a lost double sign. Two more Extract blocks therefore ask for nothing but the
GSTINs (and the e-way bill number). A reading that two of the four looks share and that has its full form (check digit, 12 digits) counts first.

A GSTIN with a wrong check digit accuses the seller, so it must be sure: the truck is held only if invoice and e-way bill show the same wrong GSTIN, or two
different GSTINs that are both valid. Otherwise one of them was misread, and a person looks at it.

One exception needs nobody: Patram read 14 characters on the e-way bill, and they are the valid GSTIN of the invoice with one sign left out. The e-way bill portal
prints only whole GSTINs, so the sign was lost in reading. The other way round this does not hold: an invoice is typed by the seller and can really lack a sign.

Usage: python track1/dispatch/build_workflow4.py
"""
from __future__ import annotations

import json
from itertools import combinations

import build_workflow as two
import build_workflow3 as three

EVERY = "every character, also when the same one stands there twice or three times in a row"
CODES = {
    "e10": ("Invoice, codes only", "d1", [("seller_gstin", "code", "GSTIN of the seller; " + EVERY), ("buyer_gstin", "code", "GSTIN of the buyer; " + EVERY)]),
    "e11": ("E-way bill, codes only", "d2", [("bill_number", "code", "e-way bill number; " + EVERY), ("seller_gstin", "code", "GSTIN of the supplier; " + EVERY),
                                             ("buyer_gstin", "code", "GSTIN of the recipient; " + EVERY)]),
}
FOURTH = {f"{b}.{k}": f"{i}.{k}" for i, b in (("e10", "e1"), ("e11", "e2")) for k, _, _ in CODES[i][2]}
SAME = "Same {} GSTIN on invoice and e-way bill"
DIGIT = "{} GSTIN has a right check digit"


def shared(ref: str) -> str:
    """The first of these that exists: a reading in its full form that two of the four looks share; one that two looks at another paper read as well; one in its
    full form that another paper shows; a reading of full length that two looks share, right or wrong; any that two looks share; the first look.
    An e-way bill number has no check digit, so for it the other paper is asked before the majority."""
    x, y, z = three.looks(ref)
    w = FOURTH[ref]
    pairs = list(combinations((x, y, z, w), 2))
    a, b, c = three.looks(three.OTHER[ref])
    twice = f"({a} == {b} || {a} == {c})", f"({b} == {c})"
    full = [(f"{p} == {q} && {three.full(p)}", p) for p, q in pairs]
    strong = [(f"{three.full(v)} && ({v} == {a} && {twice[0]} || {v} == {b} && {twice[1]})", v) for v in (z, w)]
    steps = [*full, *strong] if ref.endswith("gstin") else [*strong, *full]
    steps += [(three.confirmed(v, ref), v) for v in (z, w, y)]
    if ref.endswith("gstin"):
        steps += [(f"{p} == {q} && mid({p}, 15, 1) != \"\"", p) for p, q in pairs]
    steps += [(f"{p} == {q}", p) for p, q in pairs]
    out = x
    for test, value in reversed(steps):
        out = f"if({test}, {value}, {out})"
    return out


def one_lost(short: str, whole: str) -> str:
    """short is whole without one of its signs (the two digits of the state must be there)."""
    at = [f"mid({short}, 1, {n - 1}) == mid({whole}, 1, {n - 1}) && mid({short}, {n}, 15) == mid({whole}, {n + 1}, 15)" for n in range(3, 16)]
    return f"valid({whole}, \"gstin\") && mid({short}, 14, 1) != \"\" && mid({short}, 15, 1) == \"\" && (" + " || ".join(f"({t})" for t in at) + ")"


def workflow() -> dict:
    w = three.workflow()
    w |= {"id": "dispatch4", "name": "Truck dispatch check, three looks and a look at the codes"}
    at = {b["id"]: b for b in w["blocks"]}
    for r in at["c0"]["rules"]:
        ref = next(x for x in three_refs(w) if three.name(x) == f"c0.{r['key']}")
        if ref in FOURTH:
            old, r["calc"] = three.backed(ref), shared(ref)
            w4 = FOURTH[ref]
            new = f"{old} || " + " || ".join([*(f"{v} == {w4}" for v in three.looks(ref)), f"({three.confirmed(w4, ref)})"])
            for c in at["c1"]["rules"]:
                c["calc"] = c["calc"].replace(f"({old})", f"({new})")
            for c in at["c2"]["rules"]:
                c["calc"] = c["calc"].replace(f"({old})", f"({new})")
    # A doubtful GSTIN goes to a person, it does not accuse anybody.
    n, sure = 200, []
    old = {r["label"]: r["calc"] for r in at["c1"]["rules"]}
    for who in ("seller", "buyer"):
        a, b = f"c0.e1_{who}_gstin", f"c0.e2_{who}_gstin"
        both = f"valid({a}, \"gstin\") && valid({b}, \"gstin\")"
        for label, test in ((SAME.format(who), f"not({both})"), (DIGIT.format(who.capitalize()), f"{a} != {b}")):
            r = next(r for r in at["c2"]["rules"] if r["label"] == label)
            r["calc"] = f"if({test}, true, {r['calc']})"
        n += 1
        lost = one_lost(b, a)
        r = next(r for r in at["c1"]["rules"] if r["label"] == f"All 15 characters of the {who} GSTIN were read on the e-way bill")
        r["calc"] = f"{r['calc']} || {lost}"
        sure.append(two.rule(n, f"{a} == {b} || {both} || {lost}", f"The {who} GSTIN is the same on both papers, or valid on both", "flag"))
    last = at["c1"]["rules"].pop()
    head = last["calc"].removeprefix("if(")
    for r in at["c1"]["rules"]:
        if r["calc"] != old[r["label"]]:
            assert f"({old[r['label']]})" in head
            head = head.replace(f"({old[r['label']]})", f"({r['calc']})")
    last["calc"] = "if(" + " && ".join(f"({r['calc']})" for r in sure) + " && " + head
    at["c1"]["rules"] += [*sure, last]
    rows = at["c2"]["rules"]
    rows[-1]["calc"] = f"if({' && '.join('(' + r['calc'] + ')' for r in rows[:-1])}, \"yes\", \"no\")"
    at["c0"]["after"] = [*at["c0"]["after"], *CODES]
    k = next(i for i, b in enumerate(w["blocks"]) if b["id"] == "c0")
    w["blocks"][k:k] = [two.extract(i, title, d, fields) for i, (title, d, fields) in CODES.items()]
    return w


def three_refs(w: dict) -> list[str]:
    at = {b["id"]: b for b in w["blocks"]}
    return [f"{b}.{f['key']}" for b, s in two.PAIR.items() for f in at[s]["fields"] if f["key"] != "altered"]


if __name__ == "__main__":
    w = workflow()
    (two.HERE / "workflow4.json").write_text(json.dumps(w, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("workflow4.json:", len(w["blocks"]), "blocks,", sum(len(b.get("rules", [])) for b in w["blocks"]), "rules, longest formula",
          max(len(r.get("calc", "")) for b in w["blocks"] for r in b.get("rules", [])), "characters")

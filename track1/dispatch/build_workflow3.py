"""Write workflow3.json: the truck dispatch check with three looks at every paper instead of two.

  three looks -> block "Which reading counts": a value counts when two of the three looks read it -> the same rules as in workflow.json

With two looks a single misread sends a clean truck to a person (3 of 16 in the Playground). The third look asks in another way: other names and
another order of the fields. It says nothing about the form of a value: told that a vehicle number has 2 letters, 2 digits, ..., Patram twice wrote the plate MH01AA0001, which is not
on the page (Playground, 25 Dec 2026, three_08). For GSTINs, e-way bill numbers and vehicle numbers another paper of the truck can settle a doubt:
the third look counts if two looks at another paper read the same value, and a value in its full form counts before a shared one without it.
Spelling codes sign by sign, as third.py does, was tried here and made GSTINs worse: Patram then sometimes repeats a sign without end.
Altered or covered values still go to a person: no look can repair them.

Usage: python track1/dispatch/build_workflow3.py
"""
from __future__ import annotations

import json
import re

import build_workflow as two

THIRD = {
    "e7": ("Invoice, third look", "d1", [
        ("buyer_gstin", "code", "the tax number printed in the box of the buyer"), ("invoice_number", "code", "the number of this invoice"),
        ("packages", "num", "how many packages"), ("invoice_date", "date", two.AS_PRINTED),
        ("seller_gstin", "code", "the tax number printed with the name of the seller"), ("grand_total", "money", "the amount to pay, with tax")]),
    "e8": ("E-way bill, third look", "d2", [
        ("vehicle_number", "code", "the registration number of the truck"), ("valid_until", "date", two.AS_PRINTED),
        ("buyer_gstin", "code", "the tax number of the recipient"), ("invoice_number", "code", "the number of the invoice named on this bill"),
        ("invoice_value", "money", "value of goods"), ("distance_km", "num", "distance in km"), ("seller_gstin", "code", "the tax number of the supplier"),
        ("bill_number", "code", "the number of this e-way bill"), ("generated_date", "date", two.AS_PRINTED + ", without the time"),
        ("invoice_date", "date", "date of the invoice named on this bill; " + two.AS_PRINTED)]),
    "e9": ("Lorry receipt, third look", "d3", [
        ("invoice_number", "code", "the number of the invoice named on this receipt"), ("dispatch_date", "date", two.AS_PRINTED),
        ("packages", "num", "how many packages"), ("vehicle_number", "code", "the registration number of the truck"),
        ("bill_number", "code", "the number of the e-way bill; empty if none is written")]),
}
LAST = {"e1": "e7", "e2": "e8", "e3": "e9"}
OTHER = {"e1.seller_gstin": "e2.seller_gstin", "e2.seller_gstin": "e1.seller_gstin", "e1.buyer_gstin": "e2.buyer_gstin", "e2.buyer_gstin": "e1.buyer_gstin",
         "e2.bill_number": "e3.bill_number", "e3.bill_number": "e2.bill_number", "e2.vehicle_number": "e3.vehicle_number", "e3.vehicle_number": "e2.vehicle_number"}


def name(ref: str) -> str:
    return "c0." + ref.replace(".", "_")


def full(ref: str) -> str:
    """The value has its full form: check digit of the GSTIN, 12 digits of the e-way bill number, 6 digits of the vehicle number."""
    if ref.endswith("gstin"):
        return f"valid({ref}, \"gstin\")"
    n = 12 if ref.endswith("bill_number") else 6
    return f"mid(digits({ref}), {n}, 1) != \"\" && mid(digits({ref}), {n + 1}, 1) == \"\""


def looks(ref: str) -> list[str]:
    b, k = ref.split(".")
    return [ref, f"{two.PAIR[b]}.{k}", f"{LAST[b]}.{k}"]


def counts(ref: str) -> str:
    """The reading that two of three looks share; if there is none, the first one (the next block then calls a person).
    The third look counts instead if two looks at another paper read the same value. If the shared reading has not its full form, any look
    that has it and that another paper confirms counts instead."""
    x, y, z = looks(ref)
    pick = f"if({x} == {y} || {x} == {z}, {x}, if({y} == {z}, {y}, {x}))"
    if ref not in OTHER:
        return pick
    return f"if({strong(ref)}, {z}, if({short(ref)}, {rescue(ref)}, {pick}))"


def strong(ref: str) -> str:
    z, (a, b, c) = looks(ref)[2], looks(OTHER[ref])
    return f"({full(z)}) && ({z} == {a} && {z} == {b} || {z} == {a} && {z} == {c} || {z} == {b} && {z} == {c})"


def zero_or_o(v: str, o: str) -> str:
    """The same plate, except that the letter O stands where the plate o has the digit 0 (third and fourth sign: always digits)."""
    place = [f"(mid({v}, {n}, 1) == mid({o}, {n}, 1) || mid({v}, {n}, 1) == \"O\" && mid({o}, {n}, 1) == \"0\")" for n in (3, 4)]
    return f"{full(o)} && mid({v}, 1, 2) == mid({o}, 1, 2) && mid({v}, 5, 9) == mid({o}, 5, 9) && {place[0]} && {place[1]}"


def short(ref: str) -> str:
    """No reading that two looks share has the full form."""
    x, y, z = looks(ref)
    return f"not(({x} == {y} || {x} == {z}) && {full(x)}) && not({y} == {z} && {full(y)})"


def confirmed(look: str, ref: str) -> str:
    return f"{full(look)} && ({' || '.join(f'{look} == {o}' for o in looks(OTHER[ref]))})"


def rescue(ref: str) -> str:
    x, y, z = looks(ref)
    last = x
    if ref.endswith("vehicle_number"):
        for o in looks(OTHER[ref]):
            last = f"if({zero_or_o(x, o)}, {o}, {last})"
    return f"if({confirmed(z, ref)}, {z}, if({confirmed(y, ref)}, {y}, {last}))"


def backed(ref: str) -> str:
    """At least two looks read the value that counts, or one look and another paper."""
    x, y, z = looks(ref)
    same = f"{x} == {y} || {x} == {z} || {y} == {z}"
    return same if ref not in OTHER else f"{same} || " + " || ".join(f"({confirmed(v, ref)})" for v in (x, y, z))


def workflow() -> dict:
    w = two.workflow()
    w |= {"id": "dispatch3", "name": "Truck dispatch check, three looks at every paper"}
    at = {b["id"]: b for b in w["blocks"]}
    refs = [f"{b}.{f['key']}" for b, s in two.PAIR.items() for f in at[s]["fields"] if f["key"] != "altered"]
    c0 = {"id": "c0", "title": "Which reading counts (two of three)", "after": [*two.FIRST, *two.SECOND, *THIRD], "type": "check", "when": None,
          "rules": [two.rule(100 + n, counts(r), f"Reading that counts: {r.split('.')[1].replace('_', ' ')} on the {two.PAPER[r[:2]]}", "flag",
                             op="present", value="", key=name(r)[3:]) for n, r in enumerate(refs)]}

    def on_counted(calc: str) -> str:
        """The rules of workflow.json, on the value that counts instead of on the first look."""
        for r in refs:
            b, k = r.split(".")
            calc = calc.replace(two.same(r), f"@{refs.index(r)}@")
        calc = re.sub(r"\be[123]\.\w+", lambda m: name(m[0]) if m[0] in refs else m[0], calc)
        return re.sub(r"@(\d+)@", lambda m: f"({backed(refs[int(m[1])])})", calc)

    title = {b: next(r["calc"] for r in at["c1"]["rules"] if r["calc"].startswith(f"has({b}.document_title")) for b in two.PAIR}
    for r in at["c2"]["rules"]:  # a paper of the wrong kind contradicts nothing: it is for a person
        if "key" not in r:
            r["calc"] = f"if({' && '.join(title[b] for b in two.PAIR if b + '.' in r['calc'])}, {r['calc']}, true)"
    at["c2"]["rules"][-1]["calc"] = f"if({' && '.join('(' + r['calc'] + ')' for r in at['c2']['rules'][:-1])}, \"yes\", \"no\")"
    for c in ("c1", "c2"):
        for r in at[c]["rules"]:
            r["calc"] = on_counted(r["calc"])
            r["label"] = r["label"].replace("Two looks agree:", "Two of three looks agree:")
    at["c1"]["after"] = ["c0"]
    third = [two.extract(i, title, d, fields) for i, (title, d, fields) in THIRD.items()]
    k = next(i for i, b in enumerate(w["blocks"]) if b["id"] == "c1")
    w["blocks"][k:k] = [*third, c0]
    return w


if __name__ == "__main__":
    w = workflow()
    (two.HERE / "workflow3.json").write_text(json.dumps(w, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("workflow3.json:", len(w["blocks"]), "blocks,", sum(len(b.get("rules", [])) for b in w["blocks"]), "rules, longest formula",
          max(len(r.get("calc", "")) for b in w["blocks"] for r in b.get("rules", [])), "characters")

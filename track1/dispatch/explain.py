"""From the decision to the words: the repair engine finds what has to change, Patram writes the note for the gate.

  Patram reads the papers twice -> rules decide (workflow.json) -> Z3 finds the cheapest repair (repair.py) -> Patram writes the note
  -> code lets the note through only if its numbers come from the engines and it does not contradict the decision (engines/say.py)

  python track1/dispatch/explain.py --set final --from-cache      # score the saved notes again
  python track1/dispatch/explain.py --set final                   # ask Patram (key as for run_cases.py)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import repair  # noqa: E402
import run_cases as R  # noqa: E402
from engines.say import Said, problems, say, tokens  # noqa: E402

DECISION = {"GO": "Decision: GO. The truck may leave. The three papers agree.",
            "HOLD": "Decision: HOLD. The truck must not leave until the papers are corrected.",
            "PERSON": "Decision: a supervisor must look at the papers before the truck leaves."}
LEAVE = r"(?<!not )(?<!cannot )\b(may|can|is allowed to|is cleared to) (now )?(leave|go|depart|proceed)\b(?! (only|once|after|when|until))"
WRONG = {"GO": ((r"\bhold\b|must not leave|may not leave|cannot leave", "it contradicts the decision GO"),),
         "HOLD": ((LEAVE, "it contradicts the decision HOLD"),
                  (r"both (papers )?show|shows? (the )?same|(?<!not )\bagree on|must be the same", "it says that values agree, but they do not")),
         "PERSON": ((LEAVE, "it contradicts the decision PERSON"), (r"\b(regards|dear)\b", "it is written like a letter"),
                    (r"\bthis means\b|do(es)? not match", "it adds a conclusion that is not in the facts"))}
ONE = ((r"which (one|repair|value)?\s?(is|of)\b.*(right|correct)|more than one|possible repairs|\bor (cancel|change|write|ask|issue|extend)",
        "it speaks of several repairs, but there is only one"),)
TASK = {"GO": "Write one short sentence for the gate clerk: the decision and the vehicle number.",
        "HOLD1": "Write a short note for the gate clerk, in full sentences: the truck is on HOLD, which values do not agree and on which paper each one stands, and the one repair that is needed.",
        "HOLD": "Write a short note for the gate clerk, in full sentences: the truck is on HOLD, which values do not agree and on which paper each one stands, each possible repair, and what has to be looked at to choose.",
        "PERSON": "Write a short note for the supervisor, in full sentences: what has to be looked at, on which paper, and why. Do not guess the value."}

# rule of the workflow -> the values it compares, and what it means when it fails
BROKEN = {
    "Dispatched on or before the last valid day": "The goods were dispatched on {e3.dispatch_date}, but the e-way bill was valid only until {e2.valid_until}.",
    "Not dispatched before the e-way bill was made": "The goods were dispatched on {e3.dispatch_date}, before the e-way bill was made on {e2.generated_date}.",
    "Validity fits the distance (1 day for each 200 km)": "The e-way bill is valid from {e2.generated_date} until {e2.valid_until}. That is longer than the rule allows for {e2.distance_km} km (1 day for each 200 km).",
    "Invoice not older than 180 days when the bill was made": "The invoice of {e2.invoice_date} was more than 180 days old when the e-way bill was made on {e2.generated_date}.",
    "E-way bill number has 12 digits": "The e-way bill number {e2.bill_number} does not have 12 digits.",
    "Seller GSTIN has a right check digit": "The seller GSTIN {e1.seller_gstin} on the invoice is not a valid GSTIN: its check digit is wrong.",
    "Buyer GSTIN has a right check digit": "The buyer GSTIN {e1.buyer_gstin} on the invoice is not a valid GSTIN: its check digit is wrong."}
UNEQUAL = {
    "Same vehicle on e-way bill and lorry receipt": ("e2.vehicle_number", "e3.vehicle_number"),
    "Same value on invoice and e-way bill": ("e1.grand_total", "e2.invoice_value"),
    "Same invoice number on invoice and e-way bill": ("e1.invoice_number", "e2.invoice_number"),
    "Same invoice number on invoice and lorry receipt": ("e1.invoice_number", "e3.invoice_number"),
    "Same invoice date on invoice and e-way bill": ("e1.invoice_date", "e2.invoice_date"),
    "Same e-way bill number on the lorry receipt": ("e2.bill_number", "e3.bill_number"),
    "Same seller GSTIN on invoice and e-way bill": ("e1.seller_gstin", "e2.seller_gstin"),
    "Same buyer GSTIN on invoice and e-way bill": ("e1.buyer_gstin", "e2.buyer_gstin"),
    "Same number of packages on invoice and lorry receipt": ("e1.packages", "e3.packages")}
SECOND = {"e1": "e4", "e2": "e5", "e3": "e6"}
LOOK_AT = {"vehicle": "the number plate of the truck", "receipt": "the goods and the other papers"}


def trusted(values: dict) -> dict:
    """Only what both looks read the same. The repair engine must not repair a misreading."""
    out = {}
    for c in repair.CELL:
        b, k = c.split(".")
        out[c] = values.get(c) if values.get(c) == values.get(f"{SECOND[b]}.{k}") else None
        if k.endswith("gstin") and len(out[c] or "") != 15:
            out[c] = None  # the rules treat a shorter GSTIN as a misreading too
    return out


def broken(label: str, values: dict) -> str:
    if label in UNEQUAL:
        a, b = UNEQUAL[label]
        name = repair.NAME[a.split(".")[1]]
        return f"The {name} is not the same: {repair.shown(a, values[a])} on the {repair.PAPER[a[:2]]}, {repair.shown(b, values[b])} on the {repair.PAPER[b[:2]]}."
    return re.sub(r"\{([\w.]+)\}", lambda m: repair.shown(m.group(1), values[m.group(1)]), BROKEN[label])


def doubt(label: str, values: dict) -> str | None:
    """A reading rule that did not hold, in words that say what is wrong."""
    m = re.match(r"Two looks agree: (.+) on the (.+)", label)
    if m:
        b = next(k for k, v in repair.PAPER.items() if v == m.group(2))
        k = m.group(1).replace(" ", "_")
        x, y = values.get(f"{b}.{k}"), values.get(f"{SECOND[b]}.{k}")
        see = lambda v: repair.shown(f"{b}.{k}", v) if v is not None else "nothing"  # noqa: E731
        if x is None and y is None:
            return f"The {repair.NAME[k]} on the {m.group(2)} is missing or cannot be read."
        return f"The {repair.NAME[k]} on the {m.group(2)} is not certain: the first look read {see(x)}, the second look read {see(y)}."
    m = re.match(r"A value on the (.+) is struck out", label)
    if m:
        return f"A value on the {m.group(1)} is struck out, smudged or covered. The program does not know which one, so the whole paper has to be looked at."
    m = re.match(r"This paper is the (.+)", label)
    if m:
        return f"The paper in the place of the {m.group(1)} does not have the title of one. It may be the wrong paper."
    m = re.match(r"All (\d+) (digits|characters) of the (.+) were read on the (.+)", label)
    if m:
        return f"Not all {m.group(1)} {m.group(2)} of the {m.group(3)} could be read on the {m.group(4)}."
    m = re.match(r"The vehicle number on the (.+) has its 6 digits", label)
    if m:
        return f"The vehicle number on the {m.group(1)} was read without all of its 6 digits."
    return None  # "Every value was read with certainty" and rules that only wait for a value


def facts(values: dict, res: dict) -> tuple[list[str], list[str], list[dict]]:
    """sentences for Patram, what the note must contain, the repairs"""
    out, must, fixes = [DECISION[res["outcome"]]], [], []
    if res["outcome"] == "GO":
        car = values.get("e2.vehicle_number")
        return [*out, f"Vehicle: {car}."], [str(car)], []
    if res["outcome"] == "HOLD":
        out += [broken(x, values) for x in res["failed"]]
        old = any("180 days" in x for x in res["failed"])
        fixes = [] if old else repair.repairs(trusted(values))
        if old:
            out.append("Repair needed: ask the seller. No e-way bill can be made for an invoice this old, so either its date is wrong or a new invoice is needed.")
        for i, f in enumerate(fixes, 1):
            out.append(f"{'Repair needed' if len(fixes) == 1 else f'Possible repair {i}'}: {repair.option_text(f)}.")
            must += [repair.shown(s["cell"], s[k]) for s in f["steps"] for k in ("from", "to")
                     if s[k] is not None and not hasattr(s[k], "year") and s["cell"] != "e2.distance_km"]
        if len(fixes) > 1:
            see = LOOK_AT["vehicle" if any(s["step"] == "vehicle" for f in fixes for s in f["steps"]) else "receipt"]
            out.append(f"The papers cannot show which repair is right. Look at {see}.")
        return out, list(dict.fromkeys(must))[:4], fixes
    said = [d for d in (doubt(x, values) for x in res["flagged"]) if d]
    wrong = [d for d in said if "wrong paper" in d]
    out += (wrong or said)[:3] or ["A value could not be read with certainty."]
    return out, [], []


NOT_PAPER = re.compile(r"invoice (number|date|value|total|no\.?)|e-way bill (number|no\.?)|tax invoice total", re.I)
SAYS = re.compile(r"(invoice|e-way bill|lorry receipt)", re.I)


def attribution(values: dict):
    """A value may be said only of a paper on which it stands."""
    where: dict[str, set] = {}
    for c in repair.CELL:
        if values.get(c) is not None:
            where.setdefault(repair.shown(c, values[c]), set()).add(repair.PAPER[c[:2]])
    where = {v: p for v, p in where.items() if len(v) >= 6 and len(p) < 3}

    def check(text: str) -> list[str]:
        t = NOT_PAPER.sub(lambda m: "#" * len(m.group(0)), text)
        out = []
        for v, papers in where.items():
            for m in re.finditer(re.escape(v) + r"(?![\w/])", t):
                before, after = t[max(0, m.start() - 60):m.start()], t[m.end():m.end() + 30]
                if re.search(r"\b(to|with|be|correct|cover)[\s:]*$", before, re.I):
                    continue
                x = re.match(r"\s*\(?(?:(?:(?:is|appears|stands|shown|printed|written) )?(?:on|in) (?:the )?|(?<=\())(invoice|e-way bill|lorry receipt)", after, re.I)
                said = x.group(1) if x else None
                if not said:
                    cut = max([before.rfind(w) + len(w) for w in where if w in before] + [before.rfind(". ") + 1, 0])
                    near = SAYS.findall(before[cut:])
                    said = near[-1] if near else None
                if said and said.lower() not in papers:
                    out.append(f"{v} does not stand on the {said.lower()}")
        return list(dict.fromkeys(out))

    return check


def turned(fixes: list[dict]):
    """'from the right value to the wrong one', or a paper that is to be written again with the value it already has"""
    pairs = {(repair.shown(s["cell"], s["from"]), repair.shown(s["cell"], s["to"])) for f in fixes for s in f["steps"] if s["to"] is not None}
    steps = {(repair.PAPER[s["cell"][:2]], repair.shown(s["cell"], s["from"]), repair.shown(s["cell"], s["to"])) for f in fixes for s in f["steps"] if s["to"] is not None}

    def check(text: str) -> list[str]:
        out = [f"the repair is turned around: it goes from {a} to {b}" for a, b in pairs
               if (b, a) not in pairs and re.search(rf"{re.escape(b)}\W+(to|with|by)\W+{re.escape(a)}", text)]
        for paper, old, new in sorted(steps):
            for m in re.finditer(rf"\b(?:re)?(?:write|writing|issue|make|change|changing|correct|update)\b((?:(?!\bor\b|[;.]\s).)*?)\b(?:with|to|as|showing)\b\W+(?:the )?(?:{'|'.join(map(re.escape, sorted(set(repair.NAME.values()))))})?\W*{re.escape(old)}(?![\w/])(?!\W+(?:to|with|by|replaced)\W+(?:\w+ )?{re.escape(new)})", text, re.I):
                said = SAYS.findall(m.group(1))
                if said and said[-1].lower() == paper:
                    out.append(f"the {paper} already shows {old}; in this repair it must show {new}")
        return list(dict.fromkeys(out))

    return check


def note(ask, values: dict, res: dict) -> tuple[Said, list[str], list[dict]]:
    f, must, fixes = facts(values, res)
    o = res["outcome"]
    one = o == "HOLD" and len(fixes) < 2
    papers, order = attribution(values), turned(fixes)
    return say(ask, TASK["HOLD1" if one else o], f, must, forbid=WRONG[o] + (ONE if one else ()), most_words=90,
               check=(lambda t: papers(t) + order(t)) if o == "HOLD" else None), f, fixes


ALONE = ("These values were read from the three papers of one truck.\n{values}\n\nThe papers must agree with each other. An e-way bill is valid 1 day for each "
         "200 km, and the goods must be dispatched while it is valid. Decide: GO (the truck may leave), HOLD (papers contradict each other or a rule is broken) "
         "or PERSON (a value is missing or not certain). Write a short note for the gate clerk: the decision, which values do not agree and on which paper each "
         "one stands, and which paper has to be corrected. At most 90 words, plain text.")


def alone(ask, values: dict) -> str:
    """The same step without an engine: Patram gets the values and finds out by itself."""
    rows = [f"{repair.PAPER[c[:2]]}, {repair.NAME[c[3:]]}: {repair.shown(c, values[c]) if values.get(c) is not None else 'not read'}" for c in repair.CELL]
    return re.sub(r"\s+", " ", re.sub(r"[*#`]+", "", ask(ALONE.format(values="\n".join(rows)), 260))).strip()


# the value that was changed when the case was drawn (make_cases.py): the paper and the values that explain the fault
FAULT = {"vehicle_digit": ["e3.vehicle_number"], "vehicle_letters": ["e3.vehicle_number"], "expired": ["e2.valid_until"], "too_long": ["e2.valid_until"],
         "before_bill": ["e3.dispatch_date"], "value": ["e2.invoice_value"], "invoice_no_bill": ["e2.invoice_number"],
         "invoice_no_receipt": ["e3.invoice_number"], "bill_no_receipt": ["e3.bill_number"], "bill_no_short": ["e2.bill_number"],
         "seller_other": ["e2.seller_gstin"], "seller_invalid": ["e1.seller_gstin"], "buyer_other": ["e2.buyer_gstin"], "packages": ["e3.packages"],
         "packages+expired": ["e3.packages", "e2.valid_until"], "old_invoice": ["e2.invoice_date"]}


def gold_cell(case: dict, cell: str):
    b, k = cell.split(".")
    kind = "date" if k in ("valid_until", "dispatch_date", "invoice_date", "generated_date") else "money" if k in ("invoice_value", "grand_total", "packages", "distance_km") else "code"
    return repair.shown(cell, R.clean(case["gold"][R.DOCS[b[1]]][k], kind))


def judge(text: str, case: dict, values: dict, outcome: str) -> dict:
    """fault: every wrong value of the case is in the text. false: a number that is on no paper, a value given to the wrong paper, or a wrong decision."""
    known = [f"{repair.NAME[c[3:]]} {repair.shown(c, v)}" for c, v in values.items() if c in repair.CELL and v is not None] + ["1 day for each 200 km, 180 days, 12 digits, 15 characters, 6 digits, repair 1 2 3 4"]
    second = [str(v) for c, v in values.items() if c[:2] in ("e4", "e5", "e6") and v is not None]
    false = problems(text, known + second, [], most_words=999) + attribution(values)(text)
    said = re.search(r"\b(GO|HOLD|PERSON)\b", text)
    have = tokens(text)
    return {"fault": all(tokens(gold_cell(case, c)) & have if c.endswith("packages") else gold_cell(case, c) in text or R.to_date(text) is not None and gold_cell(case, c) in text
                         for c in FAULT[case["what"]]) if case["expected"] == "HOLD" else None,
            "false": false, "lets_go": bool(said and said.group(1) == "GO" or re.search(LEAVE, text.lower())) and case["expected"] != "GO"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", default="final")
    ap.add_argument("--from-cache", action="store_true")
    ap.add_argument("--base-url")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    from engines.patram import Text

    ask = Text(HERE / "results" / "notes_cache.jsonl", online=not a.from_cache, base_url=a.base_url)
    cases = [json.loads(x) for x in (HERE / a.set / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    flow = json.loads((HERE / "workflow.json").read_text(encoding="utf-8"))
    reads = {(r["case_id"], r["block"]): r for r in map(json.loads, (HERE / "results" / f"reads_{a.set}.jsonl").read_text(encoding="utf-8").splitlines())}
    work = [(c, R.case_values(c, flow, reads, False)) for c in cases]
    done = [(c, v, R.run_checks(flow, v)) for c, v in work]
    with ThreadPoolExecutor(6) as pool:
        with_engine = list(pool.map(lambda x: note(ask, x[1], x[2]), done))
        by_itself = list(pool.map(lambda x: alone(ask, x[1]), done))
    rows = []
    for (c, v, res), (s, f, fixes), other in zip(done, with_engine, by_itself):
        j, k = judge(s.text, c, v, res["outcome"]), judge(other, c, v, res["outcome"])
        rows.append({"case_id": c["case_id"], "expected": c["expected"], "what": c["what"], "outcome": res["outcome"], "facts": f, "note": s.text, "by": s.by,
                     "tries": s.tries, "repairs": len(fixes), "judge": j, "alone": other, "alone_judge": k})
        if a.show:
            print(f"\n{c['case_id']} {c['what']} {res['outcome']} [{s.by}, {len(s.tries)}] {j}\n  " + "\n  ".join(f) + f"\n  >> {s.text}")
            for t in s.tries:
                if t["problems"]:
                    print("     refused:", t["problems"], "|", t["text"][:300])
            print(f"  alone >> {other}\n     {k}")
    n = len(rows)
    held = [r for r in rows if r["judge"]["fault"] is not None]
    first = sum(r["by"] == "patram" and len(r["tries"]) == 1 for r in rows)
    second = sum(r["by"] == "patram" and len(r["tries"]) == 2 for r in rows)
    bad = sum(r["expected"] != "GO" for r in rows)
    out = {"set": a.set, "trucks": n, "patram_first": first, "patram_second": second, "engine_text": n - first - second, "problem_trucks": bad, "holds": len(held)}
    print(f"\n{a.set}: {n} trucks. Text by Patram accepted at once {first}, after one correction {second}, plain engine sentences {n - first - second}")
    for name, key in (("Patram alone (values only)", "alone_judge"), ("engine, then Patram", "judge")):
        x = {"fault_named": sum(r[key]["fault"] for r in held), "false_statement": sum(bool(r[key]["false"]) for r in rows), "lets_go": sum(r[key]["lets_go"] for r in rows)}
        out[key] = x
        print(f"  {name:28} names the wrong value {x['fault_named']}/{len(held)}   note with a false value {x['false_statement']}/{n}   tells a problem truck to go {x['lets_go']}/{bad}")
    print("  reasons for refusing a text:", dict(Counter(re.sub(r"\S*\d\S*", "#", p) for r in rows for t in r["tries"] for p in t["problems"])))
    (HERE / "results" / f"notes_{a.set}.json").write_text(json.dumps({"summary": out, "cases": rows}, indent=1, ensure_ascii=False, default=str), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

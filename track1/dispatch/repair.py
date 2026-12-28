"""Repair engine: which papers have to be changed so that the three papers of a truck agree?

The rules say that something is wrong; they do not say what to do about it. This engine asks Z3 for the cheapest set of
changes after which every rule holds. Each printed value is a variable that keeps its value at no cost, or changes at the cost of
the real step behind it:

  lorry receipt written again     1    (the transporter does it at the gate)
  vehicle changed in Part B       1    (the seller or transporter does it on the e-way bill portal)
  validity extended in Part B     1    (on the portal)
  dispatch date corrected         3    (only if it was written wrongly; it must not be moved to make an old bill valid)
  new e-way bill                  4    (Part A cannot be edited; cancel and make a new one)
  corrected tax invoice           6    (it is already in the seller's books)

The costs are ours, not official; they only order the steps. If several sets cost the same, all are given: which one is right can only
be seen on the truck or the goods. The engine never says GO; it only explains a HOLD that the rules have found.
"""
from __future__ import annotations

import sys
import threading
from datetime import date
from pathlib import Path

import z3

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rules as gst  # noqa: E402

COST = {"receipt": 1, "vehicle": 1, "validity": 1, "date": 3, "bill": 4, "invoice": 6}
CELL = {  # value on a paper -> the step that changes it
    "e1.invoice_number": "invoice", "e1.invoice_date": "invoice", "e1.seller_gstin": "invoice", "e1.buyer_gstin": "invoice",
    "e1.packages": "invoice", "e1.grand_total": "invoice",
    "e2.bill_number": "bill", "e2.generated_date": "bill", "e2.distance_km": "bill", "e2.invoice_number": "bill", "e2.invoice_date": "bill",
    "e2.seller_gstin": "bill", "e2.buyer_gstin": "bill", "e2.invoice_value": "bill", "e2.vehicle_number": "vehicle", "e2.valid_until": "validity",
    "e3.dispatch_date": "date", "e3.vehicle_number": "receipt", "e3.invoice_number": "receipt", "e3.bill_number": "receipt", "e3.packages": "receipt"}
PAPER = {"e1": "invoice", "e2": "e-way bill", "e3": "lorry receipt"}
NAME = {"invoice_number": "invoice number", "invoice_date": "invoice date", "seller_gstin": "seller GSTIN", "buyer_gstin": "buyer GSTIN",
        "packages": "number of packages", "grand_total": "invoice value", "invoice_value": "invoice value", "bill_number": "e-way bill number",
        "generated_date": "date of the e-way bill", "distance_km": "distance", "vehicle_number": "vehicle number", "valid_until": "last valid day",
        "dispatch_date": "dispatch date"}
SAME = [("e2.vehicle_number", "e3.vehicle_number"), ("e1.invoice_number", "e2.invoice_number"), ("e1.invoice_number", "e3.invoice_number"),
        ("e2.bill_number", "e3.bill_number"), ("e1.seller_gstin", "e2.seller_gstin"), ("e1.buyer_gstin", "e2.buyer_gstin"),
        ("e1.packages", "e3.packages"), ("e1.invoice_date", "e2.invoice_date")]
DAY0 = date(2017, 7, 1)
ONE_AT_A_TIME = threading.Lock()


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def shown(cell: str, v) -> str:
    if isinstance(v, date):
        return day(v)
    if isinstance(v, float):
        return f"{v:,.2f}" if cell.endswith(("total", "value")) else f"{v:g}"
    return str(v)


def _as_int(v):
    return (v - DAY0).days if isinstance(v, date) else round(v * 100) if isinstance(v, float) else None


def repairs(values: dict, most: int = 4) -> list[dict]:
    """See _repairs. Z3 keeps one shared state, so only one thread may use it at a time."""
    with ONE_AT_A_TIME:
        return _repairs(values, most)


def _repairs(values: dict, most: int) -> list[dict]:
    """All cheapest repairs: [{"cost", "steps": [{"cell", "step", "from", "to"}]}]; [] = the papers agree."""
    cells = [c for c in CELL if values.get(c) is not None]
    text = sorted({str(values[c]) for c in cells if _as_int(values[c]) is None})
    code = {t: i for i, t in enumerate(text)}
    fresh = len(text)  # codes from here on: a value that is on none of the papers
    opt, x, ch = z3.Optimize(), {}, {}
    for c in cells:
        x[c], ch[c] = z3.Int(c), z3.Bool("change " + c)
        old = _as_int(values[c]) if _as_int(values[c]) is not None else code[str(values[c])]
        opt.add(z3.Implies(z3.Not(ch[c]), x[c] == old), z3.Implies(ch[c], x[c] != old), x[c] >= 0)
        if _as_int(values[c]) is None:
            opt.add(x[c] <= fresh + 3)
    has = lambda *cs: all(c in x for c in cs)  # noqa: E731
    for a, b in SAME:
        if has(a, b):
            opt.add(x[a] == x[b])
    if has("e1.grand_total", "e2.invoice_value"):
        opt.add(x["e1.grand_total"] - x["e2.invoice_value"] <= 100, x["e2.invoice_value"] - x["e1.grand_total"] <= 100)
    if has("e3.dispatch_date", "e2.valid_until"):
        opt.add(x["e3.dispatch_date"] <= x["e2.valid_until"])
    if has("e2.generated_date", "e3.dispatch_date"):
        opt.add(x["e2.generated_date"] <= x["e3.dispatch_date"])
    if has("e2.generated_date", "e2.valid_until", "e2.distance_km"):
        # An extension is allowed whatever the distance. A bill that was too long from the start cannot be repaired by one.
        km = z3.Int("km days")
        opt.add(x["e2.distance_km"] <= km * 200 * 100, km * 200 * 100 < x["e2.distance_km"] + 200 * 100)
        old = _as_int(values["e2.valid_until"])
        opt.add(z3.Implies(ch["e2.valid_until"], x["e2.valid_until"] > old), old - x["e2.generated_date"] <= km)
    if has("e2.invoice_date", "e2.generated_date"):
        opt.add(x["e2.generated_date"] - x["e2.invoice_date"] <= 180, x["e2.invoice_date"] <= x["e2.generated_date"])
    for c in ("e1.seller_gstin", "e1.buyer_gstin"):
        if has(c):
            good = [code[t] for t in text if gst.gstin_ok(t)]
            opt.add(z3.Or(x[c] >= fresh, *[x[c] == g for g in good]))
    for c in ("e2.bill_number",):
        if has(c):
            good = [code[t] for t in text if t.isdigit() and len(t) == 12]
            opt.add(z3.Or(x[c] >= fresh, *[x[c] == g for g in good]))
    # A new e-way bill or lorry receipt costs once, however many of its values change. An invoice is in the seller's books, so each changed
    # value counts: one wrong GSTIN on it is no reason to change its packages too.
    used = {s: z3.Bool("step " + s) for s in COST}
    for c in cells:
        opt.add(z3.Implies(ch[c], used[CELL[c]]))
    cost = z3.Sum([z3.If(used[s], k, 0) for s, k in COST.items() if s != "invoice"] + [z3.If(ch[c], COST["invoice"], 0) for c in cells if CELL[c] == "invoice"])
    few = z3.Sum([z3.If(ch[c], 1, 0) for c in cells])
    opt.minimize(cost)
    opt.minimize(few)
    found, best = [], None
    while len(found) < most and opt.check() == z3.sat:
        m = opt.model()
        price = (m.eval(cost).as_long(), m.eval(few).as_long())
        if best is not None and price != best:
            break
        best = price
        now = [c for c in cells if z3.is_true(m.eval(ch[c], model_completion=True))]
        if not now:
            return []
        steps = []
        for c in now:
            # The new value is named only if another paper, which stays as it is, carries it.
            pair = next((b if a == c else a for a, b in SAME + [("e1.grand_total", "e2.invoice_value"), ("e2.valid_until", "e3.dispatch_date")]
                         if c in (a, b) and has(a, b) and (b if a == c else a) not in now), None)
            new = values[pair] if pair and c != "e3.dispatch_date" and values[pair] != values[c] else None
            steps.append({"cell": c, "step": CELL[c], "from": values[c], "to": new})
        r = {"cost": price[0], "steps": steps}
        if option_text(r) not in map(option_text, found):
            found.append(r)
        opt.add(z3.Or([ch[c] != z3.BoolVal(c in now) for c in cells]))
    return sorted(found, key=option_text)  # Z3 gives equally cheap repairs in no fixed order


def step_text(s: dict) -> str:
    b, k = s["cell"].split(".")
    old, new = shown(s["cell"], s["from"]), None if s["to"] is None else shown(s["cell"], s["to"])
    to = f"from {old} to {new}" if new else f"{old}, which cannot be right"
    if s["step"] == "vehicle":
        return f"change the vehicle in Part B of the e-way bill {to}"
    if s["step"] == "validity":
        return f"extend the validity of the e-way bill, which ended on {old}" + (f", to cover {new}" if new else "")
    if s["step"] == "date":
        return f"check the dispatch date on the lorry receipt, {old}; correct it only if it was written wrongly"
    if s["step"] == "receipt":
        return f"write the lorry receipt again: {NAME[k]} {to}"
    if k in ("distance_km", "generated_date"):
        return "cancel the e-way bill and make a new one, because its dates and its distance do not fit together"
    if s["step"] == "bill":
        return f"cancel the e-way bill and make a new one: {NAME[k]} {to}"
    return f"ask the seller for a corrected invoice: {NAME[k]} {to}"


def option_text(r: dict) -> str:
    return "; and ".join(dict.fromkeys(step_text(s) for s in r["steps"]))

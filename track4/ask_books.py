"""Ask the books: a question about the purchase register, answered by Patram with an engine in between.

  the register (bills Patram read and the checks or a person confirmed)
    -> Patram turns the question into an order: table, operation, column, conditions
    -> DuckDB executes the order (engines/tables.py); an order that cannot be executed goes back to Patram with the reason
    -> Patram puts the result into a sentence; code lets it through only if every number comes from the engine (engines/say.py)

The page shows the sentence and, below it, what the engine did, so a person can see how the question was understood.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import bills as B  # noqa: E402
import books  # noqa: E402
from engines import tables as T  # noqa: E402
from engines.say import say  # noqa: E402

WHY = json.loads((HERE / "static" / "text.json").read_text(encoding="utf-8"))["en"]["why"]
CREDIT = {"claim": "to claim", "blocked": "on hold", "none": "no tax"}
NOT_THERE = {"en": "The purchase register does not hold this. It knows suppliers, bill numbers, dates, taxable values, GST and input tax credit.",
             "hi": "यह जानकारी खरीद रजिस्टर में नहीं है। इसमें सप्लायर, बिल नंबर, तारीख, कर योग्य मूल्य, जीएसटी और इनपुट टैक्स क्रेडिट हैं।"}

# Subjects of other books. (Asked whether a result fits the question, Patram said no to 11 of 26 right results, so code decides this.)
ELSEWHERE = re.compile(
    r"\b(sold|sell|sales?|revenue|turnover|profit|loss|customers?|stock|inventory|warehouse|phone|mobile|e-?mail|address|contact|salary|salaries|rent|loan|bank|cheque|upi|"
    r"unpaid|overdue|owed?|payments?|delivered|delivery|discounts?)\b|^(?!.*\b([cisu]?gst|tax)\b).*\b(have|has|did|is|was|were|been|already|yet)\b[^?]*\bpaid\b"
    r"|बिक्री|बेचा|मुनाफ़?ा|ग्राहक|स्टॉक|फ़?ोन|पता क्या|भुगतान|वेतन", re.I)

HOW = """Return one JSON object, an order for a table program. You do not calculate; the program does.
"op": value, sum, average, count, max, min, difference or share. "column": the column with the numbers. "where": conditions; leave it out if all bills count.
Months are written 2026-05 for May 2026. Examples:
How many bills are there for May 2026? {"table": 1, "op": "count", "where": {"Month": "2026-05"}}
What did we spend at Rose Traders? {"table": 1, "op": "sum", "column": "Bill total", "where": {"Supplier": "Rose Traders"}}
How much credit can be claimed for May 2026? {"table": 1, "op": "sum", "column": "Total GST", "where": {"Credit": "to claim", "Month": "2026-05"}}
How much credit is on hold at Rose Traders? {"table": 1, "op": "sum", "column": "Total GST", "where": {"Credit": "on hold", "Supplier": "Rose Traders"}}
How many bills are below 900 rupees? {"table": 1, "op": "count", "where": {"Bill total": "<900"}}
Which bill has the most CGST? {"table": 1, "op": "max", "column": "CGST"}
Which supplier has the largest sum of bills? {"table": 1, "op": "max", "by": "Supplier", "column": "Bill total"}
What is the average taxable value? {"table": 1, "op": "average", "column": "Taxable value"}
What share of all taxable value is from Rose Traders? {"table": 1, "op": "share", "column": "Taxable value", "where": {"Supplier": "Rose Traders"}}
How much more did we spend in May than in March 2026? {"table": 1, "op": "difference", "a": {"column": "Bill total", "where": {"Month": "2026-05"}}, "b": {"column": "Bill total", "where": {"Month": "2026-03"}}}
Bills from March to May 2026, sum of CGST? {"table": 1, "op": "sum", "column": "CGST", "where": {"Month": [">=2026-03", "<=2026-05"]}}
Date of bill A-17? {"table": 1, "op": "value", "column": "Date", "where": {"Bill": "A-17"}}
Taxable value at 12% GST? {"table": 2, "op": "sum", "column": "Taxable value", "where": {"GST rate": "12%"}}
How much did we sell in May? {"op": null}   (the register holds only purchases)
What is the address of Rose Traders? {"op": null}   (no column holds it)
Have we paid Rose Traders? {"op": null}   (payments are not in the register)"""

MONTHS = {**{m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)},
          **{m: i for i, m in enumerate("जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(), 1)}, "फरवरी": 2, "सितम्बर": 9, "नवम्बर": 11, "दिसम्बर": 12}
KIND = [(r"\b(what|which) (share|percentage|percent|per cent)\b|\bin per ?cent\b|कितने प्रतिशत", ("share",)), (r"\baverage\b|औसत", ("average",)),
        (r"\bhow (much|many) (more|less|fewer)\b|\bdifference\b", ("difference",)), (r"\b(how many|number of)( \w+)? bills\b|कितने बिल", ("count",))]


def named(question: str, bills: list[dict]):
    """What the question names must be in the order: months, suppliers, bill numbers and the kind of calculation."""
    q = question.lower()
    months = {f"{y}-{MONTHS[m]:02d}" for m, y in re.findall(r"([a-z\u0900-\u097f]+) (20\d\d)", q) if m in MONTHS}
    sup = {b["values"]["supplier_name"] for b in bills if b["values"]["supplier_name"] and b["values"]["supplier_name"].lower() in q}
    sup = {s for s in sup if not any(s != o and s in o for o in sup)}
    no = {b["values"]["invoice_number"] for b in bills if b["values"]["invoice_number"] and re.search(rf"(?<![\w/-]){re.escape(b['values']['invoice_number'].lower())}(?![\w/-])", q)}

    hindi = bool(re.search(r"[\u0900-\u097f]", question))
    names = {str(b["values"]["supplier_name"]).lower() for b in bills}

    def check(order: dict) -> str | None:
        for part in (order, order.get("a"), order.get("b")):
            if isinstance(part, dict) and part.get("column") == "Bill total" and re.search(r"\b(before|without|excluding) (tax|gst)\b", q):
                part["column"] = "Taxable value"  # "before tax" has only one meaning in this register
        for part in (order, order.get("a"), order.get("b")):  # a shop copied from the examples: neither in the question nor in the register
            w = part.get("where") if isinstance(part, dict) else None
            if isinstance(w, dict) and isinstance(w.get("Supplier"), str) and w["Supplier"].lower() not in names and w["Supplier"].lower() not in q:
                del w["Supplier"]
            elif isinstance(w, dict) and isinstance(w.get("Supplier"), str) and not hindi and not any(len(x) > 3 and x in q for x in re.findall(r"\w+", w["Supplier"].lower())):
                del w["Supplier"]  # a supplier of the register that the question does not name
            elif isinstance(w, dict) and "Supplier" in w and order.get("op") in ("max", "min") and not sup:
                del w["Supplier"]  # "which supplier" cannot be asked for one supplier
        op, text = order.get("op"), json.dumps(order, ensure_ascii=False)
        for pattern, ops in KIND:
            if re.search(pattern, q) and op not in ops:
                return f'the question asks for "op": "{ops[0]}"'
        for m in sorted(months):
            if m not in text and m.replace("-", "") not in text.replace("-", ""):
                return f'the question names a month, but "where" has no {{"Month": "{m}"}}'
        for s in sorted(sup):
            if s not in text:
                return f'the question names a supplier, but "where" has no {{"Supplier": "{s}"}}'
        if no and not any(n in text for n in no):
            return f'the question names a bill, but "where" has no {{"Bill": "{sorted(no)[0]}"}}'
        return None

    return check


def tables(bills: list[dict]) -> list[T.Table]:
    """bills: [{"id", "values", "items", "itc", "itc_why"}] as app.view gives them."""
    a, b = [], []
    for x in bills:
        v = x["values"]
        why = " ".join(WHY.get(c, c) for c in x["itc_why"])
        a.append([v["supplier_name"], v["invoice_number"], v["invoice_date"], (v["invoice_date"] or "")[:7], v["taxable_value"], *(v[t] for t in B.TAXES),
                  books.tax(v), v["grand_total"], CREDIT[x["itc"]], why, v["supplier_gstin"]])
        for r in books.lines(x):
            b.append([r["supplier"], r["number"], r["month"], None if r["rate"] is None else f"{r['rate']:g}%", r["taxable"], round(sum(r[t] for t in B.TAXES), 2)])
    names = list(dict.fromkeys(str(r[0]) for r in a))
    months = sorted({r[3] for r in a if r[3]})
    rates = sorted({r[3] for r in b if r[3]}, key=lambda s: float(s[:-1]))
    shown = "; ".join(names[:60])
    one = a[0] if a else [""] * 13
    about_a = (f"One row for each purchase bill, {len(a)} rows.\n"
               f'"Supplier": one of: {shown}\n"GSTIN": GST number of the supplier\n"Bill": bill number such as {one[1]}\n"Date": such as {one[2]}\n"Month": one of: {"; ".join(months)}\n'
               '"Taxable value", "CGST", "SGST", "IGST", "Total GST", "Bill total": amounts in rupees; "Total GST" = CGST + SGST + IGST = the input tax credit of the bill\n'
               '"Credit": input tax credit (ITC) of the bill, one of: to claim; on hold; no tax\n"Reason": why the credit is on hold')
    about_b = (f'One row for each bill and GST rate. Use it only for questions about a GST rate.\n"Supplier", "Bill", "Month" as in table 1\n'
               f'"GST rate": one of: {"; ".join(rates)}\n"Taxable value", "GST": amounts in rupees')
    return [T.Table("Bills", ["Supplier", "Bill", "Date", "Month", "Taxable value", "CGST", "SGST", "IGST", "Total GST", "Bill total", "Credit", "Reason", "GSTIN"], a, "register",
                    dict.fromkeys(("gst", "tax", "itc", "input tax credit", "credit amount"), "Total GST"), about_a),
            T.Table("GST rates", ["Supplier", "Bill", "Month", "GST rate", "Taxable value", "GST"], b, "register", {}, about_b)]


def answer(ask, question: str, bills: list[dict]) -> dict:
    hindi = bool(re.search(r"[\u0900-\u097f]", question))
    if not bills:
        return {"text": "There are no bills in the books yet.", "by": "engine", "found": False, "steps": [], "orders": []}
    if ELSEWHERE.search(question):
        return {"text": NOT_THERE["hi" if hindi else "en"], "by": "engine", "found": False, "steps": [], "orders": []}
    r, log = T.ask_engine(ask, question, tables(bills), HOW, check=named(question, bills), zero=True)
    if r is None:
        gave_up = log and (not (log[-1]["order"] or {}).get("op") or all("The column" in (x["error"] or "") for x in log))
        return {"text": NOT_THERE["hi" if hindi else "en"] if gave_up else "This question could not be turned into a calculation. Please ask it in another way.",
                "by": "engine", "found": False, "steps": [], "orders": log}
    task = (f"Question: {question}\nAnswer the question in one or two sentences" +
            (", in Hindi. Keep names, bill numbers and digits as they are written above." if hindi else ".") + " Amounts are in rupees (Rs).")
    s = say(ask, task, r.facts, r.must, allow=question, most_words=70)
    return {"text": s.text, "by": s.by, "found": True, "steps": r.facts + r.detail, "orders": log, "tries": s.tries}


class DemoAsk:
    """Demo without a model: saved answers. For the example questions the saved order is carried out on the bills that are in the
    register now; if the sentence for that result was not saved, the plain sentences of the engine are shown."""

    def __init__(self, folder: Path):
        from engines.patram import NotCached, Text

        self.saved, self.missing = Text(folder / "texts.jsonl", online=False), NotCached
        f = folder / "orders.json"
        self.orders = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

    def __call__(self, prompt: str, max_tokens: int = 300) -> str:
        try:
            return self.saved(prompt, max_tokens)
        except self.missing:
            if prompt.startswith("RESULT OF"):
                return ""
            m = re.search(r"Question: (.+)\nOrder \(JSON only\):$", prompt)
            if m and m.group(1) in self.orders:
                return json.dumps(self.orders[m.group(1)], ensure_ascii=False)
            raise


# ---- the note on one bill ------------------------------------------------------------------------------------------
FOR_SUPPLIER = {"supplier_gstin", "not_tax_invoice", "no_buyer_gstin", "not_your_gstin", "buyer_gstin", "tax_type", "tax_amount", "rate_illegal", "total_sum",
                "items_sum", "round_off", "date_range"}  # what only the supplier can put right


PLAIN = {"no_buyer_gstin": "The GSTIN of the buyer, our shop, is not printed on the bill.",  # said without "your", because the reader may be the supplier
         "not_your_gstin": "The buyer GSTIN on the bill is not the GSTIN of our shop.",
         "items_sum": "The amounts of the items do not add up to the taxable value."}


def named_faults(b: dict) -> list[str]:
    """What a message has to contain, so that no mistake is left out."""
    v, codes, out = b["values"], set(b["itc_why"]), []
    if "tax_type" in codes:
        out.append("IGST")
    if "total_sum" in codes:
        out.append(f"{v['grand_total']:.2f}")
    if "tax_amount" in codes:
        out.append(f"{books.tax(v):.2f}")
    return out + [v[c] for c in ("supplier_gstin", "buyer_gstin") if c in codes and v.get(c)]


def bill_facts(b: dict) -> list[str]:
    """What the checks found on a bill whose credit is on hold, with the numbers a supplier needs to find the mistake."""
    v, codes = b["values"], list(dict.fromkeys([*b["itc_why"], *(b.get("warnings") or [])]))
    rs = lambda x: f"Rs {x:,.2f}"  # noqa: E731
    out = [f"Bill {v['invoice_number']} of {v['invoice_date']} from {v['supplier_name']}, total {rs(v['grand_total'] or 0)}.",
           f"The input tax credit of {rs(books.tax(v))} is on hold."]
    for c in codes:
        if c == "total_sum":
            parts = " + ".join(rs(v[k]) for k in B.AMOUNTS[:-1] if v.get(k))
            out.append(f"The bill total {rs(v['grand_total'])} does not fit: {parts} is {rs(round(sum(v[k] or 0 for k in B.AMOUNTS[:-1]), 2))}.")
        elif c == "tax_amount":
            want = round(sum((a or 0) * (r or 0) for a, r in b["items"]) / 100, 2) if b["items"] and all(r is not None for _, r in b["items"]) else None
            out.append(f"The GST on the bill is {rs(books.tax(v))}, but the items and their GST rates give {rs(want)}." if want is not None else WHY[c])
        elif c == "tax_type":
            sup, pos = (v.get("supplier_gstin") or "")[:2], v.get("place_of_supply")
            if sup and pos:
                need = "CGST and SGST in equal parts" if sup == pos else "IGST"
                has = " and ".join(t.upper() for t in B.TAXES if v[t]) or "no tax"
                out.append(f"The supplier is in state {sup} and the place of supply is state {pos}, so the bill needs {need}. It shows {has}.")
            else:
                out.append(WHY[c])
        elif c in ("supplier_gstin", "buyer_gstin") and v.get(c):
            out.append(f"The {c.split('_')[0]} GSTIN {v[c]} is not a valid GSTIN: its check digit is wrong.")
        elif c == "date_range":
            out.append(f"The bill date {v['invoice_date']} is in the future or before GST started.")
        elif c in PLAIN:
            out.append(PLAIN[c])
        elif c not in ("items_missing",):
            out.append(WHY.get(c, c))
    return list(dict.fromkeys(out))


def bill_note(ask, b: dict) -> dict:
    """For a bill on hold: a message to the supplier if the supplier has to act, else a note for the owner."""
    facts = bill_facts(b)
    to_supplier = bool(FOR_SUPPLIER & set(b["itc_why"]))
    task = ("Write a short, polite message to the supplier: name the bill, say what is wrong with it, and ask for a corrected tax invoice."
            if to_supplier else "Write a short note for the shop owner: name the bill and say why its input tax credit is on hold.")
    s = say(ask, task, facts, ([b["values"]["invoice_number"]] if b["values"]["invoice_number"] else []) + (named_faults(b) if to_supplier else []), most_words=110,
            fallback=" ".join(facts) + " Please send a corrected tax invoice." if to_supplier else None,
            forbid=((r"credit (can|may) (now )?be claimed", "it says that the credit can be claimed"), (r"\[[^\]]*\]", "it has an empty place in square brackets"),
                    (r"checking program", "it speaks of the checking program"), (r"\bpayments?\b", "it speaks of a payment, which is not in the facts"), (r"(find|is|are) (attached|enclosed)", "it says that something is attached, but nothing is"), *(() if to_supplier else ((r"\b(dear|regards)\b", "it is written like a letter"),))))
    return {"text": s.text, "by": s.by, "to": "supplier" if to_supplier else "owner", "facts": facts, "tries": s.tries}

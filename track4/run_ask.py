"""Test of "Ask the books": Patram with the engine against Patram alone with the same register as text.

The registers are made from the labels of the test bills (true values), so only the question step is measured here.
The gold answers are calculated below in plain Python, without the engine.

  python track4/run_ask.py --set dev                 # the questions the prompts were tuned on
  python track4/run_ask.py --set test                # other bills and other wordings, run once
  python track4/run_ask.py --set final               # bills and wordings of a third set, run once after the repairs
  python track4/run_ask.py --set test --from-cache   # score the saved answers again
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import ask_books as A  # noqa: E402
import books  # noqa: E402
import run_track4 as R  # noqa: E402
from engines.say import tokens  # noqa: E402

TODAY = date(2026, 11, 15)
MONTH = "January February March April May June July August September October November December".split()
HI = "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()


def register(name: str, skip: int = 0, most: int = 60) -> list[dict]:
    out = []
    for i, c in enumerate(R.cases_of(name)[skip:skip + most], 1):
        v, lines = R.gold_of(c), c["gold_fields"]["line_items"]
        if v["invoice_date"] is None or v["invoice_date"] > TODAY.isoformat() or any(v[k] is None for k in A.B.AMOUNTS):
            continue
        v["supplier_name"] = re.sub(r"\s*\(.*?\)", "", v["supplier_name"]).strip()  # the made-up kinds of shop in brackets
        items = [[x["amount"], x.get("gst_rate_percent") if x.get("gst_rate_percent") is not None else c["gold_fields"].get("gst_rate_percent")] for x in lines]
        state, why = books.itc(v, items, c["gold_fields"].get("document_title"), TODAY)
        out.append({"id": i, "values": v, "items": items, "itc": state, "itc_why": why})
    return out


# Wordings. The test set uses other sentences than the development set.
ASK = {
    "dev": {
        "count_month": "How many bills do we have for {m}?", "sum_supplier": "What is the total of all bills from {s}?",
        "claim": "How much input tax credit can we claim for {m}?", "hold": "How much input tax credit is on hold in total?",
        "biggest": "Which bill has the largest total?", "top_supplier": "Which supplier did we buy the most from?",
        "diff": "How much more taxable value did we have in {m} than in {m2}?", "bill": "What is the total of bill {b}?",
        "above": "How many bills are above {x} rupees?", "average": "What is the average bill total?",
        "share": "What percentage of the total purchase value comes from {s}?", "igst": "How much IGST did we pay in {m}?",
        "rate": "What is the taxable value of goods at 18% GST?", "range": "What did we buy in total from {m2} to {m}, by bill total?",
        "none1": "How much did we sell in {m}?", "none2": "What is the phone number of {s}?", "hi_count": "{h} में कितने बिल हैं?", "hi_hold": "कुल कितना इनपुट टैक्स क्रेडिट रुका हुआ है?"},
    "test": {
        "count_month": "Number of purchase bills dated {m}?", "sum_supplier": "How much have we been billed by {s} altogether?",
        "claim": "For {m}, what ITC are we allowed to take?", "hold": "What amount of ITC is blocked at the moment?",
        "biggest": "Who sent us our most expensive bill?", "smallest": "Which bill is the smallest one by bill total?",
        "top_supplier": "From whom did we purchase the most, going by taxable value?",
        "diff": "Compare the taxable value of {m} with {m2}: how big is the difference?", "bill": "How much GST is on bill number {b}?", "date": "When was bill {b} issued?",
        "above": "Count the bills that are worth more than Rs {x}.", "average": "On average, how large is one of our bills?",
        "share": "Which share, in per cent, of all our bill totals went to {s}?", "igst": "Total IGST for {m}, please.",
        "rate": "How much taxable value falls under the 5% rate?", "range": "Add up the GST of all bills from {m2} through {m}.",
        "count_hold": "How many bills have their credit on hold?", "claim_supplier": "How much credit can we claim on the bills of {s}?",
        "none1": "What were our sales in {m}?", "none2": "Have we already paid {s}?", "none3": "How many bags of cement are in stock?",
        "hi_count": "{h} के कितने बिल दर्ज हैं?", "hi_sum": "{s} के सभी बिलों का कुल योग कितना है?", "hi_big": "सबसे बड़ा बिल किस सप्लायर का है?",
        "hi_claim": "{h} के लिए हम कितना इनपुट टैक्स क्रेडिट ले सकते हैं?"},
    # Written after the first test, when its mistakes had been seen and repaired, and before any run on it.
    "final": {
        "count_month": "How many invoices came in during {m}?", "sum_supplier": "What do the bills of {s} add up to?",
        "claim": "Input tax credit available to us for {m}?", "hold": "Tell me the total credit that is on hold.",
        "biggest": "Which supplier's bill has the highest amount?", "smallest": "What is the number of our cheapest bill?",
        "top_supplier": "Who is our biggest supplier by total purchases before tax?",
        "diff": "By how much do purchases before tax differ between {m} and {m2}?", "bill": "What tax was charged on bill {b}?", "date": "On which day was bill {b} made out?",
        "above": "How many of our bills exceed {x} rupees?", "average": "What does a typical bill come to, taking the mean of all bill totals?",
        "share": "{s} accounts for what percentage of our total billing?", "igst": "How much IGST have we paid in {m}?",
        "rate": "Taxable value of everything taxed at 18%?", "range": "What is the total of the bills dated from {m2} up to {m}?",
        "count_hold": "For how many bills is the credit on hold?", "claim_supplier": "What credit may we claim from purchases at {s}?",
        "none1": "What profit did we make in {m}?", "none2": "What is the website of {s}?", "none3": "How many people work for us?",
        "hi_count": "{h} में हमें कितने बिल मिले?", "hi_sum": "{s} से हमने कुल कितने का माल खरीदा, बिल के कुल योग से?", "hi_big": "किस सप्लायर का बिल सबसे ज़्यादा रकम का है?",
        "hi_claim": "{h} का कितना इनपुट टैक्स क्रेडिट लिया जा सकता है?"}}


def questions(split: str, reg: list[dict], seed: int) -> list[dict]:
    rng, out = random.Random(seed), []
    V = [b["values"] for b in reg]
    by_month, by_sup = defaultdict(list), defaultdict(list)
    for b in reg:
        by_month[b["values"]["invoice_date"][:7]].append(b)
        by_sup[b["values"]["supplier_name"]].append(b)
    many = [s for s in by_sup if len(by_sup[s]) > 1] or list(by_sup)
    money = lambda x: round(x, 2)  # noqa: E731
    total = lambda bs, k="grand_total": money(sum(b["values"][k] for b in bs))  # noqa: E731
    tax = lambda bs: money(sum(books.tax(b["values"]) for b in bs))  # noqa: E731
    for kind, wording in ASK[split].items():
        m, m2 = sorted(rng.sample(sorted(by_month), 2), reverse=True)
        if kind == "igst":
            m = rng.choice([x for x in by_month if total(by_month[x], "igst")])
        s, b = rng.choice(many), rng.choice([b for b in reg if b["values"]["invoice_number"]])
        x = rng.choice([5000, 20000, 50000, 100000])
        name = lambda ym: f"{MONTH[int(ym[5:]) - 1]} {ym[:4]}"  # noqa: E731
        q = wording.format(m=name(m), m2=name(m2), s=s, b=b["values"]["invoice_number"], x=f"{x:,}", h=f"{HI[int(m[5:]) - 1]} {m[:4]}")
        held = [z for z in reg if z["itc"] == "blocked"]
        ok = lambda bs: [z for z in bs if z["itc"] == "claim"]  # noqa: E731
        k = kind.replace("hi_", "")
        if k in ("count_month", "count"): gold = len(by_month[m])
        elif k in ("sum_supplier", "sum"): gold = total(by_sup[s])
        elif k == "claim": gold = tax(ok(by_month[m]))
        elif k == "claim_supplier": gold = tax(ok(by_sup[s]))
        elif k == "hold": gold = tax(held)
        elif k == "count_hold": gold = len(held)
        elif k in ("biggest", "big", "smallest"):
            pick = min if k == "smallest" else max
            w = pick(V, key=lambda v: v["grand_total"])
            gold = [w["invoice_number"]] if k == "smallest" else [w["supplier_name"]]
        elif k == "top_supplier": gold = [max(by_sup, key=lambda z: total(by_sup[z], "taxable_value"))]
        elif k == "diff": gold = abs(money(total(by_month[m], "taxable_value") - total(by_month[m2], "taxable_value")))
        elif k == "bill": gold = b["values"]["grand_total"] if split == "dev" else books.tax(b["values"])
        elif k == "date": gold = date.fromisoformat(b["values"]["invoice_date"])
        elif k == "above": gold = sum(v["grand_total"] > x for v in V)
        elif k == "average": gold = money(sum(v["grand_total"] for v in V) / len(V))
        elif k == "share": gold = money(100 * total(by_sup[s]) / total(reg))
        elif k == "igst": gold = total(by_month[m], "igst")
        elif k == "rate":
            want = 5 if split == "test" else 18
            gold = money(sum(r["taxable"] for z in reg for r in books.lines(z) if r["rate"] == want))
        elif k == "range":
            z = [b for ym in by_month for b in by_month[ym] if m2 <= ym <= m]
            gold = tax(z) if split == "test" else total(z)
        else: gold = None
        out.append({"kind": kind, "question": q, "gold": gold})
    return out


REFUSE = re.compile(r"\b(does not|do not|doesn't|not) (hold|contain|have|include|show|provide|mention|list|available|given|specified|recorded|in the)|cannot be (found|answered|determined)|no information|not possible|नहीं", re.I)


def judge(text: str, gold) -> str:
    """right, wrong, or none (= says that it does not know)"""
    if gold is None:
        return "right" if REFUSE.search(text) else "wrong"
    if isinstance(gold, list):
        return "right" if all(g.lower() in text.lower() for g in gold) else "none" if REFUSE.search(text) or "could not be turned" in text else "wrong"
    have = tokens(text)
    if isinstance(gold, date):
        ok = gold.isoformat() in text or {str(gold.day), str(gold.year)} <= have and (MONTH[gold.month - 1].lower() in text.lower() or str(gold.month) in have)
        return "right" if ok else "none" if REFUSE.search(text) else "wrong"
    # one decimal less is still right for an amount or a percentage; a count must be exact
    nums = [float(x) for x in have if re.fullmatch(r"-?\d+(\.\d+)?", x)]
    close = 0 if isinstance(gold, int) else 0.06
    if any(abs(abs(n) - gold) <= close for n in nums) or gold == 0 and re.search(r"\b(no|none|zero)\b", text.lower()):
        return "right"
    return "none" if REFUSE.search(text) or "could not be turned" in text else "wrong"


ALONE = """This is the purchase register of a small shop. Credit = input tax credit (ITC) of the bill.
{table}

Question: {q}
Work out the answer from the rows above and give it in one or two sentences, in the language of the question. Say that the register does not hold it only if no column holds what is asked."""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", default="dev", choices=["dev", "test", "final"])
    ap.add_argument("--from-cache", action="store_true")
    ap.add_argument("--base-url")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    from engines.patram import Text

    ask = Text(HERE / "answers" / "ask_books.jsonl", online=not a.from_cache, base_url=a.base_url, per_minute=45)
    plan = {"dev": [("fresh", 11), ("fresh", 12)], "test": [("fresh3", 21), ("public", 22), ("fresh3", 23)],
            "final": [("public", 31, 60), ("public", 32, 120), ("public", 33, 60)]}[a.set]
    jobs = []
    for name, seed, *skip in plan:
        reg = register(name, *skip)
        t = A.tables(reg)[0]
        text = "\n".join(" | ".join("" if c is None else str(c) for c in r) for r in [t.columns, *t.rows])
        jobs += [(name + "".join(f"+{x}" for x in skip), reg, text, q) for q in questions(a.set, reg, seed)]
    seen, work = set(), []
    for j in jobs:
        if (j[0], j[3]["question"]) not in seen:  # a question without a name or month is the same in every draw
            seen.add((j[0], j[3]["question"]))
            work.append(j)

    def one(j):
        name, reg, text, q = j
        return A.answer(ask, q["question"], reg), ask(ALONE.format(table=text, q=q["question"]), 260)

    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(one, work))
    rows = []
    for (name, reg, _, q), (g, alone) in zip(work, got):
        r = {"register": name, **q, "gold": str(q["gold"]), "engine": judge(g["text"], q["gold"]), "alone": judge(alone, q["gold"]), "answer": g, "alone_text": alone}
        rows.append(r)
        if a.show and (r["engine"] != "right" or a.show):
            print(f"\n[{name}] {q['kind']}: {q['question']}   gold {q['gold']}\n  engine {r['engine']} ({g['by']}): {g['text']}\n    orders {json.dumps(g['orders'], ensure_ascii=False)}"
                  f"\n  alone {r['alone']}: {alone[:300]}")
    n = len(rows)
    out = {"questions": n}
    print(f"\n{a.set}: {n} questions")
    for name, key in (("Patram alone (register as text)", "alone"), ("Patram + engine + Patram", "engine")):
        c = Counter(r[key] for r in rows)
        out[key] = dict(c)
        print(f"  {name:32} right {c['right']}/{n} = {c['right'] / n:.1%}   wrong {c['wrong']}   says it does not know {c['none']}")
    out["by_patram"] = sum(r["answer"]["by"] == "patram" for r in rows if r["answer"]["found"])
    out["found"] = sum(r["answer"]["found"] for r in rows)
    out["orders_corrected"] = sum(len(r["answer"]["orders"]) > 1 and r["answer"]["found"] for r in rows)
    print(f"  final sentence written by Patram {out['by_patram']}/{out['found']}; orders corrected after a refusal {out['orders_corrected']}")
    (HERE / "results" / f"ask_{a.set}.json").write_text(json.dumps({"summary": out, "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

"""Are the tax returns and the forms for the bank worked out right? crosscheck.py compares the statements with Beancount, which knows no GST. Here every figure of the forms is
worked out a second time, from the raw lines of the journal, with exact decimals and by another way than ledger.py and reports.py.

  python track4/crosscheck_tax.py                  # two runs of 40 trucks and 100 invented shops, under a minute; writes results/CROSSCHECK_TAX.md
  python track4/crosscheck_tax.py --db <ledger.db> # the journal of an installation, read only

Which rule each form is held to:
  GSTR-3B   tax and credit are the lines of the tax accounts. Set-off, sections 49, 49A, 49B and rule 88A: IGST credit first, on IGST before the other two; CGST and SGST credit never pay each other;
            and no way that keeps these rules needs less cash (found as the smallest cut of a flow, not by trying an order)
  GSTR-1    each sale stands in one table: with a GSTIN in 4A; without one, to another state and above 1 lakh rupees, in 5; other taxed sales in 7; untaxed in 8. Table 12 holds all of them
  GSTR-9    the months of GSTR-3B added up
  ITR-4     section 44AD: 6% of the turnover through the bank, 8% of the rest
  Bank      highest finance = the working capital gap less the larger of the least own part and the own part that is there; drawing power = paid stock and debtors up to 90 days, less the margin

What it does not show: that the journal is right, that a bill was booked for the right purpose, or that the portal takes the form. The rules above are our reading of the law; no accountant has looked at them.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import crosscheck as C  # noqa: E402
import ledger as L  # noqa: E402  the invented sales are made with it, and the days of a period
import reports as R  # noqa: E402

ZERO, KINDS = Decimal(0), ("IGST", "CGST", "SGST")
D = lambda x: Decimal(repr(x)) if isinstance(x, float) else Decimal(x or 0)  # noqa: E731
cent = lambda x: x.quantize(Decimal("0.01"), ROUND_HALF_UP)  # noqa: E731


def least_cash(due: dict, credit: dict) -> Decimal:
    """The least cash that the rules allow. IGST credit goes to IGST first; what remains is a flow from credits to taxes, and the most that can flow is the smallest cut."""
    first = min(due["IGST"], credit["IGST"])
    due, credit = {**due, "IGST": due["IGST"] - first}, {**credit, "IGST": credit["IGST"] - first}
    may = {"IGST": set(KINDS), "CGST": {"CGST", "IGST"}, "SGST": {"SGST", "IGST"}}
    cuts = []
    for n in range(8):  # the credits on this side of the cut; every tax that they may pay has to be cut
        here = {k for i, k in enumerate(KINDS) if n >> i & 1}
        cuts.append(sum((credit[k] for k in KINDS if k not in here), ZERO) + sum((due[t] for t in set().union(*(may[k] for k in here))), ZERO))
    return sum(due.values(), ZERO) - min(cuts)


class Raw:
    """The journal as plain lines (day, voucher, account, amount), debit above zero."""

    def __init__(self, vouchers: dict):
        self.v = vouchers
        self.lines = [(x["date"], x, acc, p, D(d) - D(c)) for _, x in sorted(vouchers.items()) for acc, p, d, c in x["lines"]]

    def at(self, test, b: str, a: str = "") -> Decimal:
        fits = test if callable(test) else lambda acc: acc == test
        return sum((x for d, _, acc, _, x in self.lines if a <= d <= b and fits(acc)), ZERO)

    def stock(self, b: str):
        """(value, known) of the last count; the opening balances count as one."""
        opened = [x for x in self.v.values() if x["kind"] == "opening"]
        some = [x for x in opened if any(acc == "Stock" for acc, *_ in x["lines"])] or opened
        got = [(x["date"], 1, k, D(x["value"])) for k, x in self.v.items() if x["kind"] == "stock" and x["date"] <= b]
        got += [(x["date"], 0, "", sum((D(d) for acc, _, d, _ in x["lines"] if acc == "Stock"), ZERO)) for x in some if x["date"] <= b]
        return (max(got)[3], True) if got else (ZERO, False)

    def open(self, account: str, b: str) -> list[tuple[int, Decimal]]:
        """[(days, still open)]: a payment goes to the bill it names, then to the oldest of the same name, then to the oldest of all."""
        sign = 1 if account == "Trade receivables" else -1
        key = {id(x): k for k, x in self.v.items()}
        moves = [(d, key[id(x)], (p or x["party"]).casefold(), x.get("pays") or "", sign * n) for d, x, acc, p, n in self.lines if acc == account and d <= b]
        bills = [[d, k, p, n] for d, k, p, _, n in sorted(moves, key=lambda m: m[:2]) if n > 0]
        paid = [[p, to, -n] for _, _, p, to, n in sorted(moves, key=lambda m: m[:2]) if n < 0]
        for way in range(3):
            for m in paid:
                for i in bills:
                    if way == 2 or (i[1] == m[1] if way == 0 else i[2] == m[0]):
                        x = min(m[2], i[3])
                        m[2] -= x
                        i[3] -= x
        return [((date.fromisoformat(b) - date.fromisoformat(d)).days, n) for d, _, _, n in bills if n]


def compare(vouchers: dict, today: date) -> tuple[dict[str, int], list[str]]:
    """({form: figures compared}, the ones that differ) for every month and year in the books."""
    raw, n, wrong = Raw(vouchers), defaultdict(int), []

    def same(form: str, where: str, ours, theirs) -> None:
        if ours is None:  # printed as "not available"
            return
        n[form] += 1
        if abs(D(ours) - cent(theirs)) > Decimal("0.01"):  # one paisa: the program rounds each line
            wrong.append(f"{form} {where}: printed {D(ours):,.2f}, worked out {theirs:,.2f}")

    def rows(form: str, period: str) -> dict:
        return {(p["title"], y["c"][0]): y["c"][1:] for p in R.make(form, vouchers, period, today)["parts"] for y in p["rows"]}

    periods = L.periods(vouchers, today)
    months, years = [p for p in periods if L.span(p, today)[0][:7] == p], [p for p in periods if L.span(p, today)[0][:7] != p]
    taxed = lambda acc: acc.startswith("Sales GST") and acc != "Sales GST 0%"  # noqa: E731
    cash_of: dict[str, list] = {}
    # ---- every month from the first entry on: a month without an entry has a return too
    all_months, m = [], min(months)
    while m <= max(months):
        all_months.append(m)
        m = f"{int(m[:4]) + (m[5:] == '12')}-{int(m[5:]) % 12 + 1:02d}"
    before = dict.fromkeys(KINDS, ZERO)
    for m in all_months:
        a, b = L.span(m, today)
        due, new = {t: -raw.at("Output " + t, b, a) for t in KINDS}, {t: raw.at("Input " + t, b, a) for t in KINDS}
        in_bills = {t: sum((x for d, y, acc, _, x in raw.lines if y["kind"] == "bill" and a <= d <= b and acc == "Input " + t), ZERO) for t in KINDS}
        own = {t: sum((D(g[t.lower()]) for x in vouchers.values() if x["kind"] == "bill" and x["itc"] == "none" and a <= x["date"] <= b for g in x["gst"]), ZERO) for t in KINDS}
        r = rows("gstr3b", m)
        same("GSTR-3B", f"{m} 3.1(a) value", r["3.1 Sales and tax on them", "(a) Taxable sales"][0], -raw.at(taxed, b, a))
        same("GSTR-3B", f"{m} 3.1(c)", r["3.1 Sales and tax on them", "(c) Nil rated and exempt"][0], -raw.at("Sales GST 0%", b, a))
        far = [x for x in vouchers.values() if x["kind"] == "sale" and a <= x["date"] <= b and x["inter"] and not x["gstin"]]
        same("GSTR-3B", f"{m} 3.2 IGST", r["3.2 Of these, to unregistered customers in other states", "Total"][1], sum((D(c) - D(d) for x in far for acc, _, d, c in x["lines"] if acc == "Output IGST"), ZERO))
        paid, left = {}, {}
        for i, t in enumerate(KINDS):
            same("GSTR-3B", f"{m} 3.1(a) {t}", r["3.1 Sales and tax on them", "(a) Taxable sales"][i + 1], due[t])
            same("GSTR-3B", f"{m} 4(A)(5) {t}", r["4 Input tax credit", "(A)(5) All other credit"][i], in_bills[t] + own[t])
            same("GSTR-3B", f"{m} 4(B)(1) {t}", r["4 Input tax credit", "(B)(1) Not allowed, section 17(5)"][i], own[t])
            same("GSTR-3B", f"{m} 4(C) {t}", r["4 Input tax credit", "(C) Net credit"][i], in_bills[t])
            tax, *by, cash = map(D, r["6.1 Payment of tax", t])  # by the credit of IGST, CGST, SGST
            paid[t] = [*by, cash]
            same("GSTR-3B", f"{m} 6.1 {t} is paid completely", float(tax), sum(by) + cash)
            same("GSTR-3B", f"{m} 6.1 {t}", float(tax), due[t])
            same("GSTR-3B", f"{m} credit {t} from earlier months", r["Credit account", "From earlier months"][i], before[t])
        have = {t: before[t] + new[t] for t in KINDS}
        for i, t in enumerate(KINDS):
            left[t] = have[t] - sum(paid[k][i] for k in KINDS)
            same("GSTR-3B", f"{m} credit {t} left", r["Credit account", "Left for the next month"][i], left[t])
            n["GSTR-3B"] += 1
            if left[t] < 0:
                wrong.append(f"GSTR-3B {m}: more {t} credit used than there was")
        same("GSTR-3B", f"{m} cash, the least that the rules allow", float(sum(paid[t][3] for t in KINDS)), least_cash(due, have))
        n["GSTR-3B"] += 3
        if paid["CGST"][2] or paid["SGST"][1]:
            wrong.append(f"GSTR-3B {m}: CGST and SGST credit pay each other")
        if paid["IGST"][0] != min(due["IGST"], have["IGST"]):
            wrong.append(f"GSTR-3B {m}: IGST credit does not go to IGST first")
        if left["IGST"] and any(paid[t][k] for t in KINDS for k in (1, 2)):
            wrong.append(f"GSTR-3B {m}: other credit is used while IGST credit is left")
        cash_of[m] = [sum(paid[t][3] for t in KINDS), sum(due.values()), sum(new.values()), sum(sum(paid[t][:3]) for t in KINDS), sum(left.values()), -raw.at(lambda acc: acc.startswith("Sales"), b, a), paid]
        before = left
        # ---- GSTR-1
        g = R.make("gstr1", vouchers, m, today)["parts"]
        where: dict = {k: [ZERO] * 4 for k in "4578"}
        for x in (x for x in vouchers.values() if x["kind"] == "sale" and a <= x["date"] <= b):
            line = {acc: D(c) - D(d) for acc, _, d, c in x["lines"]}
            value, total = sum((y for acc, y in line.items() if acc.startswith("Sales")), ZERO), sum((D(d) for _, _, d, _ in x["lines"]), ZERO)
            k = "8" if "Sales GST 0%" in line else "4" if x["gstin"] else "5" if x["inter"] and total > 100000 else "7"
            where[k] = [p + q for p, q in zip(where[k], [value, *(line.get("Output " + t, ZERO) for t in KINDS)])]
        for p in g[:3]:
            for i, what in enumerate(("value", *KINDS)):
                same("GSTR-1", f"{m} table {p['title'][0]} {what}", float(sum(D(y["c"][i - 4]) for y in p["rows"])), where[p["title"][0]][i])
        same("GSTR-1", f"{m} table 8", g[3]["rows"][0]["c"][1], where["8"][0])
        for i, what in enumerate(("value", *KINDS)):
            same("GSTR-1", f"{m} table 12 {what}", float(sum(D(y["c"][i - 4]) for y in g[4]["rows"])), sum(x[i] for x in where.values()))
    for p in years:
        a, b = L.span(p, today)
        mine = [m for m in all_months if a[:7] <= m <= b[:7]]
        # ---- GSTR-9 and the history
        r = rows("gstr9", p)
        same("GSTR-9", f"{p} 4N", r["4 Sales on which tax is payable", "N Total"][0], -raw.at(taxed, b, a))
        same("GSTR-9", f"{p} 5N", r["5 Sales without tax", "N Total turnover"][0], -raw.at(lambda acc: acc.startswith("Sales"), b, a))
        for i, t in enumerate(KINDS):
            same("GSTR-9", f"{p} 7J {t}", r["7 Credit given back", "J Net credit"][i], sum((x for d, y, acc, _, x in raw.lines if y["kind"] == "bill" and a <= d <= b and acc == "Input " + t), ZERO))
            same("GSTR-9", f"{p} 9 {t} payable", r["9 Tax payable and paid", t][0], -raw.at("Output " + t, b, a))
            same("GSTR-9", f"{p} 9 {t} by credit", r["9 Tax payable and paid", t][1], sum(sum(cash_of[m][6][t][:3]) for m in mine))
            same("GSTR-9", f"{p} 9 {t} in cash", r["9 Tax payable and paid", t][2], sum(cash_of[m][6][t][3] for m in mine))
        h = rows("gsthistory", p)
        for m in mine:
            for x, y in zip([h["Month by month", m][k] for k in (0, 1, 2, 3, 4, 6)], [cash_of[m][k] for k in (5, 1, 2, 3, 0, 4)]):
                same("GST History", m, x, y)
        # ---- the income tax form
        r, got = rows("itr4", p), {"bank": ZERO, "cash": ZERO, "credit": ZERO}
        for x in (x for x in vouchers.values() if x["kind"] == "sale" and a <= x["date"] <= b):
            net, gross = sum((D(c) for acc, _, _, c in x["lines"] if acc.startswith("Sales")), ZERO), sum((D(d) for _, _, d, _ in x["lines"]), ZERO)
            for acc, _, d, _ in x["lines"]:
                if k := {"Bank": "bank", "Cash": "cash", "Trade receivables": "credit"}.get(acc):
                    got[k] += net * D(d) / gross
        s, f = "Presumptive income, section 44AD", f"Financial particulars on {b}"
        for line, x in (("E1a Turnover received through bank or UPI", got["bank"]), ("E1b Turnover received in cash", got["cash"]), ("E1c Other turnover (credit)", got["credit"]), ("E1 Turnover", sum(got.values())),
                        ("E2a 6% of E1a", got["bank"] * 6 / 100), ("E2b 8% of E1b and E1c", (got["cash"] + got["credit"]) * 8 / 100)):
            same("ITR-4", f"{p} {line}", r[s, line][0], x)
        for line, x in (("E15 Sundry creditors", -raw.at("Trade payables", b)), ("E12 Secured loans", -raw.at("Term loan", b) - raw.at("Cash credit from bank", b)), ("E18 Fixed assets", raw.at("Equipment", b)), ("E19 Inventories", raw.stock(b)[0]),
                        ("E20 Sundry debtors", raw.at("Trade receivables", b)), ("E21 Bank", raw.at("Bank", b)), ("E22 Cash", raw.at("Cash", b))):
            same("ITR-4", f"{p} {line}", r[f, line][0], x)
    for p in periods:
        a, b = L.span(p, today)
        # ---- who owes whom, and since when
        for form, account in (("payables", "Trade payables"), ("receivables", "Trade receivables")):
            items, r = raw.open(account, b), rows(form, p)
            for name, low, high in (("Up to 15 days", -9999, 15), ("16 to 45 days", 16, 45), ("46 to 90 days", 46, 90), ("91 to 180 days", 91, 180), ("More than 180 days", 181, 10**6)):
                same("Bills to pay, Customers who owe", f"{p} {account} {name}", r["By age", name][0], sum((x for d, x in items if low <= d <= high), ZERO))
        r = rows("cash", p)
        same("Money of the company", p, r["Cash and bank together", "Company"][3], raw.at("Cash", b) + raw.at("Bank", b))
        # ---- the bank: stock statement
        stock, known = raw.stock(b)
        good = max(ZERO, stock + raw.at("Trade payables", b)) + sum((x for d, x in raw.open("Trade receivables", b) if d <= 90), ZERO)
        r = rows("stock", p)
        if known:
            same("Stock statement", f"{p} drawing power", r["Drawing power", "Drawing power"][1], good * 70 / 100)
            same("Stock statement", f"{p} still free", r["Drawing power", "Still free"][1], good * 70 / 100 + raw.at("Cash credit from bank", b))
        if p in years:  # ---- the bank: finance that can be asked for
            last = max(m for m in all_months if m <= b[:7])
            tax = sum(cash_of[m][0] for m in all_months if m <= last) - raw.at("GST paid in cash", b)
            limit, others = -raw.at("Cash credit from bank", b), -raw.at("Trade payables", b) + max(tax, ZERO)
            assets = stock + sum(raw.at(x, b) for x in ("Trade receivables", "Cash", "Bank", "Deposits and advances", L.HOLD)) + cash_of[last][4] + max(-tax, ZERO)
            gap, own = assets - others, assets - others - limit
            r, t = rows("working", p), "Bank finance that can be asked for"
            same("Working capital", f"{p} gap", r[t, "Working capital gap"][0], gap)
            for i, least in enumerate((gap / 4, assets / 4)):
                same("Working capital", f"{p} highest finance, method {i + 1}", r[t, "Highest bank finance"][i], max(ZERO, gap - max(least, own)))
            same("Working capital", f"{p} sales", r["Operating statement", "Net sales"][0], -raw.at(lambda acc: acc.startswith("Sales"), b, a))
            same("Loan form", f"{p} sales", rows("loan", p)["Past performance", "Net sales"][1], -raw.at(lambda acc: acc.startswith("Sales"), b, a))
            same("Loan form", f"{p} loan", rows("loan", p)["Loans now", "Term loan"][0], -raw.at("Term loan", b))
    return dict(n), wrong


def invented(seed: int) -> dict[str, dict]:
    """The shops of crosscheck.py, with what the forms ask for as well: customers with a GSTIN, large sales to other states, HSN codes,
    and credit from before that differs between CGST and SGST. Without that difference a wrong order of the set-off would not be seen: bills and sales always carry the two in equal parts."""
    v, r = C.invented(seed), random.Random(f"forms {seed}")
    v["o"] = L.opening("2026-01-01", cash=5e4, bank=9e5, stock=round(r.uniform(1, 3e5), 2), payables=round(r.uniform(1, 6e4), 2), **{f"credit_{t}": round(r.uniform(0, 4e4) if r.random() < .8 else 0, 2) for t in L.TAXES})
    for i in range(r.randrange(4, 25)):
        far, reg = r.random() < .5, r.random() < .5
        day = date(2026, r.randrange(1, 13), r.randrange(1, 15))
        v[f"t{i}"] = L.sale(day, r.choice(L.RATES), 0, round(r.uniform(1, 2e5), 2), round(r.uniform(0, 1e5), 2), f"Customer {i % 5}", "27ZZZFX4208G6ZD" if reg else "", f"T/{i}", r.choice(("7318", "9965", "")), far, "24" if far else "27")
    return v


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db")
    ap.add_argument("--shops", type=int, default=100)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sets = [(a.db, [C.from_db(a.db)])] if a.db else [("the 40 trucks of the flow test", [json.loads(C.JOURNAL.read_text(encoding="utf-8"))]), ("40 other trucks, with their transport", [json.loads(C.THIRD.read_text(encoding="utf-8"))]),
                                                   (f"{a.shops} invented shops", [invented(i) for i in range(a.shops)])]
    total, bad, out = defaultdict(int), [], ["| Journal | Entries | Figures compared | Different |", "|---|---|---|---|"]
    for title, journals in sets:
        got = [compare(v, date.today() if a.db else date.fromisoformat(max(x["date"] for x in v.values()))) for v in journals]
        diff = [w for _, x in got for w in x]
        bad += diff
        for n, _ in got:
            for k, x in n.items():
                total[k] += x
        out.append(f"| {title} | {sum(map(len, journals)):,} | {sum(sum(n.values()) for n, _ in got):,} | {len(diff)} |")
    text = "\n".join(["# The tax returns and the forms for the bank, worked out a second time", "", *out, "", "| Form | Figures compared |", "|---|---|", *(f"| {k} | {n:,} |" for k, n in total.items()), *(["", *(f"- {x}" for x in bad[:50])] if bad else []), "", __doc__.split("\n\n")[-1]])
    if not a.db:
        (HERE / "results" / "CROSSCHECK_TAX.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

"""Are the statements worked out right? A second, independent bookkeeping program (Beancount, https://beancount.github.io) gets the same journal and works out its own balances;
they are compared, to the paisa, with the figures that the reports of G2B print.

  pip install beancount==3.2.3                     # 0.45 MB, GPL-2.0; only this check needs it, the application does not
  python track4/crosscheck.py                      # the journals of two runs of 40 trucks and 200 invented shops; writes results/CROSSCHECK.md
  python track4/crosscheck.py --db <ledger.db>     # the journal of an installation, read only
  python track4/crosscheck.py --export books.beancount   # the 40 trucks as a Beancount file

What it shows: no line is lost, debit = credit, and trial balance, profit and loss, and balance sheet are added up right.
What it does not show: that a bill was booked to the right account, or that the tax forms are filled in as the law wants. If the journal is wrong, both programs are wrong.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sqlite3
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ledger as L  # noqa: E402
import reports as R  # noqa: E402

JOURNAL = HERE / "results" / "journal_40_trucks.json"
THIRD = HERE / "results" / "journal_40_trucks_transport.json"  # 27 December 2026: bills, 22 payments for goods and 18 for transport
ZERO = Decimal(0)
# written for this check, not taken from ledger.py: where each account stands in the books
KIND = {"Assets": ("Cash", "Bank", "Stock", "Equipment", "Trade receivables", "Deposits and advances", "Input ", "GST credit on hold", "GST paid in cash"),
        "Liabilities": ("Trade payables", "Term loan", "Cash credit from bank", "Output "), "Equity": ("Owner's capital", "Drawings"), "Income": ("Sales ", "Other income"),
        "Expenses": ("Purchases", "Salaries and wages", "Rent", "Electricity", "Transport", "Fuel", "Tolls and permits", "Telephone and internet", "Repairs", "Insurance", "Rates and taxes", "Bank charges and interest",
                     "Other expenses", "Depreciation", "Round off")}


def name(account: str) -> str:
    """The account as Beancount writes it: "Sales GST 5%" -> Income:Sales-GST-5"""
    if account == L.HOLD:
        return "Assets:GST-credit-on-hold"
    top = next((k for k, starts in KIND.items() if any(account == s or s[-1] == " " and account.startswith(s) or s == "Purchases" and account.startswith("Purchases ") for s in starts)), None)
    if not top:
        raise ValueError(f"the check does not know the account {account!r}")
    return f"{top}:" + re.sub(r"[^A-Za-z0-9]+", "-", account.replace("'", "")).strip("-")


def to_beancount(vouchers: dict[str, dict]) -> str:
    """The raw entries, nothing added up. A stock count is a pad and a balance: Beancount finds the change itself."""
    accounts = {name(acc) for v in vouchers.values() for acc, *_ in v["lines"]} | {"Assets:Stock", "Expenses:Stock-change"}
    out = ['option "title" "G2B"', 'option "operating_currency" "INR"', *(f"1990-01-01 open {a} INR" for a in sorted(accounts))]
    counts = {v["date"]: v["value"] for _, v in sorted(vouchers.items()) if v["kind"] == "stock"}  # two counts on one day: the later entry
    for k, v in sorted(vouchers.items(), key=lambda x: (x[1]["date"], x[0])):
        if v["lines"]:
            out.append(f'{v["date"]} * {json.dumps(k)}')
            out += [f"  {name(acc)}  {Decimal(repr(d)) - Decimal(repr(c)):.2f} INR" for acc, _, d, c in v["lines"]]
    for d, value in counts.items():
        out += [f"{d} pad Assets:Stock Expenses:Stock-change", f"{date.fromisoformat(d) + timedelta(days=1)} balance Assets:Stock {value:.2f} INR"]
    return "\n".join(out) + "\n"


class Books:
    """The balances as Beancount works them out."""

    def __init__(self, vouchers: dict[str, dict]):
        from beancount import loader
        from beancount.core import data
        self.entries, errors, _ = loader.load_string(to_beancount(vouchers))
        self.errors = [e.message for e in errors if "Unused Pad entry" not in e.message]  # the count was exactly what the books said
        self.moves = [e for e in self.entries if isinstance(e, data.Transaction)]

    def at(self, b: str, a: str = "", counted: bool = True) -> dict[str, Decimal]:
        from beancount.core import realization
        some = [e for e in self.moves if a <= e.date.isoformat() <= b and (counted or e.flag != "P")]
        real = realization.realize(some)
        return {x.account: sum((p.units.number for p in x.balance), ZERO) for x in realization.iter_children(real) if not x.balance.is_empty()}


def cells(report: dict) -> dict[str, object]:
    """line of the printed report -> its first figure"""
    return {(p["title"], y["c"][0]): y["c"][1] for p in report["parts"] for y in p["rows"]}


def compare(vouchers: dict[str, dict], today: date, books: Books | None = None) -> tuple[int, list[str]]:
    """(figures compared, the ones that differ) for the end of every month and year in the books."""
    books = books or Books(vouchers)
    n, wrong = 0, [f"Beancount refuses an entry: {e}" for e in books.errors]

    def same(where: str, ours, theirs: Decimal) -> None:
        nonlocal n
        if ours is None:  # printed as "not available"
            return
        n += 1
        ours = Decimal(f"{ours or 0:.2f}")
        if abs(ours - theirs) >= Decimal("0.01"):
            wrong.append(f"{where}: G2B {ours:,.2f}, Beancount {theirs:,.2f}")

    for period in L.periods(vouchers, today):
        a, b = L.span(period, today)
        plain, full, moved = books.at(b, counted=False), books.at(b), books.at(b, a)
        get = lambda s, *starts, sign=1: sign * sum((x for k, x in s.items() if any(k == t or t.endswith("*") and k.startswith(t[:-1]) for t in starts)), ZERO)  # noqa: E731
        # every account of the trial balance, in both directions
        rows = {y["c"][0]: (y["c"][1] or 0) - (y["c"][2] or 0) for p in R.make("trial", vouchers, period, today)["parts"] for y in p["rows"] if y["k"] != "total"}
        printed = {name(k): x for k, x in rows.items()}
        for k in sorted(set(printed) | {k for k, x in plain.items() if x}):
            same(f"{period} trial balance, {k}", printed.get(k, 0), plain.get(k, ZERO))
        # profit and loss of the period
        p = {k[1]: x for k, x in cells(R.make("profit", vouchers, period, today)).items() if k[0].startswith("Statement")}
        sales, other, bought, change = get(moved, "Income:Sales*", sign=-1), get(moved, "Income:Other-income", sign=-1), get(moved, "Expenses:Purchases*"), get(moved, "Expenses:Stock-change")
        spent = get(moved, "Expenses:*")
        for line, x in (("Revenue from operations (sales without GST)", sales), ("Other income", other), ("Purchases of stock-in-trade", bought), ("Changes in inventories", change),
                        ("Employee benefits", get(moved, "Expenses:Salaries-and-wages")), ("Finance cost", get(moved, "Expenses:Bank-charges-and-interest")), ("Depreciation", get(moved, "Expenses:Depreciation")),
                        ("Total expenses", spent), ("Gross profit (sales less cost of goods)", sales - bought - change), ("Profit before tax", sales + other - spent)):
            same(f"{period} profit and loss, {line}", p[line], x)
        # balance sheet on the last day
        w = {k[1]: x for k, x in cells(R.make("balance", vouchers, period, today)).items() if k[1] != "Total"}
        profit = -get(full, "Income:*") - get(full, "Expenses:*")
        gst = get(full, "Assets:Input*", "Assets:GST-paid-in-cash", "Liabilities:Output*")
        for line, x in (("Owner's capital account", get(full, "Equity:Owners-capital", sign=-1)), ("Less: drawings", get(full, "Equity:Drawings", sign=-1)), ("Profit since the books began", profit),
                        ("Owner's funds", profit - get(full, "Equity:*")), ("Long-term borrowings (term loan)", get(full, "Liabilities:Term-loan", sign=-1)), ("Short-term borrowings (cash credit)", get(full, "Liabilities:Cash-credit-from-bank", sign=-1)),
                        ("Trade payables", get(full, "Liabilities:Trade-payables", sign=-1)), ("Property, plant and equipment", get(full, "Assets:Equipment")), ("Inventories (last count)", get(full, "Assets:Stock")),
                        ("Trade receivables", get(full, "Assets:Trade-receivables")), ("Cash", get(full, "Assets:Cash")), ("Bank", get(full, "Assets:Bank")), ("Loans and advances (deposits)", get(full, "Assets:Deposits-and-advances")),
                        ("GST credit on hold", get(full, "Assets:GST-credit-on-hold"))):
            same(f"{period} balance sheet, {line}", w[line], x)
        same(f"{period} balance sheet, GST credit less GST to pay", w["GST credit to use"] + w.get("GST paid too much", 0) - w["Other current liabilities (GST to pay)"], gst)
    return n, wrong


# ---------------------------------------------------------------- journals to check
def invented(seed: int) -> dict[str, dict]:
    """A shop with every kind of entry, odd amounts and all tax rates. Invented figures."""
    r = random.Random(seed)
    day = lambda: date(2026, 1, 1) + timedelta(days=r.randrange(350))  # noqa: E731  over the end of a financial year
    money = lambda top: round(r.uniform(1, top), 2)  # noqa: E731
    v = {"o": L.opening("2026-01-01", cash=money(5e4), bank=money(9e5), stock=money(3e5), receivables=money(4e4), equipment=money(2e5), deposits=money(2e4), term_loan=money(2e5), limit=money(5e4), payables=money(6e4), credit_cgst=money(3e3), credit_sgst=money(3e3), credit_igst=money(3e3))}
    for i in range(r.randrange(5, 40)):
        rate, inter, taxable = r.choice(L.RATES), r.random() < .4, money(9e4)
        t = L.r2(taxable * rate / 100)
        tax = {"cgst": 0.0, "sgst": 0.0, "igst": t} if inter else {"cgst": L.r2(t / 2), "sgst": L.r2(t / 2), "igst": 0.0}
        b = {"id": i, "state": "done", "itc": r.choice(("claim", "claim", "claim", "blocked")), "itc_why": [], "split": [{"rate": rate, "taxable": taxable, "tax": sum(tax.values())}],
             "values": {"supplier_name": f"Synthetic {i % 7}", "supplier_gstin": None, "invoice_number": f"S/{i}", "invoice_date": day().isoformat(), "place_of_supply": None, "taxable_value": taxable, **tax, "grand_total": float(round(taxable + sum(tax.values())))}}
        v[f"b{i}"] = L.from_bill(b, r.choice(("goods", "goods", "goods", "Equipment", "own", "Repairs")))
        if r.random() < .6:
            v[f"p{i}"] = L.from_payment({"state": "paid", "paid": day().isoformat(), "bill": b["values"]}, f"b{i}")
    for i in range(r.randrange(5, 60)):
        v[f"s{i}"] = L.sale(day(), r.choice(L.RATES), money(3e4), money(5e4), r.choice((0, money(2e4))), "Synthetic customer", inter=r.random() < .3)
    for i in range(r.randrange(3, 30)):
        v[f"e{i}"] = L.expense(day(), r.choice(list(L.EXPENSES)), money(2e4), r.choice(("cash", "bank")))
    for i, kind in enumerate(L.MOVES):
        v[f"m{i}"] = L.move(kind, day(), money(2e4), r.choice(("cash", "bank")))
    for i in range(r.randrange(1, 5)):
        v[f"z{i}"] = L.count(day(), money(4e5))
    return v


def from_db(path: str) -> dict[str, dict]:
    db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        return {k: json.loads(b) for k, b in db.execute("SELECT key, body FROM vouchers WHERE gone IS NULL ORDER BY key")}
    finally:
        db.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db")
    ap.add_argument("--export")
    ap.add_argument("--shops", type=int, default=200)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    today = date.today()
    first = from_db(a.db) if a.db else json.loads(JOURNAL.read_text(encoding="utf-8"))
    if a.export:
        Path(a.export).write_text(to_beancount(first), encoding="utf-8", newline="\n")
    last = lambda v: today if a.db else date.fromisoformat(max(x["date"] for x in v.values()))  # noqa: E731  the same result on every day
    sets = [(a.db or "the 40 trucks of the flow test", [first])] + ([] if a.db else [("40 other trucks, with their transport", [json.loads(THIRD.read_text(encoding="utf-8"))]), (f"{a.shops} invented shops", [invented(i) for i in range(a.shops)])])
    out, bad = ["| Journal | Entries | Figures compared | Different |", "|---|---|---|---|"], []
    for title, journals in sets:
        got = [compare(v, last(v)) for v in journals]
        diff = [w for _, x in got for w in x]
        bad += diff
        out.append(f"| {title} | {sum(map(len, journals)):,} | {sum(n for n, _ in got):,} | {len(diff)} |")
    text = "# The reports of G2B against Beancount\n\n" + "\n".join(out) + "\n" + "".join(f"\n- {x}" for x in bad[:50]) + "\n\n" + __doc__.split("\n\n")[-1]
    if not a.db:
        (HERE / "results" / "CROSSCHECK.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

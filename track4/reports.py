"""The statements that come out of the one table of entries (ledger.py): for the owner, for the bank, for the tax office. No model here.

Every report is the same small structure, so that the screen, CSV and Excel show the same numbers:
  {"key", "group", "title", "period", "notes": [...], "checks": [[text, ok]], "parts": [{"title", "columns", "rows": [{"c": [cell, ...], "k": "" | "total" | "head"}]}]}
A cell is a text, a number (rupees), or None: not known here. None is printed as "not available" and never as zero.

The forms are drafts for the owner and the accountant. Nothing is filed. Where the lines come from:
  Balance sheet, profit and loss   ICAI, Guidance Note on Financial Statements of Non-Corporate Entities, annexure
  Loan form                        Common loan application for small businesses up to 2 crore rupees, table "past performance"
  Working capital                  the usual CMA data: operating statement, current assets and liabilities, first and second method of lending, 20% of turnover
  Stock statement                  paid stock and debtors up to 90 days, less the margin of the bank
  GSTR-1, GSTR-3B, GSTR-9          the numbers of the tables on the GST portal
  ITR-4                            section 44AD and the financial particulars of the form for assessment year 2026-27
"""
from __future__ import annotations

import csv
import io
import zipfile
from datetime import date, timedelta
from xml.sax.saxutils import escape

import books
import ledger as L

DRAFT = "Draft from the books of the shop. Not filed, not audited."
REPORTS = {  # key -> (group, title, whose period: any, month, year)
    "table": ("books", "All entries", "any"), "trial": ("books", "Trial balance", "any"), "profit": ("books", "Profit and loss", "any"), "balance": ("books", "Balance sheet", "any"),
    "payables": ("books", "Bills to pay", "any"), "receivables": ("books", "Customers who owe", "any"), "cash": ("books", "Money of the company", "any"),
    "loan": ("bank", "Loan form: past performance", "year"), "working": ("bank", "Working capital (CMA)", "year"), "stock": ("bank", "Stock statement", "any"),
    "gsthistory": ("tax", "GST history", "any"), "gstr3b": ("tax", "GSTR-3B, monthly", "month"), "gstr1": ("tax", "GSTR-1, monthly sales", "month"), "gstr9": ("tax", "GSTR-9, annual", "year"), "itr4": ("tax", "Income tax, ITR-4", "year")}
GROUPS = {"books": "Business accounts", "bank": "For the bank", "tax": "For tax"}


def row(*cells, k: str = "") -> dict:
    return {"c": list(cells), "k": k}


def part(title: str, columns: list[str], rows: list[dict]) -> dict:
    return {"title": title, "columns": columns, "rows": rows}


def period_for(key: str, period: str, vouchers: dict, today: date) -> str:
    """A monthly return for a chosen year: its last month. A yearly one for a chosen month: the year of that month."""
    want, is_month = REPORTS[key][2], L.span(period, today)[0][:7] == period
    if want == "year" and is_month:
        return L.year_of(period + "-01")
    if want == "month" and not is_month:
        return L.span(period, today)[1][:7]
    return period


def before(period: str, vouchers: dict, today: date) -> tuple[str, str] | None:
    """The period before this one, if the books had begun by then."""
    a, _ = L.span(period, today)
    last = L.day(a) - timedelta(days=1)
    b = last.isoformat()
    if not vouchers or L.start(vouchers) > b:
        return None
    return (last.replace(day=1).isoformat() if a[:7] == period else L.span(L.year_of(b), today)[0]), b


def make(key: str, vouchers: dict[str, dict], period: str, today: date, company: dict | None = None, margin: float = 30) -> dict:
    asked, period = period, period_for(key, period, vouchers, today)
    a, b = L.span(period, today)
    r = {"key": key, "group": REPORTS[key][0], "title": REPORTS[key][1], "period": period, "from": a, "to": b, "company": company or {}, "notes": [], "checks": [], "parts": []}
    if asked != period:
        r["asked"] = f"This is a {REPORTS[key][2]}ly form. It shows {period}."
    _MAKE[key](r, vouchers, a, b, before(period, vouchers, today), margin)
    if old_period := r.pop("asked", None):
        r["notes"].insert(0, old_period)
    r["notes"].insert(0, DRAFT)
    for p in r["parts"]:  # there was nothing before this period: leave its column out
        if p["columns"][-1] in ("Period before", "Before"):
            p["columns"] = p["columns"][:-1]  # a new list: two tables of a report may share one
            for y in p["rows"]:
                y["c"].pop()
    begun = L.start(vouchers)
    first = next((v["date"] for v in vouchers.values() if v["kind"] == "opening"), "")
    if old := sum(v["date"] < first for v in vouchers.values()):
        r["notes"].append(f"{old} {'entry is' if old == 1 else 'entries are'} older than the opening balances of {first}. What the opening balances hold already is then counted twice: withdraw it, or enter the opening balances for an earlier day.")
    if begun and begun > a:
        r["notes"].append(f"The books begin on {begun}. Nothing before that day is in this report.")
    return r


# ---------------------------------------------------------------- business accounts
def _table(r, v, a, b, old, _):
    t = L.table(v, a, b)
    r["parts"] = [part("", ["Date", "ID", "What", "Name", "Bill number", "Account", "Debit", "Credit", "Note", "Part"], [
        *(row(x["date"], x["txn"], x["kind"], x["party"], x["number"], x["account"], x["debit"] or "", x["credit"] or "", x["note"], L.UNITS[x["unit"]]) for x in t),
        row("", "", "", "", "", "Total", L.r2(sum(x["debit"] for x in t)), L.r2(sum(x["credit"] for x in t)), "", "", k="total")])]
    _even(r, "Debit and credit of all entries are the same", sum(x["debit"] for x in t), sum(x["credit"] for x in t))


def _even(r, text, x, y):
    r["checks"].append([text, abs(x - y) < 0.01])


def _trial(r, v, a, b, old, _):
    s = L.sums(v, "", b)
    rows = [row(k, x if x > 0 else "", -x if x < 0 else "") for k, x in sorted(s.items()) if x]
    d, c = L.r2(sum(x for x in s.values() if x > 0)), L.r2(-sum(x for x in s.values() if x < 0))
    r["parts"] = [part(f"Up to {b}", ["Account", "Debit", "Credit"], [*rows, row("Total", d, c, k="total")])]
    _even(r, "Debit and credit are the same", d, c)


def _counted(r, v, b, day):
    if not day:
        r["notes"].append("The stock was never counted, so the profit is not complete: enter a stock count.")
    elif day < b:
        r["notes"].append(f"The stock was last counted on {day}. Bills and sales after that day change the stock, so count it again for an exact profit.")


def _profit(r, v, a, b, old, _):
    x, y = L.profit(v, a, b), L.profit(v, *old) if old else None
    services = bool(v) and all(L.unit_of(e) != "goods" for e in v.values())  # a part without goods has no stock to count
    if not services and not L.stock_at(v, b)[1]:
        x = {**x, "gross": None, "profit": None, "stock_change": None}
    at = lambda k, sign=1: [x[k] if x[k] is None else sign * x[k], y[k] if y is None else sign * y[k]] if y else [x[k] if x[k] is None else sign * x[k], None]  # noqa: E731
    costs = [None if x["stock_change"] is None else x["costs"], y["costs"] if y else None]
    r["parts"] = [part("Statement of profit and loss", ["Particulars", f"{a} to {b}", f"{old[0]} to {old[1]}" if old else "Period before"], [
        row("Revenue from operations (sales without GST)", *at("sales")), row("Other income", *at("other_income")),
        row("Total income", L.r2(x["sales"] + x["other_income"]), L.r2(y["sales"] + y["other_income"]) if y else None, k="total"),
        row("Purchases of stock-in-trade", *at("purchases")), row("Changes in inventories", *at("stock_change")), row("Employee benefits", *at("staff")), row("Finance cost", *at("finance")),
        row("Depreciation", *at("depreciation")), row("Other expenses", *at("other")), row("Total expenses", *costs, k="total"),
        row("Gross profit (sales less cost of goods)", *at("gross")), row("Profit before tax", *at("profit"), k="total")])]
    if x["detail"]:
        r["parts"].append(part("Expenses in detail", ["Expense", f"{a} to {b}"], [row(k, z) for k, z in x["detail"].items()]))
    r["notes"].append("GST is not income and not a cost. Income tax is not worked out here.")
    if not services:
        _counted(r, v, b, x["stock_day"])


def _balance(r, v, a, b, old, _):
    x, y = L.balance(v, b), L.balance(v, old[1]) if old else None
    at = lambda *k: [L.r2(sum(x[i] for i in k)), L.r2(sum(y[i] for i in k)) if y else None]  # noqa: E731
    columns = ["Particulars", f"On {b}", f"On {old[1]}" if old else "Before"]
    r["parts"] = [
        part("Owner's funds and liabilities", columns, [
            row("Owner's capital account", *at("capital")), row("Less: drawings", *[None if z is None else -z for z in at("drawings")]), row("Profit since the books began", *at("profit")), row("Owner's funds", *at("owner"), k="total"),
            row("Long-term borrowings (term loan)", *at("term_loan")), row("Short-term borrowings (cash credit)", *at("limit")), row("Trade payables", *at("payables")), row("Other current liabilities (GST to pay)", *at("gst_due")),
            row("Total", *at("liabilities"), k="total")]),
        part("Assets", columns, [
            row("Property, plant and equipment", *at("equipment")), row("Inventories (last count)", *at("stock")), row("Trade receivables", *at("receivables")), row("Cash", *at("cash")), row("Bank", *at("bank")),
            row("Loans and advances (deposits)", *at("deposits")), row("GST credit to use", *at("gst_credit")), row("GST credit on hold", *at("gst_hold")), *([row("GST paid too much", *at("gst_over"))] if x["gst_over"] else []),
            row("Total", *at("assets"), k="total")])]
    _even(r, "Assets are equal to liabilities and owner's funds", x["assets"], x["liabilities"])
    if x["gst_hold"]:
        r["notes"].append("GST credit on hold is shown as an asset, but it can only be used when its bill is in order.")
    if x["cash"] < 0 or x["bank"] < 0:
        r["notes"].append("Cash or bank is below zero: an entry is missing, for example the opening balance or sales.")
    if not any(z["kind"] == "opening" for z in v.values()):
        r["notes"].append("There are no opening balances, so what the shop had before is missing.")
    _counted(r, v, b, x["stock_day"])


AGES = ((15, "Up to 15 days"), (45, "16 to 45 days"), (90, "46 to 90 days"), (180, "91 to 180 days"), (10**6, "More than 180 days"))


def _open(r, v, b, account):
    items = L.open_items(v, account, b)
    ages = [(name, L.r2(sum(i["open"] for i in items if low < i["days"] <= high or high == 15 and i["days"] <= 15))) for (high, name), low in zip(AGES, (-1, 15, 45, 90, 180))]
    total = L.r2(sum(i["open"] for i in items))
    r["parts"] = [part("By age", ["Age", "Open"], [*(row(n, x) for n, x in ages), row("Total", total, k="total")]),
                  part("One by one", ["Date", "ID", "Name", "Bill number", "Amount", "Still open", "Days"], [row(i["date"], i["txn"], i["party"], i["number"], i["amount"], i["open"], str(i["days"])) for i in items])]
    return items, total


def _cash(r, v, a, b, old, _):
    c = {u: x for u, x in L.cash_of(v, a, b).items() if x["entries"]}
    all_of = lambda k: L.r2(sum(x[k] for x in c.values()))  # noqa: E731
    table = lambda title, columns, keys: part(title, ["Part of the company", *columns], [*(row(L.UNITS[u], *(x[k] for k in keys)) for u, x in c.items()), row("Company", *map(all_of, keys), k="total")])  # noqa: E731
    r["parts"] = [table("Cash and bank together", ["At the start", "Money in", "Money out", "Now"], ("before", "in", "out", "now")), table(f"On {b}", ["In cash", "At the bank", "Customers owe", "Owed to suppliers"], ("cash", "bank", "owed_to_us", "we_owe"))]
    s = L.sums(v, "", b)
    _even(r, "The parts together are the cash and the bank account of the journal", all_of("now"), s["Cash"] + s["Bank"])
    _even(r, "At the start, plus money in, less money out, is the money now", all_of("before") + all_of("in") - all_of("out"), all_of("now"))
    r["notes"].append("Opening balances count as money at the start, for the part they were entered for. So one part can stand below zero while the company has money.")


def _payables(r, v, a, b, old, _):
    items, total = _open(r, v, b, "Trade payables")
    _even(r, "The open bills add up to the trade payables of the balance sheet", total, L.balance(v, b)["payables"]) if total else None
    if no := [(i, v[i["key"]]["refused"]) for i in items if v[i["key"]].get("refused")]:
        r["parts"].insert(0, part("Refused in Pay: do not pay these before the reason is settled", ["Date", "ID", "Name", "Bill number", "Still open", "Reason of the person", "What the program found"], [
            row(i["date"], i["txn"], i["party"], i["number"], i["open"], x["said"], x["found"]) for i, x in no]))
        r["notes"].append(f"{len(no)} of the open bills {'was' if len(no) == 1 else 'were'} refused in Pay, together {sum(i['open'] for i, _ in no):,.2f} rupees. They stay in the books until a person takes them out there.")
    late = [i for i in items if i["days"] > 45]
    if late:
        r["notes"].append(f"{len(late)} open for more than 45 days. If the supplier is a registered micro or small enterprise, the cost counts for income tax only when it is paid (15 days, or up to 45 days with a written agreement).")
    if any(i["days"] > 180 for i in items):
        r["notes"].append("After 180 days without payment the GST credit of a bill has to be given back until it is paid.")


def _receivables(r, v, a, b, old, _):
    _open(r, v, b, "Trade receivables")


# ---------------------------------------------------------------- for the bank
def _full(a: str, b: str) -> bool:
    return b[5:] == "03-31" and a[5:] == "04-01"


def _loan(r, v, a, b, old, _):
    cols = []
    for p in (old, (a, b)):
        if p:
            x, w = L.profit(v, *p), L.balance(v, p[1])
            cols.append((x["sales"], x["profit"] if x["stock_day"] else None, w["owner"], w["term_loan"], w["limit"]))
        else:
            cols.append((None,) * 5)
    say = f"This year, {'12 months' if _full(a, b) else 'up to ' + b}"
    names = ("Net sales", "Net profit", "Capital (owner's funds)")
    r["parts"] = [part("Past performance", ["", "Year before", say, "Next year, projection"], [row(n, cols[0][k], cols[1][k], None) for k, n in enumerate(names)]),
                  part("Loans now", ["Facility", "Outstanding"], [row("Term loan", cols[1][3]), row("Cash credit", cols[1][4])]),
                  _months(v, a, b)]
    r["notes"] += ["The projection is the owner's own estimate and is left open.", "The bank also asks for the income tax returns and the statements of the last years."]
    _counted(r, v, b, L.stock_at(v, b)[1])


def _month_list(a, b):
    out, m = [], a[:7]
    while m <= b[:7]:
        out.append(m)
        m = f"{int(m[:4]) + (m[5:] == '12')}-{int(m[5:]) % 12 + 1:02d}"
    return out


def _months(v, a, b):
    rows = []
    for m in _month_list(a, b):
        if m < L.start(v)[:7]:
            continue
        end = min(b, L.span(m, L.day(b))[1])
        s, w = L.profit(v, m + "-01", end), L.balance(v, end)
        rows.append(row(m, s["sales"], s["purchases"], w["stock"] if w["stock_day"] else None, w["receivables"], w["payables"]))
    return part("Month by month", ["Month", "Sales without GST", "Purchases without GST", "Stock (last count)", "Customers owe", "Suppliers are owed"], rows)


def _working(r, v, a, b, old, _):
    x, w = L.profit(v, a, b), L.balance(v, b)
    ratio = lambda p, q: f"{p / q:.2f}" if q > 0 else None  # noqa: E731
    days = (L.day(b) - max(L.day(a), L.day(L.start(v) or a))).days + 1
    others = L.r2(w["payables"] + w["gst_due"])
    gap, need1, need2, have = L.r2(w["current_assets"] - others), 0.0, L.r2(0.25 * w["current_assets"]), L.r2(w["current_assets"] - w["current_liabilities"])
    need1 = L.r2(0.25 * gap)
    fund = lambda need: L.r2(max(0, min(gap - need, gap - have)))  # noqa: E731
    year = L.r2(x["sales"] * 365 / days) if days >= 28 else None
    held = lambda y, z: f"{y / (z / days * 30.4):.1f} months" if z > 0 and days >= 28 else None  # noqa: E731
    cost = x["purchases"] + x["stock_change"]
    r["parts"] = [
        part("Operating statement", ["", f"{a} to {b}"], [row("Net sales", x["sales"]), row("Cost of goods sold", L.r2(cost)), row("Gross profit", x["gross"]), row("Staff, other expenses and depreciation", L.r2(x["staff"] + x["other"] + x["depreciation"])),
             row("Interest and bank charges", x["finance"]), row("Other income", x["other_income"]), row("Profit before tax", x["profit"], k="total")]),
        part(f"Analysis of the balance sheet on {b}", ["", "Rupees or ratio"], [row("Current assets", w["current_assets"]), row("Current liabilities", w["current_liabilities"]), row("Net working capital", have, k="total"), row("Current ratio", ratio(w["current_assets"], w["current_liabilities"])),
             row("Total outside liabilities to net worth", ratio(w["current_liabilities"] + w["term_loan"], w["owner"])), row("Term loan to net worth", ratio(w["term_loan"], w["owner"]))]),
        part("How long money is held", ["", "Months"], [row("Stock, in months of cost of goods", held(w["stock"], cost)), row("Customers, in months of sales", held(w["receivables"], x["sales"])), row("Suppliers, in months of purchases", held(w["payables"], x["purchases"]))]),
        part("Bank finance that can be asked for", ["", "First method", "Second method"], [row("Current assets", *[w["current_assets"]] * 2), row("Current liabilities without the bank", others, others), row("Working capital gap", gap, gap, k="total"),
             row("Least own part (25% of the gap, or of current assets)", need1, need2), row("Own part on this day", have, have), row("Highest bank finance", fund(need1), fund(need2), k="total")]),
        part("Turnover method, limits up to 5 crore", ["", "Rupees"], [row("Sales scaled to 12 months", year), row("20% of it", L.r2(0.2 * year) if year is not None else None, k="total")])]
    r["notes"].append(f"Sales are scaled from {days} days to 12 months; the bank will ask for the owner's estimate. The bank decides which method it uses.")
    _counted(r, v, b, w["stock_day"])


def _stock(r, v, a, b, old, margin):
    w, items = L.balance(v, b), L.open_items(v, "Trade receivables", b)
    young, old_ = L.r2(sum(i["open"] for i in items if i["days"] <= 90)), L.r2(sum(i["open"] for i in items if i["days"] > 90))
    paid = L.r2(max(0, w["stock"] - w["payables"]))
    keep = (100 - margin) / 100
    known = bool(w["stock_day"])
    r["parts"] = [
        part(f"On {b}", ["", "Rupees"], [row(f"Stock, counted on {w['stock_day']}" if known else "Stock", w["stock"] if known else None), row("Of it older than 90 days", None), row("Less: suppliers not paid yet", w["payables"]), row("Paid stock", paid if known else None, k="total"),
             row("Customers owe, up to 90 days", young), row("Customers owe, more than 90 days (does not count)", old_)]),
        part("Drawing power", ["", "Value", f"Less margin {margin:g}%"], [row("Paid stock", paid if known else None, L.r2(paid * keep) if known else None), row("Customers up to 90 days", young, L.r2(young * keep)),
             row("Drawing power", "", L.r2((paid + young) * keep) if known else None, k="total"), row("Taken from the limit now", "", w["limit"]), row("Still free", "", L.r2((paid + young) * keep - w["limit"]) if known else None)])]
    r["notes"] += [f"The margin of {margin:g}% is an example: put in the one of your sanction letter.", "The books do not know the age of the stock. Stock older than 90 days has to be taken off by hand."]
    _counted(r, v, b, w["stock_day"])


# ---------------------------------------------------------------- for tax
SUMS = ("taxable", "igst", "cgst", "sgst")


def _add(rows: list[dict]) -> list[float]:
    return [L.r2(sum(x[k] for x in rows)) for k in SUMS]


def _sales(v, a, b):
    """One line per sale and rate, with the voucher."""
    return [(x, g) for _, x in sorted(v.items(), key=lambda i: (i[1]["date"], i[0])) if x["kind"] == "sale" and a <= x["date"] <= b for g in x["gst"]]


def _bills(v, a, b):
    return [(x, g) for _, x in sorted(v.items(), key=lambda i: (i[1]["date"], i[0])) if x["kind"] == "bill" and a <= x["date"] <= b for g in x["gst"]]


def _refused(r, v, a, b):
    """The credit is not taken away: a wrong bank account does not make the tax on a bill wrong. But a person has to look before the return is filed."""
    if no := {k: x for k, x in v.items() if x["kind"] == "bill" and x.get("refused") and x["itc"] == "claim" and a <= x["date"] <= b}:
        r["notes"].append(f"Look at this before filing: the credit above holds {sum(_add([g for x in no.values() for g in x['gst']])[1:]):,.2f} rupees from {len(no)} {'bill' if len(no) == 1 else 'bills'} that a person refused to pay: "
                          + ", ".join(f"{x['number'] or 'no number'} ({x['party']})" for x in no.values()) + ".")


def _itc_table(v, a, b):
    mine = _bills(v, a, b)
    claim, own, hold = ([g for x, g in mine if x["itc"] == k and sum(g[t] for t in L.TAXES)] for k in ("claim", "none", "blocked"))
    return claim, own, hold


GST_COLUMNS = ["", "Taxable value", "IGST", "CGST", "SGST"]


def _gstr3b(r, v, a, b, old, _):
    m, sales = a[:7], _sales(v, a, b)
    taxed, free = [g for _, g in sales if g["rate"]], [g for _, g in sales if not g["rate"]]
    claim, own, hold = _itc_table(v, a, b)
    x = L.gst(v, b).get(m) or {"tax": dict.fromkeys(L.TAXES, 0.0), "before": dict.fromkeys(L.TAXES, 0.0), "used": {}, "cash": dict.fromkeys(L.TAXES, 0.0), "left": dict.fromkeys(L.TAXES, 0.0)}
    c, o = _add(claim)[1:], _add(own)[1:]
    out = [g for s, g in sales if s["inter"] and not s["gstin"]]
    free_in = [(b_, g) for b_, g in _bills(v, a, b) if not sum(g[t] for t in L.TAXES)]
    order = ("igst", "cgst", "sgst")
    r["parts"] = [
        part("3.1 Sales and tax on them", GST_COLUMNS, [row("(a) Taxable sales", *_add(taxed)), row("(b) Zero rated (exports)", None, None, None, None), row("(c) Nil rated and exempt", _add(free)[0], "", "", ""), row("(d) Purchases with reverse charge", None, None, None, None), row("(e) Outside GST", None, "", "", "")]),
        part("3.2 Of these, to unregistered customers in other states", GST_COLUMNS, [row("Total", *_add(out))]),
        part("4 Input tax credit", ["", "IGST", "CGST", "SGST"], [row("(A)(5) All other credit", *[L.r2(p + q) for p, q in zip(c, o)]), row("(B)(1) Not allowed, section 17(5)", *o), row("(B)(2) Others", 0.0, 0.0, 0.0), row("(C) Net credit", *c, k="total")]),
        part("5 Purchases without tax", ["", "Inter-state", "Intra-state"], [row("Nil rated, exempt, composition", L.r2(sum(g["taxable"] for x_, g in free_in if x_["inter"])), L.r2(sum(g["taxable"] for x_, g in free_in if not x_["inter"])))]),
        part("6.1 Payment of tax", ["", "Tax", "By IGST credit", "By CGST credit", "By SGST credit", "In cash"], [row(t.upper(), x["tax"][t], *[x["used"].get((k, t), 0.0) for k in order], x["cash"][t]) for t in order]),
        part("Credit account", ["", "IGST", "CGST", "SGST"], [row("From earlier months", *[x["before"][t] for t in order]), row("Left for the next month", *[x["left"][t] for t in order], k="total")])]
    if hold:
        r["notes"].append(f"Credit on hold, not claimed here: {sum(_add(hold)[1:]):,.2f} rupees. See the purchase books for the reasons.")
    _refused(r, v, a, b)
    if any(x["kind"] == "opening" and x["date"][:7] == m for x in v.values()):
        r["notes"].append("Credit from the opening balances is used in table 6.1, but is not new credit of this month in table 4.")
    r["notes"].append("Claim only credit that is also in GSTR-2B: compare before filing. Tables with \"not available\" need things that this program does not record.")


def _gstr1(r, v, a, b, old, _):
    sales = _sales(v, a, b)
    big = lambda s: s["inter"] and not s["gstin"] and sum(d for acc, _, d, _ in s["lines"]) > 100_000  # noqa: E731
    b2b, large = [(s, g) for s, g in sales if s["gstin"] and g["rate"]], [(s, g) for s, g in sales if big(s) and g["rate"]]
    small: dict = {}
    for s, g in sales:
        if g["rate"] and not s["gstin"] and not big(s):
            small.setdefault((s["place"] or "own state", g["rate"]), []).append(g)
    hsn: dict = {}
    for s, g in sales:
        hsn.setdefault(("B2B" if s["gstin"] else "B2C", s["hsn"] or None, g["rate"]), []).append(g)
    lines = lambda some: [row(s["date"], s["party"], s["gstin"], s["number"], s["place"], f"{g['rate']:g}%", *[g[k] for k in SUMS]) for s, g in some]  # noqa: E731
    head = ["Date", "Customer", "GSTIN", "Invoice", "State", "Rate", *GST_COLUMNS[1:]]
    r["parts"] = [part("4A To registered customers", head, lines(b2b)), part("5 To unregistered customers in other states, above 1 lakh", head, lines(large)),
                  part("7 Other sales to unregistered customers", ["State", "Rate", *GST_COLUMNS[1:]], [row(p, f"{q:g}%", *_add(g)) for (p, q), g in sorted(small.items())]),
                  part("8 Nil rated and exempt", ["", "Value"], [row("Sales without tax", _add([g for _, g in sales if not g["rate"]])[0])]),
                  part("12 By HSN", ["Kind", "HSN", "Rate", *GST_COLUMNS[1:]], [row(k, h, f"{q:g}%", *_add(g)) for (k, h, q), g in sorted(hsn.items(), key=lambda i: (i[0][0], i[0][1] or "", i[0][2]))]),
                  part("13 Documents issued", ["", "Number"], [row("Invoices with a number", str(len({s["number"] for s, _ in sales if s["number"]})))])]
    r["checks"].append(["All sales of the month stand in table 4A, 5, 7 or 8", abs(_add([g for _, g in b2b + large])[0] + sum(_add(g)[0] for g in small.values()) + _add([g for _, g in sales if not g["rate"]])[0] - _add([g for _, g in sales])[0]) < 0.01])
    r["notes"].append("Daily sales are written as one sum per rate. For a customer with a GSTIN enter each invoice by itself.")


def _gstr9(r, v, a, b, old, _):
    sales, months = _sales(v, a, b), {m: x for m, x in L.gst(v, b).items() if a[:7] <= m}
    claim, own, hold = _itc_table(v, a, b)
    reg, unreg, free = ([g for s, g in sales if g["rate"] and bool(s["gstin"])], [g for s, g in sales if g["rate"] and not s["gstin"]], [g for _, g in sales if not g["rate"]])
    order = ("igst", "cgst", "sgst")
    credit, blocked = _add(claim)[1:], _add(own)[1:]
    total = lambda name, t: L.r2(sum(x[name][t] for x in months.values()))  # noqa: E731
    used = lambda t: L.r2(sum(y for x in months.values() for (_, to), y in x["used"].items() if to == t))  # noqa: E731
    r["parts"] = [
        part("4 Sales on which tax is payable", GST_COLUMNS, [row("A To unregistered customers", *_add(unreg)), row("B To registered customers", *_add(reg)), row("N Total", *_add(unreg + reg), k="total")]),
        part("5 Sales without tax", ["", "Value"], [row("D, E Exempt and nil rated", _add(free)[0]), row("N Total turnover", _add([g for _, g in sales])[0], k="total")]),
        part("6 Credit taken in the year", ["", "IGST", "CGST", "SGST"], [row("B Inputs", *[L.r2(p + q) for p, q in zip(credit, blocked)])]),
        part("7 Credit given back", ["", "IGST", "CGST", "SGST"], [row("E Section 17(5)", *blocked), row("J Net credit", *credit, k="total")]),
        part("8 Compared with GSTR-2B", ["", "IGST", "CGST", "SGST"], [row("A Credit in GSTR-2B", None, None, None)]),
        part("9 Tax payable and paid", ["", "Payable", "By credit", "In cash"], [row(t.upper(), total("tax", t), used(t), total("cash", t)) for t in order])]
    r["notes"] += ["With a turnover up to 2 crore rupees this return is optional.", "Table 8 needs GSTR-2B from the portal, which is not part of this program."]
    _refused(r, v, a, b)
    if hold:
        r["notes"].append(f"Credit on hold, not taken: {sum(_add(hold)[1:]):,.2f} rupees.")


def _itr4(r, v, a, b, old, _):
    got = {"cash": 0.0, "bank": 0.0, "credit": 0.0}
    for s in (x for x in v.values() if x["kind"] == "sale" and a <= x["date"] <= b):
        gross, net = sum(s["paid"].values()), sum(g["taxable"] for g in s["gst"])
        for k in got:
            got[k] += net * s["paid"][k] / gross
    got = {k: L.r2(x) for k, x in got.items()}
    turnover, w = L.r2(sum(got.values())), L.balance(v, b)
    low = [L.r2(0.06 * got["bank"]), L.r2(0.08 * (got["cash"] + got["credit"]))]
    share = got["cash"] / turnover if turnover else 0
    r["parts"] = [
        part("Presumptive income, section 44AD", ["", "Rupees"], [row("E1a Turnover received through bank or UPI", got["bank"]), row("E1b Turnover received in cash", got["cash"]), row("E1c Other turnover (credit)", got["credit"]), row("E1 Turnover", turnover, k="total"),
             row("E2a 6% of E1a", low[0]), row("E2b 8% of E1b and E1c", low[1]), row("E2c Least presumptive income", L.r2(sum(low)), k="total"), row("For comparison: profit of the books", L.profit(v, a, b)["profit"] if w["stock_day"] else None)]),
        part(f"Financial particulars on {b}", ["", "Rupees"], [row("E11 Owner's capital", w["owner"]), row("E12 Secured loans", L.r2(w["term_loan"] + w["limit"])), row("E13 Unsecured loans", None), row("E15 Sundry creditors", w["payables"]), row("E16 Other liabilities", w["gst_due"]), row("E17 Total", w["liabilities"], k="total"),
             row("E18 Fixed assets", w["equipment"]), row("E19 Inventories", w["stock"] if w["stock_day"] else None), row("E20 Sundry debtors", w["receivables"]), row("E21 Bank", w["bank"]), row("E22 Cash", w["cash"]), row("E23 Loans and advances", w["deposits"]),
             row("E24 Other assets", L.r2(w["gst_credit"] + w["gst_hold"] + w["gst_over"])), row("E25 Total", w["assets"], k="total")])]
    _even(r, "E17 and E25 are the same", w["assets"], w["liabilities"])
    r["notes"] += [f"This way is open up to a turnover of 2 crore rupees, or 3 crore if at most 5% came in cash. Here {100 * share:.0f}% came in cash.",
                   "The line numbers are those of ITR-4 for assessment year 2026-27. For the tax year 2026-27 the Income-tax Act, 2025 applies (section 58), and its form may differ.", "The accountant decides whether this way fits, and declares more if more was earned."]
    _counted(r, v, b, w["stock_day"])


def _gsthistory(r, v, a, b, old, _):
    """What happened with GST, month by month, and every paper behind it."""
    months = {m: x for m, x in L.gst(v, b).items() if a[:7] <= m <= b[:7]}
    all_ = lambda x: L.r2(sum(x.values()))  # noqa: E731
    paid = [(x["date"], sum(d - c for acc, _, d, c in x["lines"] if acc == L.PAID_GST), x["note"]) for x in v.values() if x["kind"] == "gst" and a <= x["date"] <= b]
    sales, bills = _sales(v, a, b), _bills(v, a, b)
    lines = [(m, _add([g for s, g in sales if s["date"][:7] == m])[0], all_(x["tax"]), all_(x["new"]), all_(x["used"]), all_(x["cash"]), L.r2(sum(p for d, p, _ in paid if d[:7] == m)), all_(x["left"])) for m, x in months.items()]
    credit = {"claim": "Claimed", "none": "Not allowed, section 17(5)", "blocked": "On hold"}
    said = lambda x: "Claimed, but the bill was refused in Pay" if x.get("refused") and x["itc"] == "claim" else credit.get(x["itc"], x["itc"])  # noqa: E731
    papers = sorted([(x["date"], x.get("txn") or "", "Bill", x, g, said(x)) for x, g in bills] + [(x["date"], x.get("txn") or "", "Sale", x, g, "Tax on a sale") for x, g in sales], key=lambda p: (p[0], p[2], p[3].get("number") or ""), reverse=True)
    r["parts"] = [
        part("Month by month", ["Month", "Sales without GST", "GST on sales", "New credit from bills", "Credit used", "To pay in cash", "Paid with a challan", "Credit left at the end"],
             [*(row(*x) for x in lines), *([row("Total", *[L.r2(sum(x[k] for x in lines)) for k in range(1, 7)], "", k="total")] if lines else [])]),
        part("GST paid with a challan", ["Date", "Amount", "Note"], [row(d, p, n) for d, p, n in sorted(paid, reverse=True)]),
        part("Every bill and sale", ["Date", "ID", "Paper", "Name", "GSTIN", "Number", "Rate", *GST_COLUMNS[1:], "Credit"],
             [*(row(d, t, what, x["party"], x["gstin"], x.get("number") or "", f"{g['rate']:g}%" if g["rate"] is not None else "mixed", *[g[k] for k in SUMS], c) for d, t, what, x, g, c in papers)])]
    _even(r, "GST on sales by month is the GST on the sales listed below", sum(x[2] for x in lines), sum(g[t] for _, g in sales for t in L.TAXES))
    began = [x for x in v.values() if x["kind"] == "opening" and a <= x["date"] <= b]
    before_ = sum(d - c for x in began for acc, _, d, c in x["lines"] if acc in L.INPUT.values())
    _even(r, "New credit by month is the claimed credit of the bills listed below" + (" and of the opening balances" if before_ else ""), sum(x[3] for x in lines), before_ + sum(g[t] for x, g in bills if x["itc"] == "claim" for t in L.TAXES))
    _refused(r, v, a, b)
    r["notes"].append("Income tax is not in this table: this program only prepares the figures for ITR-4. GST on the bills of transport companies is not worked out.")


_MAKE = {"gsthistory": _gsthistory, "table": _table, "trial": _trial, "profit": _profit, "balance": _balance, "payables": _payables, "receivables": _receivables, "cash": _cash, "loan": _loan, "working": _working, "stock": _stock, "gstr3b": _gstr3b, "gstr1": _gstr1, "gstr9": _gstr9, "itr4": _itr4}


# ---------------------------------------------------------------- what Patram may tell about it
def figures(vouchers: dict, period: str, today: date) -> tuple[list[list[str]], float | None]:
    """([what, value] for the letter to the bank, profit or None if the stock was not counted in the last month: goods that were sold since would count as profit)"""
    a, b = L.span(period, today)
    x, w = L.profit(vouchers, a, b), L.balance(vouchers, b)
    money = lambda y: f"Rs {y:,.0f}"  # noqa: E731
    out = [["Period", f"{a} to {b}"], ["Sales without GST", money(x["sales"])], ["Purchases without GST", money(x["purchases"])]]
    fresh = bool(w["stock_day"]) and (date.fromisoformat(b) - date.fromisoformat(w["stock_day"])).days <= 31
    if w["stock_day"]:
        out += [["Profit before tax", money(x["profit"]) if fresh else "not available: count the stock first"], [f"Stock, last counted on {w['stock_day']}", money(w["stock"])]]
    out += [["Customers owe", money(w["receivables"])], ["Suppliers are owed", money(w["payables"])], ["Owner's funds", money(w["owner"])], ["Bank loans", money(w["term_loan"] + w["limit"])]]
    return out, x["profit"] if fresh else None


# ---------------------------------------------------------------- files
def _cell(x) -> str:
    return "not available" if x is None else f"{x:.2f}" if isinstance(x, float | int) else str(books._safe(x))


def head(r: dict) -> list[list[str]]:
    c = r["company"]
    return [[c.get("name") or "Shop", ""], ["GSTIN", c.get("gstin") or "not entered"], [r["title"], f"{r['from']} to {r['to']}"], *[[n, ""] for n in r["notes"]], *[["Check: " + t, "passed" if ok else "DOES NOT FIT"] for t, ok in r["checks"]]]


def to_csv(r: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\r\n")
    w.writerows([books._safe(x) for x in line] for line in head(r))
    for p in r["parts"]:
        w.writerow([])
        if p["title"]:
            w.writerow([p["title"]])
        w.writerow(p["columns"])
        w.writerows([_cell(x) for x in y["c"]] for y in p["rows"])
    return out.getvalue()


_STYLES = ('<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.00;[Red]-#,##0.00"/></numFmts>'
           '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
           '<borders count="2"><border/><border><top style="thin"/></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
           '<cellXfs count="5"><xf/><xf fontId="1" applyFont="1"/><xf numFmtId="164" applyNumberFormat="1"/><xf fontId="1" borderId="1" applyFont="1" applyBorder="1"/><xf numFmtId="164" fontId="1" borderId="1" applyNumberFormat="1" applyFont="1" applyBorder="1"/></cellXfs></styleSheet>')


def to_xlsx(reports: list[dict]) -> bytes:
    """One sheet per report. Numbers stay numbers. Written by hand, because the format is a zip of small XML files."""
    def sheet(r):
        rows, n = [], 0

        def put(cells, bold=False, line=False):
            nonlocal n
            n += 1
            out = []
            for k, x in enumerate(cells):
                at = f'{chr(65 + k)}{n}'
                if isinstance(x, float | int):
                    out.append(f'<c r="{at}" s="{4 if line else 2}"><v>{x}</v></c>')
                elif x != "":
                    text = "".join(ch for ch in ("not available" if x is None else str(x)) if ch >= " ")
                    out.append(f'<c r="{at}" t="inlineStr" s="{3 if line else 1 if bold else 0}"><is><t xml:space="preserve">{escape(text)}</t></is></c>')
            rows.append(f'<row r="{n}">{"".join(out)}</row>')

        for k, line in enumerate(head(r)):
            put(line, bold=k in (0, 2))
        for p in r["parts"]:
            put([])
            if p["title"]:
                put([p["title"]], bold=True)
            put(p["columns"], bold=True)
            for y in p["rows"]:
                put(y["c"], line=y["k"] == "total")
        wide = max((len(p["columns"]) for p in r["parts"]), default=2)
        return ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><cols>' + f'<col min="1" max="1" width="{14 if r["key"] in ("table", "payables", "receivables", "gstr1") else 52}" customWidth="1"/>'
                + f'<col min="2" max="{max(wide, 2)}" width="22" customWidth="1"/></cols><sheetData>' + "".join(rows) + "</sheetData></worksheet>")

    top = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    kind, rel = "http://schemas.openxmlformats.org/package/2006/", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    main_ = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    files = {
        "[Content_Types].xml": f'<Types xmlns="{kind}content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{main_}sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="{main_}styles+xml"/>'
        + "".join(f'<Override PartName="/xl/worksheets/sheet{k}.xml" ContentType="{main_}worksheet+xml"/>' for k in range(1, len(reports) + 1)) + "</Types>",
        "_rels/.rels": f'<Relationships xmlns="{kind}relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{rel}"><sheets>'
        + "".join(f'<sheet name="{escape(r["title"].replace(":", "").replace("/", " ")[:31])}" sheetId="{k}" r:id="rId{k}"/>' for k, r in enumerate(reports, 1)) + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{kind}relationships">' + "".join(f'<Relationship Id="rId{k}" Type="{rel}/worksheet" Target="worksheets/sheet{k}.xml"/>' for k in range(1, len(reports) + 1))
        + f'<Relationship Id="rId{len(reports) + 1}" Type="{rel}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": _STYLES, **{f"xl/worksheets/sheet{k}.xml": sheet(r) for k, r in enumerate(reports, 1)}}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, top + text)
    return out.getvalue()

"""The books of a small shop as one table of entries (debit = credit), and every report that is worked out from it. No model here.

A voucher is one event: a bill that Patram read, a payment, the sales of a day, an expense, a stock count, the opening balances. Its lines are
  [account, party, debit, credit]
and always add up to zero. reports.py prints the statements for the owner, the bank and the tax office; nothing is stored twice.

Sales are kept without GST, credit that is on hold is no cost and no claim yet, and the stock comes from a count, because bills alone cannot tell what is left on the shelf.
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, timedelta

import books

TAXES = ("cgst", "sgst", "igst")
INPUT = {"cgst": "Input CGST", "sgst": "Input SGST", "igst": "Input IGST"}
OUTPUT = {"cgst": "Output CGST", "sgst": "Output SGST", "igst": "Output IGST"}
HOLD, PAID_GST = books.HOLD, "GST paid in cash"
MONEY = {"cash": "Cash", "bank": "Bank"}
RATES = (0, 0.25, 1.5, 3, 5, 18, 40)  # from 22 September 2025
EXPENSES = {  # account -> line of the statement of profit and loss
    "Salaries and wages": "staff", "Rent": "other", "Electricity": "other", "Transport": "other", "Fuel": "other", "Tolls and permits": "other", "Telephone and internet": "other", "Repairs": "other", "Insurance": "other",
    "Rates and taxes": "other", "Bank charges and interest": "finance", "Other expenses": "other"}
MOVES = {  # what a person can enter besides sales and expenses -> (debit, credit); "money" is cash or bank
    "capital": ("money", "Owner's capital", "Owner put money in"), "drawings": ("Drawings", "money", "Owner took money out"), "loan": ("money", "Term loan", "Loan received"),
    "loan_repaid": ("Term loan", "money", "Loan repaid"), "limit": ("money", "Cash credit from bank", "Taken from the cash credit limit"), "limit_repaid": ("Cash credit from bank", "money", "Paid back to the cash credit limit"),
    "customer": ("money", "Trade receivables", "A customer paid"), "supplier": ("Trade payables", "money", "A supplier was paid"), "gst": (PAID_GST, "money", "GST paid with a challan"),
    "banked": ("Bank", "Cash", "Cash taken to the bank"), "equipment": ("Equipment", "money", "Equipment bought"), "income": ("money", "Other income", "Other income"), "depreciation": ("Depreciation", "Equipment", "Depreciation")}
OPENING = {"cash": "Cash", "bank": "Bank", "stock": "Stock", "receivables": "Trade receivables", "equipment": "Equipment", "deposits": "Deposits and advances", "term_loan": "Term loan", "limit": "Cash credit from bank",
           "payables": "Trade payables", **{f"credit_{t}": a for t, a in INPUT.items()}}
OWED = {"term_loan", "limit", "payables"}
UNITS = {"transport": "Truck company", "goods": "Distributor and warehouse", "office": "Operations"}  # the parts of a company; every voucher belongs to one
KINDS = {"bill": "Purchase bill", "payment": "Payment", "sale": "Sales", "expense": "Expense", "opening": "Opening balances", "stock": "Stock count", **{k: v[2] for k, v in MOVES.items()}}


def r2(x: float) -> float:
    return round(x + (1e-9 if x >= 0 else -1e-9), 2)


def day(x) -> date:
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def unit_of(v: dict) -> str:
    """The part of the company an entry belongs to. Older entries do not say it: buying and selling goods is the warehouse, the rest is operations."""
    return v.get("unit") or ("goods" if v["kind"] in ("bill", "payment", "sale", "stock", "customer", "supplier") else "office")


# ---------------------------------------------------------------- vouchers
def voucher(kind: str, when, lines: list[list], **more) -> dict:
    lines = [[a, p or "", r2(d), r2(c)] for a, p, d, c in lines if r2(d) or r2(c)]
    if abs(sum(d - c for _, _, d, c in lines)) > 0.005:
        raise ValueError("debit and credit differ")
    return {"kind": kind, "date": day(when).isoformat(), "lines": lines, "party": "", "note": "", **more}


def from_bill(b: dict, use: str = "goods") -> dict | None:
    """A bill of the purchase register. use: goods, own (tax credit is not allowed, section 17(5)), or an account of EXPENSES or "Equipment"."""
    v = b.get("values") or {}
    if b.get("state") != "done" or not v.get("invoice_date") or v.get("grand_total") is None:
        return None
    rows = books.lines({"id": b["id"], "values": v, "items": b.get("items") or [], "split": b.get("split"), "itc": b["itc"], "itc_why": b.get("itc_why") or []})
    party, claim, lines = v.get("supplier_name") or "Supplier", b["itc"] == "claim" and use != "own", []
    for r in rows:
        account = "Equipment" if use == "Equipment" else use if use in EXPENSES else "Purchases" if r["rate"] is None else f"Purchases GST {r['rate']:g}%"
        lines.append([account, party, r["taxable"] + (sum(r[t] for t in TAXES) if use == "own" else 0), 0])
    lines += [[INPUT[t] if claim else HOLD, party, v.get(t) or 0, 0] for t in TAXES] if use != "own" else []
    lines.append(["Trade payables", party, 0, v["grand_total"]])
    rest = r2(sum(c - d for _, _, d, c in lines))
    lines.append(["Round off", party, max(rest, 0), max(-rest, 0)])
    own = (v.get("supplier_gstin") or "")[:2]
    return voucher("bill", v["invoice_date"], lines, party=party, gstin=v.get("supplier_gstin") or "", number=v.get("invoice_number") or "", use=use, itc="none" if use == "own" else b["itc"], why=b.get("itc_why") or [],
                   inter=bool(own and v.get("place_of_supply") and own != v["place_of_supply"]), gst=[{"rate": r["rate"], "taxable": r["taxable"], **{t: r[t] for t in TAXES}} for r in rows])


def from_payment(p: dict, bill: str = "") -> dict | None:
    """A payment that the bank confirmed. bill: the key of the voucher that it pays."""
    if p.get("state") != "paid" or not p.get("paid"):
        return None
    b = p["bill"]
    party = b.get("supplier_name") or "Supplier"
    return voucher("payment", p["paid"], [["Trade payables", party, b["grand_total"], 0], ["Bank", party, 0, b["grand_total"]]], party=party, gstin=b.get("supplier_gstin") or "", number=p.get("reference") or "",
                   pays=bill, note="test payment in the sandbox" if p.get("transfer") else "")


def sale(when, rate: float, cash: float = 0, bank: float = 0, credit: float = 0, party: str = "", gstin: str = "", number: str = "", hsn: str = "", inter: bool = False, place: str = "", note: str = "") -> dict:
    """Amounts as the customer pays them, GST included."""
    cash, bank, credit = r2(cash), r2(bank), r2(credit)
    gross = r2(cash + bank + credit)
    if gross <= 0 or min(cash, bank, credit) < 0:
        raise ValueError("write what was sold")
    if float(rate) not in RATES:
        raise ValueError("this is no GST rate")
    if inter:
        tax = {"cgst": 0.0, "sgst": 0.0, "igst": r2(gross * rate / (100 + rate))}
    else:
        half = r2(gross * rate / 2 / (100 + rate))
        tax = {"cgst": half, "sgst": half, "igst": 0.0}
    taxable = r2(gross - sum(tax.values()))
    lines = [["Cash", party, cash, 0], ["Bank", party, bank, 0], ["Trade receivables", party or "Customers", credit, 0], [f"Sales GST {rate:g}%", party, 0, taxable], *([OUTPUT[t], party, 0, tax[t]] for t in TAXES)]
    return voucher("sale", when, lines, party=party, gstin=gstin, number=number, note=note, inter=inter, place=place, hsn=hsn, paid={"cash": r2(cash), "bank": r2(bank), "credit": r2(credit)}, gst=[{"rate": float(rate), "taxable": taxable, **tax}])


def from_sold(b: dict) -> dict:
    """A bill to a customer (module billing), which worked out the amounts. It is sold on credit until the money comes in."""
    tax = {t: r2(float(b["tax"].get(t) or 0)) for t in TAXES}
    lines = [["Trade receivables", b["customer"], r2(float(b["total"])), 0], [f"Sales GST {float(b['rate']):g}%", b["customer"], 0, r2(float(b["taxable"]))], *([OUTPUT[t], b["customer"], 0, tax[t]] for t in TAXES)]
    return voucher("sale", b["date"], lines, party=b["customer"], gstin=b.get("gstin") or "", number=b["number"], note=b.get("what") or "", inter=bool(tax["igst"]), place=b.get("place") or "", hsn=b.get("hsn") or "", unit=b["unit"],
                   paid={"cash": 0.0, "bank": 0.0, "credit": r2(float(b["total"]))}, gst=[{"rate": float(b["rate"]), "taxable": r2(float(b["taxable"])), **tax}])


def from_received(m: dict) -> dict:
    """Money that a customer paid for one bill."""
    return {**move("customer", m["date"], float(m["amount"]), m["way"], m["customer"], m.get("reference") or ""), "number": m["number"], "pays": f"sold-{m['bill']}", "unit": m["unit"]}


def expense(when, account: str, amount: float, by: str = "cash", note: str = "") -> dict:
    if account not in EXPENSES or by not in MONEY or amount <= 0:
        raise ValueError("choose what the money was spent on, and how much")
    return voucher("expense", when, [[account, "", amount, 0], [MONEY[by], "", 0, amount]], note=note)


def move(kind: str, when, amount: float, by: str = "bank", party: str = "", note: str = "") -> dict:
    if kind not in MOVES or by not in MONEY or amount <= 0:
        raise ValueError("choose what it was, and how much")
    debit, credit, _ = (MONEY[by] if x == "money" else x for x in MOVES[kind])
    return voucher(kind, when, [[debit, party, amount, 0], [credit, party, 0, amount]], party=party, note=note)


def opening(when, note: str = "", **amounts) -> dict:
    """What was there on the first day. The owner's capital is the difference."""
    if set(amounts) - set(OPENING) or any(x < 0 for x in amounts.values()):
        raise ValueError("an opening balance is an amount of zero or more")
    amounts = {k: r2(x) for k, x in amounts.items()}
    lines = [[OPENING[k], "Opening balance" if k in ("payables", "receivables") else "", 0 if k in OWED else x, x if k in OWED else 0] for k, x in amounts.items()]
    rest = r2(sum(d - c for _, _, d, c in lines))
    return voucher("opening", when, [*lines, ["Owner's capital", "", max(-rest, 0), max(rest, 0)]], note=note)


def count(when, value: float, note: str = "") -> dict:
    """The stock was counted: its value at cost. It moves no money, so it has no lines."""
    if value < 0:
        raise ValueError("the value of the stock is zero or more")
    return {**voucher("stock", when, [], note=note), "value": r2(value)}


# ---------------------------------------------------------------- the one table
def table(vouchers: dict[str, dict], a: str = "", b: str = "9999") -> list[dict]:
    """Every line of every voucher, in the order of the days."""
    out = []
    for k, v in sorted(vouchers.items(), key=lambda x: (x[1]["date"], x[0])):
        if a <= v["date"] <= b:
            lines = v["lines"] or [["Stock counted", "", 0, 0]]
            out += [{"key": k, "date": v["date"], "txn": v.get("txn") or "", "kind": KINDS.get(v["kind"], v["kind"]), "party": p or v["party"], "number": v.get("number") or "", "account": acc, "debit": d, "credit": c,
                     "unit": unit_of(v), "note": v["note"] or (f"counted at {v['value']:,.2f}" if v["kind"] == "stock" else "")} for acc, p, d, c in lines]
    return out


def sums(vouchers: dict, a: str = "", b: str = "9999") -> dict[str, float]:
    """account -> debit minus credit"""
    out: dict[str, float] = defaultdict(float)
    for v in vouchers.values():
        if a <= v["date"] <= b:
            for acc, _, d, c in v["lines"]:
                out[acc] += d - c
    return defaultdict(float, {k: r2(x) for k, x in out.items()})


def start(vouchers: dict) -> str:
    return min((v["date"] for v in vouchers.values()), default="")


def names_stock(v: dict, vouchers: dict) -> bool:
    """A count, or the opening balances. Each part of a company may have its own opening balances: then only the ones with a stock speak about it."""
    has = lambda x: any(acc == "Stock" for acc, *_ in x["lines"])  # noqa: E731
    return v["kind"] == "stock" or v["kind"] == "opening" and (has(v) or not any(x["kind"] == "opening" and has(x) for x in vouchers.values()))


def cash_of(vouchers: dict, a: str, b: str) -> dict[str, dict]:
    """part -> its money before this period, in, out and now, by hand and at the bank, and what is still open. All parts together are the money of the company."""
    out = {u: {**dict.fromkeys(("before", "in", "out", "now", "cash", "bank", "owed_to_us", "we_owe"), 0.0), "entries": 0} for u in UNITS}
    for v in vouchers.values():
        if v["date"] > b:
            continue
        x, s = out[unit_of(v)], defaultdict(float)
        for acc, _, d, c in v["lines"]:
            s[acc] += d - c
        net = s["Cash"] + s["Bank"]  # cash taken to the bank is neither in nor out
        x["entries"] += 1
        x["before" if v["date"] < a or v["kind"] == "opening" else "in" if net > 0 else "out"] += net if net > 0 or v["date"] < a or v["kind"] == "opening" else -net
        for k, acc, sign in (("cash", "Cash", 1), ("bank", "Bank", 1), ("owed_to_us", "Trade receivables", 1), ("we_owe", "Trade payables", -1)):
            x[k] += sign * s[acc]
    for x in out.values():
        x["now"] = x["cash"] + x["bank"]
    return {u: {k: r2(y) if isinstance(y, float) else y for k, y in x.items()} for u, x in out.items()}


def stock_at(vouchers: dict, b: str) -> tuple[float, str]:
    """(value, day of the last count up to this day); the opening balance counts as one."""
    got = [(v["date"], v["kind"] == "stock", k, v["value"] if v["kind"] == "stock" else sum(d for acc, _, d, _ in v["lines"] if acc == "Stock")) for k, v in vouchers.items() if v["date"] <= b and names_stock(v, vouchers)]
    return (max(got)[3], max(got)[0]) if got else (0.0, "")


# ---------------------------------------------------------------- GST: credit against tax, month by month
def use_credit(tax: dict, credit: dict) -> tuple[dict, dict, dict]:
    """(used {(credit, tax): amount}, to pay in cash, credit left). Order of section 49 and rule 88A: IGST credit first and completely, on IGST, then on the other two;
    then CGST credit on CGST and IGST, SGST credit on SGST and IGST. CGST and SGST credit never cross."""
    due, left, used = dict(tax), dict(credit), {}

    def put(c, t, most=None):
        x = r2(min(left[c], due[t], *([] if most is None else [max(most, 0)])))
        if x > 0:
            used[c, t] = r2(used.get((c, t), 0) + x)
            left[c], due[t] = r2(left[c] - x), r2(due[t] - x)

    put("igst", "igst")
    for t in ("cgst", "sgst"):  # first where the own credit is not enough, so that less cash is needed
        put("igst", t, due[t] - left[t])
    for c, t in (("igst", "cgst"), ("igst", "sgst"), ("cgst", "cgst"), ("sgst", "sgst"), ("cgst", "igst"), ("sgst", "igst")):
        put(c, t)
    return used, due, left


def gst(vouchers: dict, b: str) -> dict[str, dict]:
    """month -> tax on sales, credit, set-off, cash and what is carried on, up to this day"""
    first, out, left = start(vouchers)[:7], {}, dict.fromkeys(TAXES, 0.0)
    m = first
    while m and m <= b[:7]:
        s = sums(vouchers, m, min(b, m + "-31"))
        tax, new = {t: r2(-s[OUTPUT[t]]) for t in TAXES}, {t: s[INPUT[t]] for t in TAXES}
        used, cash, after = use_credit(tax, {t: r2(left[t] + new[t]) for t in TAXES})
        out[m] = {"tax": tax, "before": left, "new": new, "used": used, "cash": cash, "left": after, "hold": s[HOLD]}
        left = after
        m = f"{int(m[:4]) + (m[5:] == '12')}-{int(m[5:]) % 12 + 1:02d}"
    return out


# ---------------------------------------------------------------- the two statements
def profit(vouchers: dict, a: str, b: str) -> dict:
    s = sums(vouchers, a, b)
    before = (day(a) - timedelta(days=1)).isoformat() if a else ""
    begins = not a or any(v["kind"] == "opening" and a <= v["date"] <= b and names_stock(v, vouchers) for v in vouchers.values())
    opened, closed = s["Stock"] if begins else stock_at(vouchers, before)[0], stock_at(vouchers, b)
    x = {"sales": -sum(y for k, y in s.items() if k.startswith("Sales")), "other_income": -s["Other income"], "purchases": sum(y for k, y in s.items() if k.startswith("Purchases")), "stock_before": opened, "stock_after": closed[0],
         "stock_day": closed[1], "staff": sum(s[k] for k, g in EXPENSES.items() if g == "staff"), "depreciation": s["Depreciation"], "finance": sum(s[k] for k, g in EXPENSES.items() if g == "finance"),
         "other": sum(s[k] for k, g in EXPENSES.items() if g == "other") + s["Round off"]}
    x["stock_change"] = opened - closed[0]
    x["gross"] = x["sales"] - x["purchases"] - x["stock_change"]
    x["costs"] = x["purchases"] + x["stock_change"] + x["staff"] + x["depreciation"] + x["finance"] + x["other"]
    x["profit"] = x["sales"] + x["other_income"] - x["costs"]
    x["detail"] = {k: s[k] for k in EXPENSES if s[k]}
    return {k: r2(y) if isinstance(y, float | int) else y for k, y in x.items()}


def balance(vouchers: dict, b: str) -> dict:
    s, months = sums(vouchers, "", b), gst(vouchers, b)
    left = sum(list(months.values())[-1]["left"].values()) if months else 0.0
    owed = sum(sum(m["cash"].values()) for m in months.values()) - s[PAID_GST]
    stock, p = stock_at(vouchers, b), profit(vouchers, "", b) if vouchers else {"profit": 0.0}
    x = {"capital": -s["Owner's capital"], "drawings": s["Drawings"], "profit": p["profit"], "term_loan": -s["Term loan"], "limit": -s["Cash credit from bank"], "payables": -s["Trade payables"], "gst_due": max(owed, 0.0),
         "equipment": s["Equipment"], "stock": stock[0], "stock_day": stock[1], "receivables": s["Trade receivables"], "cash": s["Cash"], "bank": s["Bank"], "deposits": s["Deposits and advances"], "gst_credit": left, "gst_hold": s[HOLD], "gst_over": max(-owed, 0.0)}
    x = {k: r2(y) if isinstance(y, float | int) else y for k, y in x.items()}
    x["owner"] = r2(x["capital"] - x["drawings"] + x["profit"])
    x["current_assets"] = r2(sum(x[k] for k in ("stock", "receivables", "cash", "bank", "deposits", "gst_credit", "gst_hold", "gst_over")))
    x["current_liabilities"] = r2(x["limit"] + x["payables"] + x["gst_due"])
    x["assets"], x["liabilities"] = r2(x["equipment"] + x["current_assets"]), r2(x["owner"] + x["term_loan"] + x["current_liabilities"])
    return x


# ---------------------------------------------------------------- who is still owed, and since when
def open_items(vouchers: dict, account: str, b: str) -> list[dict]:
    """Bills not paid yet (Trade payables) or sales on credit not received yet (Trade receivables), oldest first. A payment goes to the bill it names, else to the oldest of the same party, else to the oldest of all."""
    sign, items, pays = (1 if account == "Trade receivables" else -1), [], []
    for k, v in sorted(vouchers.items(), key=lambda x: (x[1]["date"], str(x[0]))):
        if v["date"] <= b:
            for acc, p, d, c in v["lines"]:
                if acc == account:
                    x = r2((d - c) * sign)
                    (items if x > 0 else pays).append({"key": k, "date": v["date"], "party": p or v["party"], "number": v.get("number") or "", "txn": v.get("txn") or "", "amount": abs(x), "open": abs(x), "pays": v.get("pays") or ""})
    for fits in (lambda i, p: i["key"] == p["pays"], lambda i, p: i["party"].casefold() == p["party"].casefold(), lambda i, p: True):
        for p in pays:
            for i in items:
                if p["open"] > 0 and i["open"] > 0 and fits(i, p):
                    x = min(p["open"], i["open"])
                    p["open"], i["open"] = r2(p["open"] - x), r2(i["open"] - x)
    return [{**i, "days": (day(b) - day(i["date"])).days} for i in items if i["open"] > 0]


# ---------------------------------------------------------------- periods
def year_of(d) -> str:
    d = day(d)
    y = d.year - (d.month < 4)
    return f"{y}-{(y + 1) % 100:02d}"


def span(period: str, today: date) -> tuple[str, str]:
    """'2026-12' or the financial year '2026-27' -> first and last day; a period that has not ended goes up to today."""
    a, b = period.split("-")
    y, m = int(a), int(b)
    if m == (y + 1) % 100 and not (1 <= m <= 12 and y < 2013):
        first, last = date(y, 4, 1), date(y + 1, 3, 31)
    else:
        first, last = date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    return first.isoformat(), max(first, min(last, today)).isoformat()


def periods(vouchers: dict, today: date) -> list[str]:
    """Years, then months, newest first."""
    days = {v["date"] for v in vouchers.values() if v["date"] <= today.isoformat()} | {today.isoformat()}
    return sorted({year_of(d) for d in days}, reverse=True) + sorted({d[:7] for d in days}, reverse=True)

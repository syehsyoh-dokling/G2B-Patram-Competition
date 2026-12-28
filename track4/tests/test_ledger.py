"""The table of entries and the statements that come out of it."""
import io
import random
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path
from xml.dom import minidom

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ledger as L  # noqa: E402
import reports as R  # noqa: E402

TODAY = date(2026, 12, 18)


def bill(i, day, taxable, rate=18, itc="claim", inter=False, name="Sample Traders"):
    t = round(taxable * rate / 100, 2)
    tax = {"cgst": 0, "sgst": 0, "igst": t} if inter else {"cgst": round(t / 2, 2), "sgst": round(t - round(t / 2, 2), 2), "igst": 0}
    total = round(taxable + t)
    v = {"supplier_name": name, "supplier_gstin": "27ZZZFT2662Y9Z7", "buyer_gstin": "24ZZZFJ9904E4ZQ" if inter else "27ZZZCM3868P8ZT", "invoice_number": f"SYN/{i}", "invoice_date": day, "place_of_supply": "24" if inter else "27",
         "taxable_value": taxable, **tax, "round_off": round(total - taxable - t, 2), "grand_total": float(total)}
    return {"id": i, "state": "done", "values": v, "items": [[taxable, rate]], "itc": itc, "itc_why": [] if itc == "claim" else ["not_tax_invoice"]}


def shop():
    v = {"o": L.opening("2026-10-01", cash=20000, bank=80000, stock=150000, receivables=5000, equipment=60000, term_loan=100000, payables=12000, credit_cgst=500, credit_sgst=500),
         "b1": L.from_bill(bill(1, "2026-10-05", 40000)), "b2": L.from_bill(bill(2, "2026-11-10", 20000, 5, inter=True)), "b3": L.from_bill(bill(3, "2026-12-02", 1000, itc="blocked")),
         "s1": L.sale("2026-10-31", 18, cash=30000, bank=40000), "s2": L.sale("2026-11-30", 5, cash=10000, bank=21000, credit=5000), "s3": L.sale("2026-12-10", 0, cash=2500),
         "s4": L.sale("2026-12-11", 18, credit=11800, party="Hotel Sample", gstin="24ZZZFJ9904E4ZQ", number="S-1", hsn="7318", inter=True, place="24"),
         "e1": L.expense("2026-10-31", "Rent", 8000, "bank"), "e2": L.expense("2026-11-30", "Bank charges and interest", 900, "bank"),
         "m1": L.move("drawings", "2026-11-15", 5000, "cash"), "m2": L.move("gst", "2026-11-20", 1000, "bank"), "c": L.count("2026-12-15", 140000)}
    v["p1"] = L.from_payment({"state": "paid", "paid": "2026-10-20", "bill": bill(1, "2026-10-05", 40000)["values"], "reference": "UTR1"}, "b1")
    return v


def test_every_voucher_is_even_and_the_balance_sheet_balances():
    v = shop()
    for x in v.values():
        assert abs(sum(d - c for _, _, d, c in x["lines"])) < 0.005
    for day in ("2026-10-01", "2026-10-31", "2026-11-30", "2026-12-18"):
        w = L.balance(v, day)
        assert w["assets"] == pytest.approx(w["liabilities"], abs=0.01), day


def test_by_hand():
    v = shop()
    w, p = L.balance(v, "2026-12-18"), L.profit(v, "2026-04-01", "2026-12-18")
    # sales without GST: 70,000/1.18 + 36,000/1.05 + 2,500 + 11,800/1.18
    assert p["sales"] == pytest.approx(59322.04 + 34285.71 + 2500 + 10000, abs=0.03)
    assert p["purchases"] == 61000 and p["stock_change"] == 10000 and p["finance"] == 900
    assert w["payables"] == 12000 + 21000 + 1180 and w["receivables"] == 5000 + 5000 + 11800  # bill 1 is paid
    assert w["bank"] == 80000 + 40000 + 21000 - 8000 - 900 - 1000 - 47200 and w["cash"] == 20000 + 30000 + 10000 + 2500 - 5000
    assert w["gst_hold"] == 180


def test_credit_goes_the_legal_way():
    used, cash, left = L.use_credit({"igst": 100, "cgst": 50, "sgst": 50}, {"igst": 130, "cgst": 10, "sgst": 60})
    assert used["igst", "igst"] == 100 and used["igst", "cgst"] == 30 and cash == {"igst": 0, "cgst": 10, "sgst": 0} and left == {"igst": 0, "cgst": 0, "sgst": 10}
    used, cash, left = L.use_credit({"igst": 0, "cgst": 50, "sgst": 50}, {"igst": 0, "cgst": 100, "sgst": 0})
    assert cash["sgst"] == 50 and left["cgst"] == 50 and ("cgst", "sgst") not in used  # these two never cross
    used, cash, left = L.use_credit({"igst": 0, "cgst": 5, "sgst": 5}, {"igst": 40, "cgst": 5, "sgst": 5})
    assert cash == {"igst": 0, "cgst": 0, "sgst": 0} and left["igst"] == 30  # rule 88A: IGST credit goes first


def test_the_example_of_the_tax_office():
    """CBIC circular 98/17/2019-GST of 23 April 2019, paragraph 5, option 1."""
    used, cash, left = L.use_credit({"igst": 1000, "cgst": 300, "sgst": 300}, {"igst": 1300, "cgst": 200, "sgst": 200})
    assert used == {("igst", "igst"): 1000, ("igst", "cgst"): 200, ("igst", "sgst"): 100, ("cgst", "cgst"): 100, ("sgst", "sgst"): 200}
    assert set(cash.values()) == {0} and left == {"igst": 0, "cgst": 100, "sgst": 0}


def test_random_shops_always_balance():
    rnd = random.Random(7)
    for _ in range(60):
        v, day = {}, date(2026, 4, 1)
        if rnd.random() < 0.8:
            v["o"] = L.opening(day, **{k: round(rnd.uniform(0, 90000), 2) for k in rnd.sample(list(L.OPENING), 6)})
        for i in range(rnd.randint(5, 40)):
            d, x = (day + timedelta(days=rnd.randint(0, 250))).isoformat(), round(rnd.uniform(1, 50000), 2)
            v[f"x{i}"] = rnd.choice([lambda: L.from_bill(bill(i, d, x, rnd.choice([0, 5, 18, 40]), rnd.choice(["claim", "blocked"]), rnd.random() < 0.3), rnd.choice(["goods", "own", "Equipment", "Rent"])),
                                     lambda: L.sale(d, rnd.choice(L.RATES), cash=x, bank=x / 3, credit=x / 7, inter=rnd.random() < 0.3), lambda: L.expense(d, rnd.choice(list(L.EXPENSES)), x, rnd.choice(["cash", "bank"])),
                                     lambda: L.move(rnd.choice(list(L.MOVES)), d, x, rnd.choice(["cash", "bank"])), lambda: L.count(d, x)])()
        for b in ("2026-04-01", "2026-06-30", "2026-12-18"):
            w = L.balance(v, b)
            assert w["assets"] == pytest.approx(w["liabilities"], abs=0.02)
        for key in R.REPORTS:
            for p in ("2026-27", "2026-07"):
                r = R.make(key, v, p, TODAY)
                assert all(ok for _, ok in r["checks"]), (key, r["checks"])


def test_periods():
    assert L.span("2026-27", TODAY) == ("2026-04-01", "2026-12-18") and L.span("2025-26", TODAY) == ("2025-04-01", "2026-03-31") and L.span("2026-02", TODAY) == ("2026-02-01", "2026-02-28")
    assert L.year_of("2026-03-31") == "2025-26" and L.year_of("2026-04-01") == "2026-27"
    v = shop()
    assert R.period_for("gstr3b", "2026-27", v, TODAY) == "2026-12" and R.period_for("itr4", "2026-10", v, TODAY) == "2026-27"
    assert L.periods(v, TODAY) == ["2026-27", "2026-12", "2026-11", "2026-10"]


def test_payment_finds_its_bill():
    open_ = L.open_items(shop(), "Trade payables", "2026-12-18")
    assert [i["key"] for i in open_] == ["o", "b2", "b3"] and open_[1]["days"] == 38


def cell(r, part, label, k=1):
    return next(y["c"][k] for p in r["parts"] if p["title"].startswith(part) for y in p["rows"] if y["c"][0].startswith(label))


def test_tax_forms():
    v = shop()
    r = R.make("gstr3b", v, "2026-11", TODAY)
    assert cell(r, "4 ", "(C)", 1) == 1000 and cell(r, "3.1", "(a)", 1) == pytest.approx(34285.71, abs=0.02)
    assert cell(r, "3.1", "(b)") is None  # not recorded: never shown as zero
    dec = R.make("gstr3b", v, "2026-12", TODAY)
    assert cell(dec, "4 ", "(C)", 2) == 0 and any("on hold" in n for n in dec["notes"])
    one = R.make("gstr1", v, "2026-12", TODAY)
    assert one["parts"][0]["rows"][0]["c"][2] == "24ZZZFJ9904E4ZQ" and cell(one, "8 ", "Sales") == 2500
    itr = R.make("itr4", v, "2026-27", TODAY)
    assert cell(itr, "Presumptive", "E1 ") == L.profit(v, "2026-04-01", "2026-12-18")["sales"]


def test_profit_is_not_shown_without_a_stock_count():
    v = {"b": L.from_bill(bill(1, "2026-10-05", 40000)), "s": L.sale("2026-10-31", 18, cash=30000)}
    r = R.make("profit", v, "2026-27", TODAY)
    assert cell(r, "Statement", "Profit before tax") is None and "not available" in R.to_csv(r) and any("never counted" in n for n in r["notes"])


def test_files_open_and_text_is_no_formula():
    v = {**shop(), "x": L.sale("2026-12-12", 18, cash=118, party="=HYPERLINK(1)", note="<b>&")}
    r = R.make("table", v, "2026-27", TODAY)
    assert "'=HYPERLINK" in R.to_csv(r)
    with zipfile.ZipFile(io.BytesIO(R.to_xlsx([R.make(k, v, "2026-27", TODAY) for k in R.REPORTS]))) as z:
        assert z.testzip() is None and len([n for n in z.namelist() if "sheets/" in n]) == len(R.REPORTS)
        for n in z.namelist():
            minidom.parseString(z.read(n))
        assert b"<f>" not in z.read("xl/worksheets/sheet1.xml")


def test_wrong_input_is_refused():
    for f in (lambda: L.sale("2026-12-01", 7, cash=5), lambda: L.sale("2026-12-01", 18), lambda: L.sale("2026-12-01", 18, cash=-1, bank=9), lambda: L.expense("2026-12-01", "Bribes", 5), lambda: L.move("gift", "2026-12-01", 5), lambda: L.opening("2026-12-01", gold=5), lambda: L.count("2026-12-01", -1)):
        with pytest.raises(ValueError):
            f()
    assert L.from_bill({"id": 1, "state": "review", "values": {}, "itc": "none"}) is None

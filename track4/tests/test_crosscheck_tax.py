"""The second calculation of the tax returns and bank forms: it agrees with the reports, and it notices when one of them is wrong."""
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import crosscheck_tax as T  # noqa: E402
import ledger as L  # noqa: E402
import reports as R  # noqa: E402


def run(seeds=range(4)):
    got = [T.compare(v, date.fromisoformat(max(x["date"] for x in v.values()))) for v in map(T.invented, seeds)]
    return sum(sum(n.values()) for n, _ in got), [w for _, x in got for w in x]


def test_the_forms_agree_with_the_second_calculation():
    n, wrong = run()
    assert n > 3000 and not wrong


def test_least_cash_by_hand():
    d = lambda i, c, s: dict(zip(T.KINDS, map(Decimal, (i, c, s))))  # noqa: E731
    assert T.least_cash(d(1000, 300, 300), d(1300, 200, 200)) == 0  # the example of the tax office: IGST credit left over fills both gaps
    assert T.least_cash(d(0, 0, 50), d(0, 100, 0)) == 50  # CGST credit never pays SGST
    assert T.least_cash(d(100, 0, 50), d(100, 100, 0)) == 50  # IGST credit has to go to IGST, although CGST credit could


def plain_order(tax, credit):
    """IGST credit on CGST before anybody asks where it is needed: legal, but it can cost cash."""
    due, left, used = dict(tax), dict(credit), {}
    for c, t in (("igst", "igst"), ("igst", "cgst"), ("igst", "sgst"), ("cgst", "cgst"), ("sgst", "sgst"), ("cgst", "igst"), ("sgst", "igst")):
        x = L.r2(min(left[c], due[t]))
        used[c, t], left[c], due[t] = x, L.r2(left[c] - x), L.r2(due[t] - x)
    return used, due, left


def crossed(tax, credit):
    """CGST credit pays SGST: not allowed."""
    used, due, left = REAL(tax, credit)
    x = L.r2(min(left["cgst"], due["sgst"]))
    return {**used, ("cgst", "sgst"): x}, {**due, "sgst": L.r2(due["sgst"] - x)}, {**left, "cgst": L.r2(left["cgst"] - x)}


REAL = L.use_credit


@pytest.mark.parametrize("wrong_way", [plain_order, crossed])
def test_a_wrong_set_off_is_noticed(monkeypatch, wrong_way):
    monkeypatch.setattr(L, "use_credit", wrong_way)
    assert any(w.startswith("GSTR-3B") for w in run(range(40))[1])


@pytest.mark.parametrize("key,form", [("gstr3b", "GSTR-3B"), ("gstr1", "GSTR-1"), ("gstr9", "GSTR-9"), ("itr4", "ITR-4"), ("gsthistory", "GST History"), ("payables", "Bills to pay"), ("receivables", "Customers"),
                                      ("cash", "Money of"), ("working", "Working"), ("loan", "Loan"), ("stock", "Stock")])
def test_a_wrong_figure_in_any_form_is_noticed(monkeypatch, key, form):
    real = R._MAKE[key]

    def off(r, *a):
        real(r, *a)
        for p in r["parts"]:
            for y in p["rows"]:
                y["c"] = [x + 1 if isinstance(x, float) else x for x in y["c"]]

    monkeypatch.setitem(R._MAKE, key, off)
    wrong = run(range(1))[1]
    assert wrong and any(form in w for w in wrong)

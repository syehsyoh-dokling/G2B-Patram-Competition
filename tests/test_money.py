"""Pay, the journal and the reports have to hold the same money, however many payments there are. No network and no key."""
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from suite import report  # noqa: E402
from test_trips import fresh  # noqa: E402

MANY = 1205


def bill(i, itc="claim"):
    return {"id": i, "txn": f"TX-{i:06d}", "state": "done", "itc": itc, "itc_why": [], "split": [{"rate": 18, "taxable": 100.0, "tax": 18.0}],
            "values": {"supplier_name": "Konkan", "supplier_gstin": "27ZZZFX4208G6ZD", "invoice_number": f"A-{i}", "invoice_date": "2026-12-05", "place_of_supply": "24", "taxable_value": 100.0, "cgst": 0, "sgst": 0, "igst": 18.0, "grand_total": 118.0}}


def pay(i, kind="goods", total=118.0, state="paid"):
    return {"id": i, "state": state, "paid": "2026-12-10T10:00:00" if state == "paid" else None, "reference": f"R{i}", "transfer": True, "result": {"due": None}, "bill": {"kind": kind, "supplier_name": "Konkan", "invoice_number": f"A-{i}", "grand_total": total}}


@pytest.fixture
def ledger(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.ledger", SUITE_MODE="demo", SUITE_TODAY="2026-12-18")
    with TestClient(m.app) as c:
        yield c
    m.db.close()


def test_pay_hands_over_every_payment(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.payments", SUITE_MODE="own")
    c = TestClient(m.app)
    with m.lock, m.db:
        m.db.executemany("INSERT INTO payments (created, name, state, bill, result, rejected) VALUES ('2026-12-01','x',?,?,?,?)",
                         [("rejected" if i == 3 else "paid", json.dumps(pay(i)["bill"]), json.dumps({"due": "2026-12-20", "why": ["Another account."]}), "Not ours" if i == 3 else None) for i in range(1, MANY + 1)])
    got = c.get("/v1/money").json()
    assert len(got) == MANY == len(c.get("/v1/records?limit=0").json()) and len(c.get("/v1/records?limit=5000").json()) == 1000
    assert got[0]["id"] == MANY and got[-3] | {"bill": 0} == {"id": 3, "state": "rejected", "bill": 0, "created": "2026-12-01", "paid": None, "reference": None, "rejected": "Not ours", "transfer": False, "why": "Another account.", "result": {"due": "2026-12-20"}}


def test_no_payment_leaves_the_journal_when_there_are_many(ledger):
    ledger.post("/feed", json={"bills": [bill(i) for i in range(1, MANY + 1)], "payments": [pay(i) for i in range(1, MANY + 1)]})
    booked = ledger.get("/v1/paid").json()
    assert len(booked) == MANY and set(booked.values()) == {118.0} and ledger.get("/v1/brief").json()["to_pay"] == 0


def test_a_bill_refused_in_pay_is_marked_and_not_taken_away(ledger):
    no = {"said": "The supplier does not know this account", "found": "Another account."}
    ledger.post("/feed", json={"bills": [bill(1), {**bill(2), "refused": no}, {**bill(3, "blocked"), "refused": no}], "payments": [pay(1)]})
    get = lambda k, p="2026-12": ledger.get(f"/v1/reports/{k}?period={p}").json()  # noqa: E731
    r = get("payables")
    assert r["parts"][0]["title"].startswith("Refused in Pay") and [y["c"][3] for y in r["parts"][0]["rows"]] == ["A-2", "A-3"] and r["parts"][0]["rows"][0]["c"][5:] == list(no.values())
    assert all(ok for _, ok in r["checks"]) and any("2 of the open bills were refused in Pay, together 236.00" in n for n in r["notes"])
    for k in ("gstr3b", "gstr9"):  # only the credit that is claimed is named, and the numbers of the form stay
        note = next(n for n in get(k)["notes"] if "refused to pay" in n)
        assert "18.00 rupees from 1 bill" in note and "A-2 (Konkan)" in note
    assert get("gstr3b")["parts"][2]["rows"][-1]["c"][1] == 36
    ledger.post("/feed", json={"bills": [bill(1), bill(2), bill(3, "blocked")], "payments": None})  # Pay did not answer: the mark stays
    assert get("payables")["parts"][0]["title"].startswith("Refused")
    ledger.post("/feed", json={"bills": [bill(1), bill(2), bill(3, "blocked")], "payments": [pay(1), pay(2)]})  # prepared again and paid
    assert not get("payables")["parts"][0]["title"].startswith("Refused") and not any("refused" in n for n in get("gstr3b")["notes"])


def test_the_transport_of_pay_is_found_in_the_journal(ledger):
    k = ledger.post("/v1/entries", json={"kind": "expense", "date": "2026-12-10", "account": "Transport", "amount": 3700, "way": "bank", "once": "freight-9", "by": "G2B"}).json()["key"]
    ledger.post("/v1/entries", json={"kind": "expense", "date": "2026-12-10", "account": "Transport", "amount": 50, "way": "bank", "once": "by-hand"})
    assert ledger.get("/v1/paid").json() == {"freight-9": 3700}
    ledger.post(f"/v1/entries/{k}/withdraw", json={"why": "by mistake"})
    assert ledger.get("/v1/paid").json() == {}


def row(**x):
    return {"paid": "", "amount": None, "freight_paid": "", "freight_amount": None, **x}


def test_every_payment_is_compared_by_itself():
    pays, journal = [pay(1), pay(2, total=50.0), pay(3, state="rejected"), pay(9, "freight", 3700.0)], {"payment-1": 118.0, "payment-2": 50.0, "freight-9": 3700.0}
    all_ = [row(paid="2026-12-10", amount=118.0, freight_paid="2026-12-10", freight_amount=3700.0), row(paid="2026-12-10", amount=50.0), row(amount=9.0)]
    good = report.agree(pays, journal, all_)
    assert [c["ok"] for c in good] == [True, True] and good[0]["text"] == "Goods: 2 payments, 168.00 rupees, the same in Pay, in the journal and in this report" and good[1]["text"].startswith("Transport: 1 payment, 3,700.00")
    missing = report.agree(pays, {k: v for k, v in journal.items() if k != "payment-1"}, all_)
    assert [c["ok"] for c in missing] == [False, True] and missing[0]["wrong"] == ["A-1 (Konkan): not in the journal"]
    swapped = report.agree(pays, {**journal, "payment-1": 50.0, "payment-2": 118.0}, all_)  # the sum is right, the payments are not
    assert len(swapped[0]["wrong"]) == 2 and report.agree(pays, {**journal, "payment-7": 1.0}, all_)[0]["wrong"] == ["payment-7: only in the journal"]
    assert not report.agree(pays, journal, all_[1:])[0]["ok"]  # a payment without a row in the report
    assert [c["ok"] for c in report.agree(None, journal, all_) + report.agree(pays, None, all_)] == [None] * 4


def test_the_payment_history_is_filtered_by_kind_and_company():
    made = lambda p, who, **kw: {**p, "created": "2026-12-01T09:00:00", "rejected": None, "why": None, "bill": {**p["bill"], "supplier_name": who, **kw}}  # noqa: E731
    all_ = report.history([made(pay(1), "Konkan"), made(pay(2, "freight", 900.0), "Vindhya Transport", txn="TX-000001"), made(pay(3, "freight", 700.0), "Sagar Carriers", txn="TX-000002"), made(pay(4, "freight", 50.5), "VINDHYA  Transport", txn="TX-000003"),
                           {**made(pay(5, state="rejected"), "Konkan"), "rejected": "Not ours"}, made(pay(6, state="ready"), "=Konkan")], {1: "TX-000001"})
    ids = lambda **kw: [r["id"] for r in report.picked(all_, **kw)]  # noqa: E731
    assert ids() == [4, 3, 2, 1, 6, 5] and ids(kind="freight") == [4, 3, 2] and ids(kind="freight", party="Vindhya Transport") == [4, 2] and ids(kind="goods") == [1, 6, 5]
    assert ids(state="refused") == [5] and ids(state="waits") == [6] and ids(until="2026-12-05") == [6, 5] and ids(q="tx-000001") == [2, 1] and ids(q="r3") == [3]
    t = report.paid_sums(all_)
    assert t["paid"] == {"goods": {"count": 1, "amount": 118.0}, "freight": {"count": 3, "amount": 1650.5}} and t["parties"][0] == {"kind": "freight", "party": "VINDHYA  Transport", "count": 2, "amount": 950.5}
    text = report.table(all_, report.HISTORY, {"kind": report.KINDS, "state": report.STANDS})
    assert "Truck service" in text and "Refused,,Not ours" in text and "'=Konkan" in text


def test_the_tax_history_holds_every_paper_once(ledger):
    ledger.post("/feed", json={"bills": [bill(1), bill(2, "blocked"), {**bill(3), "refused": {"said": "", "found": ""}}], "payments": []})
    ledger.post("/v1/entries", json={"kind": "sale", "date": "2026-12-07", "rate": 18, "cash": 1180, "unit": "goods"})
    r = ledger.get("/v1/reports/gsthistory?period=2026-12").json()
    months, paid, papers = (p["rows"] for p in r["parts"])
    assert months[0]["c"] == ["2026-12", 1000, 180, 36, 36, 144, 0, 0] and not paid and all(ok for _, ok in r["checks"]) and len(r["checks"]) == 2
    assert sorted(y["c"][-1] for y in papers) == ["Claimed", "Claimed, but the bill was refused in Pay", "On hold", "Tax on a sale"]
    assert ledger.get("/v1/reports/gsthistory/csv?period=2026-12").status_code == ledger.get("/v1/reports/gsthistory/xlsx?period=2026-12").status_code == 200


def test_the_transport_stands_in_the_report_with_its_amount():
    links = [{"module": m, "record_id": i, "status": "ok", "summary": ""} for m, i in (("trucks", 1), ("payments", 1), ("transport", 9))]
    job = [{"txn": "TX-000001", "truck": "GO", "read": {"transporter": "Sagar"}, "result": {"amount": "3700.00"}}]
    make = lambda pays: report.rows([{"txn_id": "TX-000001", "created": "2026-12-18T08:00:00", "links": links}], [{"id": 1}], [], pays, job, [], [])[0]  # noqa: E731
    keys = ("freight", "carrier", "freight_amount", "freight_paid", "freight_reference", "state")
    r = make([pay(1), pay(9, "freight", 3650.0)])
    assert [r[k] for k in keys] == ["paid", "Konkan", 3650.0, "2026-12-10", "R9", "done"]
    assert [make([pay(1), pay(9, "freight", 3650.0, "rejected")])[k] for k in keys] == ["open", "Sagar", 3700.0, "", "", "transport"]  # refused: the agreed price again
    t = report.totals([r])
    assert (t["paid"], t["transport"], t["transport_paid"]) == (118.0, 3650.0, 3650.0) and "Transport amount (INR)" in report.table([r]) and report.chosen([r], q="r9") == [r]

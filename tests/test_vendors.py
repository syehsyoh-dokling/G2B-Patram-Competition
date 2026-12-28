"""Vendors and the report of all purchases. No key, no model."""
import io
import json
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from suite import report
from test_desk import fresh

ME = {"kind": "goods", "name": "Konkan Supplies", "gstin": "27ZZZFX4208G6ZD", "emails": ["Sales@Konkan.example", "sales@konkan.example"]}
ACCOUNT = {"holder": "Konkan Supplies", "account": "9902 0011 7284 821", "ifsc": "synb0004208", "size": "small", "how": "called them"}


@pytest.fixture
def pay(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.payments", SUITE_MODE="own")
    return m, TestClient(m.app)


def photo():
    b = io.BytesIO()
    Image.new("RGB", (300, 200), "white").save(b, "PNG")
    return {"files": ("passbook.png", b.getvalue())}


def test_a_vendor_is_known_by_its_gstin(pay):
    _, c = pay
    v = c.post("/v1/vendors", json=ME).json()
    assert v["emails"] == ["sales@konkan.example"] and v["account"] is None and v["bills"] == 0
    assert c.post("/v1/vendors", json=ME).status_code == 409
    assert c.post("/v1/vendors", json={**ME, "gstin": "27ZZZ"}).status_code == 422 and c.post("/v1/vendors", json={**ME, "gstin": ""}).status_code == 422
    assert c.post("/v1/vendors", json={**ME, "gstin": "24ZZZFJ9904E4ZQ", "emails": ["no address"]}).status_code == 422
    assert c.post(f"/v1/vendors/{v['id']}", json={**ME, "phone": "123"}).json()["phone"] == "123"
    assert c.post(f"/v1/vendors/{v['id']}", json={**ME, "gstin": "24ZZZFJ9904E4ZQ"}).status_code == 409  # its account hangs on the number
    t = c.post("/v1/vendors", json={"kind": "transport", "name": "Sagar Goods Carriers"})
    assert t.status_code == 201 and t.json()["gstin"] is None


def test_the_passbook_fills_the_form_and_a_person_saves(pay, monkeypatch):
    m, c = pay
    from suite import vendors
    answer = json.dumps({"account_holder": "R K Traders", "account_number": "880100553190467", "ifsc": "SYNB0007731"})
    monkeypatch.setattr(vendors, "patram", lambda: lambda *_: answer)
    i = c.post("/v1/vendors", json=ME).json()["id"]
    assert c.get(f"/v1/vendors/{i}/passbook").status_code == 404
    assert c.post(f"/v1/vendors/{i}/passbook", files=photo()).status_code == 202
    for _ in range(50):
        if (v := c.get(f"/v1/vendors/{i}").json())["proof_state"] != "reading":
            break
        time.sleep(0.05)
    assert v["proof"]["account"] == "880100553190467" and v["other_name"] and v["account"] is None  # reading saves nothing
    assert c.post(f"/v1/vendors/{i}/account", json={**ACCOUNT, "how": "  "}).status_code == 422
    assert c.post(f"/v1/vendors/{i}/account", json={**ACCOUNT, "ifsc": "27ZZZFX4208"}).status_code == 422
    v = c.post(f"/v1/vendors/{i}/account", json=ACCOUNT).json()
    assert v["account"]["account"] == "990200117284821" and v["account"]["ifsc"] == "SYNB0004208" and v["account"]["first_paid"] is None
    # the same account is found when a bill of this vendor comes, and every change is kept
    assert m.supplier("27ZZZFX4208G6ZD")["holder"] == "Konkan Supplies" and len(m.db.execute("SELECT * FROM changes").fetchall()) == 1
    c.post(f"/v1/vendors/{i}/remove")
    assert m.supplier("27ZZZFX4208G6ZD") and c.get("/v1/vendors").json()["met"][0]["gstin"] == "27ZZZFX4208G6ZD"


def test_only_who_releases_payments_confirms_an_account():
    from suite import accounts
    who = {"root": False, "parts": ["goods"], "pays": False}
    assert accounts.may(who, "POST", "/api/payments/v1/vendors/3/account") and not accounts.may(who, "POST", "/api/payments/v1/vendors/3/passbook")
    assert not accounts.may({**who, "pays": True}, "POST", "/api/payments/v1/vendors/3/account") and not accounts.may(who, "GET", "/api/report")
    assert accounts.may({**who, "parts": ["transport"]}, "GET", "/api/report") and accounts.may({**who, "parts": ["office"]}, "GET", "/api/payments/v1/vendors")


def link(m, i, status="ok", summary=""):
    return {"module": m, "record_id": i, "status": status, "summary": summary}


GATE = [{"id": 1, "vehicle": "MH19CB4071", "vehicles": ["MH19CB4071"], "invoice": "SYN/1", "seller": "27ZZZFX4208G6ZD", "arrived": "2026-12-18T09:12:00"}]
BILL = [{"id": 1, "values": {"supplier_name": "Konkan Supplies (SYNTHETIC)", "supplier_gstin": "27ZZZFX4208G6ZD", "invoice_number": "SYN/1", "grand_total": "1000.50"}}]
PAY = [{"id": 1, "state": "paid", "paid": "2026-12-18T12:00:00", "reference": "SB-1", "result": {"due": "2026-12-26"}, "bill": {"supplier_gstin": "27ZZZFX4208G6ZD", "supplier_name": "K", "invoice_number": "SYN/1", "grand_total": 1000.5}}]


def rows(links, pay=PAY, jobs=(), notes=()):
    return report.rows([{"txn_id": "TX-000001", "created": "2026-12-18T08:00:00", "links": links}], GATE, BILL, pay, list(jobs), [{"gstin": "27ZZZFX4208G6ZD", "name": "=Konkan"}], list(notes))


def test_one_row_from_the_papers_to_the_payment():
    whole = [link("trucks", 1), link("invoices", 1), link("books", 1), link("payments", 1)]
    r = rows(whole)[0]
    assert (r["state"], r["amount"], r["paid"], r["reference"], r["vehicle"], r["due"], r["freight"]) == ("done", 1000.5, "2026-12-18", "SB-1", "MH19CB4071", "2026-12-26", None)
    assert rows(whole, jobs=[{"txn": "TX-000001", "truck": "GO"}])[0]["state"] == "transport"  # its transport is not paid yet
    assert rows([link("trucks", 1, "stop")], jobs=[{"txn": "TX-000001", "truck": "HOLD"}])[0]["freight"] is None
    both = PAY + [{**PAY[0], "id": 2, "bill": {}}]
    assert rows([*whole, link("transport", 2)], both, [{"txn": "TX-000001"}])[0]["state"] == "done"
    assert rows(whole[:1])[0]["state"] == "next" and rows(whole[:1])[0]["vendor"] == "=Konkan"  # known from the GSTIN at the gate
    assert rows([link("trucks", 1, "stop", "Hold")])[0]["state"] == "held" and rows([link("trucks", 1, "person")])[0]["state"] == "you"
    assert rows([link("library", 1)]) == [] and rows(whole, notes=[{"txn": "TX-000001", "looked": None}, {"txn": "TX-000001", "looked": "x"}])[0]["notes"] == 1


def test_filters_totals_and_the_table():
    all_ = rows([link("trucks", 1), link("payments", 1)]) + [{**rows([link("trucks", 1)])[0], "txn": "TX-000002", "started": "2026-12-20T08:00", "vendor": "Other", "gstin": ""}]
    pick = lambda **k: [r["txn"] for r in report.chosen(all_, **k)]  # noqa: E731
    assert pick() == ["TX-000001", "TX-000002"] and pick(since="2026-12-19") == ["TX-000002"] and pick(until="2026-12-18") == ["TX-000001"] and pick(state="done") == ["TX-000001"]
    assert pick(vendor="27ZZZFX4208G6ZD") == ["TX-000001"] and pick(vendor="Other") == ["TX-000002"] and pick(q="mh 19-cb") == ["TX-000001", "TX-000002"] and pick(q="sb1") == ["TX-000001"] and pick(q="nothing") == []
    t = report.totals(all_)
    assert (t["count"], t["paid"], t["states"]["done"], t["states"]["next"]) == (2, 1000.5, 1, 1)
    csv = report.table(all_)
    assert csv.count("\n") == 3 and "'=Konkan" in csv and "Finished" in csv

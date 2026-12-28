"""Ways around a rule that a reviewer found on 28 December 2026: another spelling of an address, another order of events, lost keys. No network and no key."""
import json
import sys

import pypdfium2 as pdfium
import pytest
from fastapi.testclient import TestClient
from test_trips import fresh, until

from suite import common, payable
from test_orders import jpg

V = {"order_number": "PO-1", "order_date": "2026-12-01", "vendor_name": "Konkan Supplies", "buyer_name": "Tapti Wholesale"}
LINE = {"description": "Hex bolt M10", "quantity": "100", "unit": "NOS", "rate": "10", "gst": "18"}
FACTS = {"supplier_name": "Konkan Supplies", "invoice_date": "2026-12-05", "grand_total": 1180.0, "lines": [{"description": "Hex bolt M10", "quantity": 100, "rate": 10, "amount": 1000}], "ready": True,
         "began": "2099-01-01T00:00:00", "have": ["invoice"]}


def test_a_number_has_one_spelling_in_an_address(monkeypatch, tmp_path):
    c = TestClient(fresh(monkeypatch, tmp_path, "suite.modules.ui").app, headers={"x-suite": "1", "x-bills": "1"})
    for x in ("+9", "%2B9", "-9", "9.0", "1_0", "%209", "٩"):
        assert c.post(f"/api/payments/v1/records/{x}/approve", json={}).status_code == 400, x
        assert c.post(f"/books/api/bills/{x}/field", json={}).status_code == 400, x
    assert c.post("/api/payments/v1/records/9/approve", json={}).status_code != 400


def test_an_account_that_was_removed_is_gone_at_once(monkeypatch, tmp_path):
    fresh(monkeypatch, tmp_path, "suite.modules.ui")
    a = sys.modules["suite.accounts"]
    monkeypatch.setattr(a, "ON", True)
    a.save_person(a.Person(email="root@x.example", name="R", root=True))
    code = a.save_person(a.Person(email="gone@x.example", name="G", parts=["transport"]))["code"]
    a.join(a.Invited(email="gone@x.example", code=code, password="x" * 12))
    real = a.scrypt

    def while_root_removes_it(p, salt):
        a.remove_person("gone@x.example", "root@x.example")
        return real(p, salt)
    monkeypatch.setattr(a, "scrypt", while_root_removes_it)
    assert a.who(a.login(a.Login(email="gone@x.example", password="x" * 12))) is None


@pytest.fixture
def orders(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.orders", SUITE_MODE="demo", SUITE_TODAY="2026-12-18")

    def nothing():
        def ask(*_):
            raise common.NotInDemo
        return ask
    monkeypatch.setattr(m, "patram", nothing)
    with TestClient(m.app) as c:
        yield c
    m.db.close()


def tell(c, txn, **k):
    x = json.dumps({**FACTS, "txn": txn, "record": f"invoices/{txn}", **k})
    c.post("/v1/deliveries", data={"x": x}, files={"file": ("i.jpg", jpg())})
    return until(lambda: c.post("/v1/deliveries", data={"x": x}).json(), lambda d: d["ready"])


def test_an_order_is_used_up_by_the_payment_and_not_by_the_number_of_the_purchase(orders):
    c = orders
    o = c.post("/v1/written", json={"values": V, "lines": [LINE], "required": [], "auto": True, "once": True}).json()["id"]
    tell(c, "TX-000001", supplier_name="Konkan Suplies Unread")
    assert not tell(c, "TX-000002")["stop"] and c.post("/v1/deliveries/TX-000002/release").status_code == 200
    c.post("/v1/deliveries/TX-000001/order", json={"order": o, "why": "same vendor"})
    late = tell(c, "TX-000001")
    assert late["stop"] and "TX-000002 was that delivery" in late["why"][0] and c.post("/v1/deliveries/TX-000001/release").status_code == 409
    assert not c.get("/v1/deliveries/TX-000002").json()["stop"]  # the one that was there first keeps its place


def test_an_invoice_for_an_order_that_was_refused_says_so(orders, monkeypatch):
    c, m = orders, sys.modules["suite.modules.orders"]
    c.post("/v1/written", json={"values": {**V, "order_number": "PO-7"}, "lines": [LINE], "required": [], "auto": False, "once": True})  # from the first order on, one is needed
    m.run("INSERT INTO orders (created, kind, origin, name, pages, state, read) VALUES ('x','po','upload','x',1,'cancelled',?)", (json.dumps({"values": {"order_number": "PO-9"}, "lines": []}),))
    tell(c, "TX-000001")
    m.run("UPDATE deliveries SET number='PO-9', order_id=NULL WHERE txn='TX-000001'")
    x = m.check("TX-000001")
    assert x["stop"] and "refused here" in x["why"][0]


def test_a_line_without_a_price_is_a_question():
    from suite import orders as O
    c = {"kind": "contract", "state": "open", "once": False, "values": V, "lines": [{"description": "Hex bolt M10", "rate": "10"}]}
    assert [f["stop"] for f in O.compare(c, {**FACTS, "lines": [{"description": "Hex bolt M10", "amount": 900000}]}, [], None)] == [True]


PAID = {"kind": "goods", "supplier_name": "Konkan Supplies", "supplier_gstin": "27ZZZFX4208G6ZD", "invoice_number": "SYN/2001", "invoice_date": "2026-12-07", "grand_total": 2222.0, "accepted_on": "2026-12-11", "accepted_from": "arrival",
        "steps": {"trucks": "ok", "invoices": "ok", "books": "ok"}, "approved": "2026-12-12"}
ACCOUNT = {"account": "990200117284821", "ifsc": "SYNB0004208", "holder": "Konkan Supplies", "size": "small", "agreed_days": None}


def test_a_bill_whose_number_was_read_a_little_differently_is_a_question():
    from datetime import date
    say = lambda **k: payable.decide({**PAID, **k}, {**ACCOUNT, "state": "sure"}, ACCOUNT, [PAID], date(2026, 12, 18))["outcome"]  # noqa: E731
    assert say(invoice_number="SYN/2O01") == "PERSON" and say(invoice_number=None) == "PERSON" and say(invoice_number="SYN/2001") == "HOLD"
    assert say(invoice_number="SYN/2002") == "READY"  # two equal loads on one day are two bills


def test_lost_keys_say_nothing_about_an_order_that_the_bank_has(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.payments", SUITE_MODE="demo", SUITE_TODAY="2026-12-18")
    from suite import bank_client
    row = {"transfer": {"request_id": "r", "attempt": 1, "id": None, "status": "NEW", "bank": "x", "way": "airwallex", "why": None}, "instruction": {"account_number": "1", "ifsc": "S"}, "gstin": "G"}

    class Bank:
        way, record = "airwallex", None

        def look(self, _):
            raise bank_client.NoEntry("the keys are missing")
        send = lambda self, *_: self.look(0)  # noqa: E731

    def after(**t):
        i = m.run("INSERT INTO payments (created, name, state, gstin, bill, transfer) VALUES ('x','x','paying','G','{}',?)", (json.dumps({**row["transfer"], **t}),)).lastrowid
        m.settle({**row, "id": i, "transfer": {**row["transfer"], **t}}, Bank())
        return m.db.execute("SELECT state FROM payments WHERE id=?", (i,)).fetchone()["state"]
    assert after(id="T1", status="SCHEDULED") == after(asked=True) == "paying" and after() == "returned"  # never sent: it may be sent again
    m.db.close()


def test_the_numbers_of_a_supplier_may_begin_again_in_april():
    sys.path.insert(0, str(common.ROOT / "track4"))
    import books
    v = {"supplier_gstin": "24ZZZFJ9904E4ZQ", "invoice_number": "1", "invoice_date": "2026-04-03", "grand_total": 5.0}
    other = lambda d: [{"id": 1, "digest": "y", "values": {**v, "invoice_date": d, "grand_total": 9.0}}]  # noqa: E731
    assert books.duplicate_of(v, "x", other("2025-04-05")) == (None, None) and books.duplicate_of(v, "x", other("2026-12-05")) == (1, "duplicate")


def test_a_page_as_large_as_a_house_is_drawn_smaller():
    d = pdfium.PdfDocument.new()
    big, a4 = d.new_page(5000, 5000), d.new_page(595, 842)
    assert (5000 * common.sharp(big)) ** 2 <= 60_000_001 and common.sharp(a4) == 150 / 72


def test_no_payment_before_the_truck_has_come(monkeypatch):
    """Asked from the server itself, whatever a page sends."""
    import asyncio

    import pytest
    from fastapi import HTTPException

    from suite.modules import ui

    class R:
        def __init__(self, x):
            self.x = x

        def json(self):
            return self.x

    came = {"arrived": "ahead"}

    async def ask(module, method, path, **kw):
        return R([] if "gate" in path else {"state": "done"} if module == "books" else {"state": "ready", "decision": None, "outcome": "GO", **came})

    monkeypatch.setattr(ui, "ask", ask)
    go = lambda: asyncio.run(ui.steps_passed({"steps": {"trucks": "ok", "books": "ok"}}, {"trucks": 1, "books": 1}))  # noqa: E731
    with pytest.raises(HTTPException, match="not come yet"):
        go()
    came["arrived"] = "2026-12-11"
    go()

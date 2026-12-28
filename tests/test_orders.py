"""Purchase orders and contracts: the rules, the module, and what the UI server lets through to a payment."""
import io
import json
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from suite import order_sheet
from suite import orders as O
from test_trips import fresh, until

V = {"order_number": "PO/26-27/0418", "order_date": "2026-12-01", "vendor_name": "Konkan Supplies", "vendor_gstin": "27ZZZFX4208G6ZD", "buyer_name": "Tapti Wholesale", "buyer_gstin": "24ZZZFJ9904E4ZQ", "delivery_date": "2026-12-15", "grand_total": "59000.00"}
L = [{"description": "Steel fasteners", "hsn": "7318", "quantity": "100", "unit": "KGS", "rate": "500", "gst": "18"}]


def order(**kw):
    return {"id": 1, "kind": "po", "state": "open", "once": False, "auto": False, "required": [], "values": V, "lines": L, **kw}


def bill(q=50, rate=500.0, **kw):
    return {"supplier_gstin": V["vendor_gstin"], "supplier_name": "Konkan Supplies", "buyer_gstin": V["buyer_gstin"], "invoice_date": "2026-12-07", "grand_total": q * rate * 1.18, "lines": [{"description": "Steel fasteners", "hsn": "7318", "quantity": q, "rate": rate, "amount": q * rate}], **kw}


def held(o, facts, before=(), printed=None):
    return {f["key"].rstrip("0123456789") for f in O.compare(o, facts, list(before), printed) if f["stop"]}


def test_an_invoice_that_keeps_to_its_order_is_not_stopped():
    assert held(order(), bill()) == set()
    assert held(order(), bill(), [bill()], "PO/26-27/0418") == set()  # the second half


@pytest.mark.parametrize("facts, key", [
    (bill(rate=510.0), "price"), (bill(q=101), "quantity"), (bill(supplier_gstin="29ZZZFA7772D2ZN"), "vendor"), (bill(buyer_gstin="29ZZZFA7772D2ZN"), "buyer"),
    (bill(invoice_date="2026-11-20"), "early"), (bill(lines=[{"description": "Copper wire", "hsn": "8544", "quantity": 1, "rate": 5, "amount": 5}]), "article"), (bill(grand_total=70000.0), "total")])
def test_every_way_to_break_an_order_is_found(facts, key):
    assert key in held(order(), facts)


def test_deliveries_are_added_up_and_one_time_is_one_time():
    assert "quantity" in held(order(), bill(60), [bill(60)])
    assert held(order(once=True), bill(), [{**bill(), "txn": "TX-000001"}]) >= {"used"}
    assert "ended" in held(order(kind="contract", values={**V, "valid_until": "2026-12-05"}), bill())
    assert "closed" in held(order(state="cancelled"), bill()) and "number" in held(order(), bill(), printed="PO/9")


def test_the_order_goes_only_to_its_own_vendor():
    assert O.vendor_fits(V, "Konkan Supplies", V["vendor_gstin"]) is None
    assert O.vendor_fits(V, "Narmada Traders", "29ZZZFA7772D2ZN") and O.vendor_fits(V, "Narmada Traders", None)
    assert O.vendor_fits(V, "Konkan Supplies", "29ZZZFA7772D2ZN")  # same name, another company


def test_the_tax_is_split_within_a_state():
    t = O.total(V, L)
    assert t["igst"] == "9000.00" and Decimal(t["grand_total"]) == 59000
    t = O.total({**V, "buyer_gstin": V["vendor_gstin"]}, L)
    assert t["cgst"] == t["sgst"] == "4500.00"


def test_the_pdf_of_a_long_order_has_every_line():
    pages = order_sheet.draw({**V, "terms": "One.\n" * 40}, [{**L[0], "description": f"Article {n} " + "x" * 90} for n in range(60)])
    assert len(pages) > 2 and order_sheet.pdf(pages)[:5] == b"%PDF-"


def jpg():
    b = io.BytesIO()
    Image.new("RGB", (60, 80), "white").save(b, "JPEG")
    return b.getvalue()


@pytest.fixture
def module(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.orders")
    m.stop.clear()
    said = {"number": "null", "paper": "PACKING"}

    def ask(page, prompt, n):
        if prompt in O.ORDER_ASK:
            return json.dumps({"order_number": None if said["number"] == "null" else said["number"], "invoice_number": "SYN/1"})
        if prompt == O.WHAT:
            return said["paper"]
        if prompt == O.FORMAT:
            return json.dumps({"title": "Order for goods", "labels": {"order_number": "Order ref."}, "columns": ["Sr", "Item", "Qty", "Price"], "terms": ["Pay in 30 days"]})
        return json.dumps({"lines": L}) if '"lines"' in prompt else json.dumps(V)

    monkeypatch.setattr(m, "patram", lambda: ask)
    with TestClient(m.app) as c:
        yield c, said


def tell(c, txn="TX-000001", pic=True, **kw):
    x = json.dumps({**bill(), "txn": txn, "began": "2099-01-01T00:00:00", "ready": True, "record": "invoices/1", "have": ["invoice"], **kw})
    return c.post("/v1/deliveries", data={"x": x}, files={"file": ("i.jpg", jpg())} if pic else {}).json()


def written(c, **kw):
    r = c.post("/v1/written", json={"values": V, "lines": L, "required": [], "auto": True, **kw})
    assert r.status_code == 201, r.text
    return r.json()


def test_upload_read_confirm(module):
    c, _ = module
    i = c.post("/v1/orders", files={"files": ("po.jpg", jpg())}, data={"kind": "po"}).json()["id"]
    o = until(lambda: c.get(f"/v1/orders/{i}").json(), lambda o: o["state"] == "check")
    assert o["read"]["values"]["order_number"] == V["order_number"] and o["read"]["lines"][0]["rate"] == "500"
    assert c.post(f"/v1/orders/{i}/match", json={"name": "Konkan Supplies"}).status_code == 409  # not confirmed
    assert c.post(f"/v1/orders/{i}/confirm", json={"values": {**V, "vendor_name": ""}, "lines": L}).status_code == 422
    assert c.post(f"/v1/orders/{i}/confirm", json={"values": V, "lines": L, "required": ["invoice"]}).json()["state"] == "open"
    assert c.post("/v1/written", json={"values": V, "lines": L}).status_code == 409  # the same number twice
    assert c.post(f"/v1/orders/{i}/match", json={"name": "Narmada Traders", "gstin": "29ZZZFA7772D2ZN"}).status_code == 409
    assert c.post(f"/v1/orders/{i}/match", json={"name": "Konkan Supplies", "gstin": V["vendor_gstin"]}).status_code == 200


def test_the_list_says_how_an_order_came(module):
    c, _ = module
    ids = [c.post("/v1/orders", files={"files": (f"{n}.jpg", jpg())}, data={"kind": "po"}).json()["id"] for n in ("up", "api", "mail")]
    until(lambda: c.get("/v1/orders").json()["orders"], lambda x: all(o["state"] == "check" for o in x))
    c.post(f"/v1/orders/{ids[1]}/came", json={"way": "api", "sender": "Purchasing software", "to": [], "at": "2026-12-28T07:00:00"})
    c.post(f"/v1/orders/{ids[2]}/came", json={"sender": "ravi@tapti-wholesale.example", "to": ["sales@konkan-supplies.example"], "at": "2026-12-28T07:00:00"})
    written(c, values={**V, "order_number": "WRITTEN-1"})
    x = {o["id"]: o for o in c.get("/v1/orders").json()["orders"]}
    assert [x[i]["via"] for i in ids] == ["upload", "api", "email"] and [o["via"] for k, o in x.items() if k not in ids] == ["form"]
    assert x[ids[0]]["values"]["order_number"] == V["order_number"] and x[ids[0]]["confirmed"] is None  # what Patram read, and not confirmed
    assert x[ids[2]]["sent"]["way"] == "copy" and x[ids[1]]["sent"] is None
    assert c.post(f"/v1/orders/{ids[0]}/came", json={"way": "pigeon", "sender": "x", "to": [], "at": "x"}).status_code == 422


def test_a_ticked_paper_has_to_come(module):
    c, said = module
    o = written(c, required=["invoice", "eway", "packing"])
    tell(c)
    d = until(lambda: c.get("/v1/deliveries/TX-000001").json(), lambda d: d["ready"])
    assert d["order"]["id"] == o["id"] and d["missing"] == ["eway", "packing"] and d["stop"]
    assert c.post("/v1/deliveries/TX-000001/accept", json={"key": "missing", "why": "never mind"}).status_code == 409
    said["paper"] = "INVOICE"  # something else than what was asked for
    p = c.post("/v1/papers", files={"files": ("p.jpg", jpg())}, data={"kind": "packing", "txn": "TX-000001"}).json()["id"]
    d = until(lambda: c.get("/v1/deliveries/TX-000001").json(), lambda d: d["papers"][0]["state"] == "look")
    assert "packing" in d["missing"]
    c.post(f"/v1/papers/{p}/accept", json={"why": "the list is printed on the back"})
    d = tell(c, pic=False, have=["invoice", "eway"])
    assert not d["missing"] and not d["stop"] and d["auto"]


def test_a_difference_is_accepted_for_exactly_these_numbers(module):
    c, _ = module
    written(c)
    tell(c, **bill(rate=510.0))
    d = until(lambda: c.get("/v1/deliveries/TX-000001").json(), lambda d: d["ready"])
    assert d["stop"]
    for f in d["findings"]:
        if f["stop"]:
            c.post("/v1/deliveries/TX-000001/accept", json={"key": f["key"], "why": "agreed by phone"})
    assert not c.get("/v1/deliveries/TX-000001").json()["stop"]
    assert tell(c, pic=False, **bill(rate=520.0))["stop"]


def test_a_purchase_without_an_order(module):
    c, said = module
    said["number"] = "PO/77"
    c.post("/v1/written", json={"values": {**V, "vendor_name": "Other", "vendor_gstin": "29ZZZFA7772D2ZN"}, "lines": L})
    assert not tell(c, "TX-000001", began="2020-01-01T00:00:00")["needed"]  # began before the first order
    tell(c, "TX-000002")
    d = until(lambda: c.get("/v1/deliveries/TX-000002").json(), lambda d: d["ready"])
    assert d["stop"] and d["order"] is None and "PO/77" in d["why"][0]
    assert c.post("/v1/deliveries/TX-000002/order", json={"order": None, "why": ""}).status_code == 422
    d = c.post("/v1/deliveries/TX-000002/order", json={"order": None, "why": "bought in the shop"}).json()
    assert not d["stop"] and d["auto"] is False  # a person still releases the payment


def test_a_sample_gives_the_form_its_look(module):
    c, _ = module
    i = c.post("/v1/formats", files={"files": ("sample.jpg", jpg())}).json()["id"]
    f = until(lambda: c.get("/v1/formats").json()[0], lambda f: f["state"] == "ready")["result"]
    assert f["labels"]["order_number"] == "Order ref" and f["columns"] == {"description": "Item", "quantity": "Qty", "rate": "Price"} and f["terms"]
    o = written(c, shape=i)
    assert o["print"] and c.get(f"/v1/orders/{o['id']}/file").content[:5] == b"%PDF-"

"""The ledger module, the two kinds of phones, and bills that go to the archive. No network and no key."""
import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_trips import fresh, jpg  # noqa: E402

BILL = {"id": 1, "txn": "TX-000001", "state": "done", "itc": "claim", "itc_why": [], "split": [{"rate": 18, "taxable": 1000.0, "tax": 180.0}],
        "values": {"supplier_name": "शारदा भंडार", "supplier_gstin": "24ZZZFT2662Y9Z7", "buyer_gstin": "24ZZZFJ9904E4ZQ", "invoice_number": "A-1", "invoice_date": "2026-12-05", "place_of_supply": "24", "taxable_value": 1000.0, "cgst": 90.0, "sgst": 90.0, "igst": 0.0, "round_off": 0.0, "grand_total": 1180.0}}


@pytest.fixture
def ledger(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.ledger", SUITE_MODE="demo", SUITE_TODAY="2026-12-18")
    with TestClient(m.app) as c:
        yield c
    m.db.close()


def lines(c, period="2026-27"):
    return c.get(f"/v1/reports/table?period={period}").json()["parts"][0]["rows"][:-1]


def test_a_bill_and_its_payment_share_one_id(ledger):
    pay = {"id": 7, "txn": "TX-000001", "bill_id": 1, "state": "paid", "paid": "2026-12-10", "reference": "R1", "bill": BILL["values"]}
    for _ in range(2):  # the same state twice changes nothing
        ledger.post("/feed", json={"company": {"name": "Tapti", "gstin": "24ZZZFJ9904E4ZQ"}, "bills": [BILL], "payments": [pay]})
    t = lines(ledger)
    assert len(t) == 6 and {y["c"][1] for y in t} == {"TX-000001"} and t[0]["c"][3] == "शारदा भंडार"
    assert ledger.get("/v1/brief").json()["to_pay"] == 0
    ledger.post("/feed", json={"bills": None, "payments": None})  # a module that did not answer takes nothing away
    assert len(lines(ledger)) == 6
    ledger.post("/feed", json={"bills": [], "payments": []})
    assert not lines(ledger)
    ledger.post("/feed", json={"bills": [BILL], "payments": []})
    assert len(lines(ledger)) == 4


def test_what_a_bill_was_for(ledger):
    ledger.post("/feed", json={"bills": [BILL]})
    assert ledger.post("/v1/use", json={"bill": 1, "use": "gold"}).status_code == 422
    ledger.post("/v1/use", json={"bill": 1, "use": "own"})
    ledger.post("/feed", json={"bills": [BILL]})
    assert [y["c"][5:8] for y in lines(ledger)] == [["Purchases GST 18%", 1180, ""], ["Trade payables", "", 1180]]


def test_entries_of_a_person(ledger):
    post = lambda **x: ledger.post("/v1/entries", json=x)  # noqa: E731
    a = post(kind="sale", date="2026-12-18", rate=18, cash=1180, once="k1").json()["key"]
    assert post(kind="sale", date="2026-12-18", rate=18, cash=1180, once="k1").json()["key"] == a and len(lines(ledger)) == 4  # sent again after a lost answer
    for bad in ({"kind": "sale", "date": "2026-12-19", "rate": 18, "cash": 5}, {"kind": "sale", "date": "2026-12-18", "rate": 12, "cash": 5}, {"kind": "expense", "date": "2026-12-18", "account": "x", "amount": 5}, {"kind": "sale", "date": "2026-12-18", "rate": 18, "cash": 5, "gstin": "24ZZZFJ9904E4ZA"}):
        assert post(**bad).status_code == 422, bad
    assert post(kind="opening", date="2026-12-01", opening={"cash": 500}).status_code == 201 and post(kind="opening", date="2026-12-01", opening={"cash": 9}).status_code == 409
    assert ledger.post(f"/v1/entries/{a}/withdraw", json={"why": "typed twice"}).status_code == 200 and ledger.post(f"/v1/entries/{a}/withdraw", json={"why": "again"}).status_code == 409
    assert len(lines(ledger)) == 2 and ledger.get("/v1/state").json()["own"][1]["why"] == "typed twice"
    ledger.post("/feed", json={"bills": [BILL]})
    assert ledger.post("/v1/entries/bill-1/withdraw", json={"why": "not here"}).status_code == 409


def test_every_report_of_the_sample_shop_fits_and_opens(ledger, monkeypatch):
    ledger.post("/feed", json={"company": {"name": "Tapti", "gstin": "24ZZZFJ9904E4ZQ"}, "bills": [BILL]})
    assert ledger.post("/v1/samples").status_code == 201 and ledger.post("/v1/samples").status_code == 409
    s = ledger.get("/v1/state").json()
    for key in s["reports"]:
        for p in s["periods"]:
            r = ledger.get(f"/v1/reports/{key}?period={p}")
            assert r.status_code == 200 and all(ok for _, ok in r.json()["checks"]) and "sample" in r.json()["notes"][0]
            assert all(len(y["c"]) == len(q["columns"]) for q in r.json()["parts"] for y in q["rows"]), key
        assert ledger.get(f"/v1/reports/{key}/csv").content[:3] == b"\xef\xbb\xbf"
    for key in ("all", "books", "bank", "tax", "itr4"):
        assert ledger.get(f"/v1/reports/{key}/xlsx").content[:2] == b"PK"
    assert ledger.get("/v1/reports/gold").status_code == 404 and ledger.get("/v1/reports/table?period=x").status_code == 422 and ledger.get("/v1/reports/table?period=2026-99").status_code == 422
    m = sys.modules["suite.modules.ledger"]

    def no_answer(prompt, most=0):  # as in the demo, which has no saved answer for this shop; without this the test would need a running server
        raise m.NotInDemo

    monkeypatch.setattr(m, "patram_text", lambda: no_answer)
    x = ledger.post("/v1/letter").json()
    assert x["by"] == "engine" and "working capital" in x["text"] and not any(ch.isdigit() for ch in x["text"]) and dict(map(tuple, x["figures"]))["Sales without GST"].startswith("Rs ")


def test_a_letter_that_is_only_a_row_of_numbers_is_refused(ledger, monkeypatch):
    m = sys.modules["suite.modules.ledger"]
    bad = "Our shop 2026-04-01 to 2026-12-18 150,000 rupees 1,215 rupees Bank, Please grant a working capital limit of 150,000 rupees. The attached statements are drafts from the books."  # what Patram wrote on 26 December 2026
    good = "Our shop buys and sells goods, and we ask you for a working capital limit to pay for goods before they are sold. The main figures are listed below. The attached statements are drafts from our books."
    answers = [bad, good]
    monkeypatch.setattr(m, "patram_text", lambda: lambda prompt, most: answers.pop(0))
    assert ledger.post("/v1/letter").json()["text"] == good
    ledger.post("/v1/entries", json={"kind": "opening", "date": "2026-02-01", "opening": {"stock": 90000}})
    ledger.post("/v1/entries", json={"kind": "sale", "date": "2026-12-10", "rate": 5, "cash": 105000})
    answers[:] = [bad, good]
    assert dict(map(tuple, ledger.post("/v1/letter").json()["figures"]))["Profit before tax"].startswith("not available")  # counted ten months ago
    answers[:] = [bad, good.replace("The main", "We are profitable. The main")]  # no stock count: nothing is known about a profit
    x = ledger.post("/v1/letter").json()
    assert x["by"] == "engine" and "profit" not in x["text"]


def test_the_two_kinds_of_phones(monkeypatch, tmp_path):
    ui = fresh(monkeypatch, tmp_path, "suite.modules.ui", SUITE_MODE="demo", SUITE_MODULES=json.dumps({n: f"http://{n}" for n in ("books", "transactions", "ledger", "camera", "inbox")}))
    asked = []

    def answer(r):
        asked.append((r.url.host, r.url.path, r.content))
        n = sum(a[:2] == ("books", "/api/bills") for a in asked)
        got = {"/api/bills": {"ids": [n], "bad": []}, "/v1/transactions": [{"txn_id": f"TX-{n:06d}"}], "/api/state": {"bills": [{"id": 1, "state": "review", "values": {"supplier_name": "A", "grand_total": 5}}]},
               "/v1/brief": {"sold_today": 1500, "sold_month": 2000, "bills_month": 1, "to_pay": 0, "credit": 5, "on_hold": 0}}
        return httpx.Response(200, json=got.get(r.url.path, {"ok": True}))

    monkeypatch.setattr(ui, "client", httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    c = TestClient(ui.app)  # without its loop in the background
    mine = {"x-suite": "1"}
    c.post("/api/demo", headers=mine)
    keys = {}
    for role in ("transport", "shop"):
        x = c.post("/api/phone/join", json={"code": c.post("/api/phones/code", json={"role": role}, headers=mine).json()["code"], "name": role}).json()
        assert x["role"] == role
        keys[role] = {"Authorization": f"Bearer {x['key']}"}
    assert [p["role"] for p in c.get("/api/phones").json()["phones"]] == ["transport", "shop"] and c.post("/api/phones/code", json={"role": "boss"}, headers=mine).status_code == 422
    f = lambda n: [("files", (f"{k}.jpg", jpg())) for k in range(n)]  # noqa: E731
    sale = {"kind": "sale", "date": "2026-12-18", "rate": 18, "cash": 5, "by": "somebody else"}
    for path, body in (("papers", {"files": f(3)}), ("gate", {"files": f(1)})):  # each side only what is its own
        assert c.post("/api/phone/" + path, headers=keys["shop"], **body).status_code == 403 and c.post("/api/phone/" + path, headers=keys["transport"], **body).status_code < 300
    assert c.post("/api/phone/bills", files=f(1), headers=keys["transport"]).status_code == 403 and c.get("/api/phone/shop", headers=keys["transport"]).status_code == 403 and c.post("/api/phone/entry", json=sale, headers=keys["transport"]).status_code == 403
    for _ in range(2):  # sent again after a lost answer: no bill twice
        assert c.post("/api/phone/bills", files=f(2), data={"key": "k"}, headers=keys["shop"]).json()["ids"] == ["TX-000001", "TX-000002"]
    assert sum(a[1] == "/api/bills" for a in asked) == 2
    assert c.post("/api/phone/entry", json=sale, headers=keys["shop"]).status_code == 201 and json.loads(asked[-1][2])["by"] == "Phone shop"
    for bad in ({**sale, "kind": "opening"}, {"date": "x"}, [], "x"):
        assert c.post("/api/phone/entry", json=bad, headers=keys["shop"]).status_code == 422
    assert "Sold today: 1,500" in c.get("/api/phone/shop", headers=keys["shop"]).json()["say"]
    assert c.post("/api/ledger/feed", json={}, headers=mine).status_code == 404  # only the UI server itself brings bills


def test_two_deliveries_are_no_copy(monkeypatch, tmp_path):
    """Same supplier, day and amount: kept without a person only if each bill has its own truck and its own e-way bill."""
    import asyncio

    ui = fresh(monkeypatch, tmp_path, "suite.modules.ui", SUITE_MODE="demo", SUITE_MODULES=json.dumps({n: f"http://{n}" for n in ("books", "transactions", "trucks")}))
    v = {"supplier_gstin": "27ZZZFX4208G6ZD", "invoice_date": "2026-12-13", "grand_total": "83839.00"}
    bills = lambda: [{"id": n, "state": "done" if n == 1 else "review", "duplicate": {"of": 1, "kind": "maybe"} if n == 2 else None, "values": {**v, "invoice_number": f"SYN/{n}"}} for n in (1, 2)]  # noqa: E731
    gate = lambda n, **x: {"id": n, "outcome": "GO", "arrived": "2026-12-16", "invoice": f"SYN/{n}", "bill": f"56370841350{n}", **x}  # noqa: E731
    links = [{"txn_id": f"TX-{n:06d}", "links": [{"module": m, "record_id": n} for m in ("trucks", "books")]} for n in (1, 2)]

    def kept(*trucks) -> int:
        sent = []

        def answer(r):
            sent.append((r.method, r.url.path))
            return httpx.Response(200, json={"/api/state": {"bills": bills()}, "/v1/gate": list(trucks), "/v1/transactions": links}.get(r.url.path, {"ok": True}))

        monkeypatch.setattr(ui, "client", httpx.AsyncClient(transport=httpx.MockTransport(answer)))
        asyncio.run(ui.two_deliveries())
        return sent.count(("POST", "/api/bills/2/duplicate"))

    assert kept(gate(1), gate(2)) == 1
    for bad in ({"bill": "563708413501"}, {"bill": None}, {"outcome": "PERSON"}, {"arrived": None}, {"invoice": "SYN/9"}):  # same e-way bill, unread, not cleared, not here, papers of another invoice
        assert kept(gate(1), gate(2, **bad)) == 0, bad
    assert kept(gate(1)) == 0  # a bill without a truck may be a copy


def test_a_bill_in_hindi_is_filed_under_its_supplier(tmp_path):
    from suite import archive

    p = tmp_path / "x.jpg"
    p.write_bytes(jpg())
    more = {"originals": [p], "papers": ["Supplier bill"], "values": {}, "supplier": {"gstin": "24ZZZFT2662Y9Z7", "name": "शारदा किराना भंडार"}, "invoice": "A/1", "day": "2026-12-05", "more": {}}
    place = archive.file_away(tmp_path / "a", "TX-000001", "books", 1, **more)
    assert "शारदा किराना भंडार 24ZZZFT2662Y9Z7" in place.as_posix() and (place / "Supplier bill.jpg").exists()
    archive.file_away(tmp_path / "a", "TX-000002", "invoices", 5, **{**more, "papers": ["Tax invoice"]})
    place = archive.file_away(tmp_path / "a", "TX-000002", "books", 2, **more)
    assert sorted(x.name for x in place.iterdir()) == ["Tax invoice.jpg", "_g2b_books_2.json", "_g2b_invoices_5.json"]  # not stored twice


def test_a_phone_asks_what_was_decided(monkeypatch, tmp_path):
    ui = fresh(monkeypatch, tmp_path, "suite.modules.ui", SUITE_MODE="demo", SUITE_MODULES=json.dumps({"passes": "http://passes"}))
    p = lambda n, v, o, **x: {"txn": f"TX-{n:06d}", "vehicle": v, "outcome": o, "arrived": None, "until": "2026-12-20", **x}  # noqa: E731
    trips = [p(3, None, "PERSON"), p(2, "GJ05AB1234", "HOLD"), p(1, "MH 19 DA 2278", "GO"), p(4, "MH19DA2278", "GO", arrived="2026-12-01")]
    monkeypatch.setattr(ui, "client", httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=trips))))
    c, mine = TestClient(ui.app), {"x-suite": "1"}
    c.post("/api/demo", headers=mine)
    ask = {}
    for role in ("transport", "staff", "shop"):
        key = c.post("/api/phone/join", json={"code": c.post("/api/phones/code", json={"role": role}, headers=mine).json()["code"], "name": role}).json()["key"]
        ask[role] = lambda v="", key=key: c.get("/api/phone/trucks", params={"vehicle": v}, headers={"Authorization": f"Bearer {key}"})
    assert ask["shop"]().status_code == 403 and ask["transport"]().status_code == 422 and ask["transport"]("MH19").status_code == 422
    one = ask["transport"]("mh19-da2278").json()
    assert one["trucks"] == 2 and "GJ05" not in one["say"] and "GO: the papers agree. E-way bill valid until 20 December 2026" in one["say"] and "Arrived 1 December 2026" in one["say"]
    assert ask["staff"]().json()["trucks"] == 4 and "HOLD" in ask["staff"]().json()["say"] and ask["transport"]("KA01AA0001").json()["say"] == "No papers of this truck yet"


def test_a_phone_without_a_code_only_when_it_was_allowed(monkeypatch, tmp_path):
    ui = fresh(monkeypatch, tmp_path, "suite.modules.ui", SUITE_MODE="demo", SUITE_MODULES="{}")
    at = lambda host: TestClient(ui.app, client=(host, 5000))  # noqa: E731
    me = {"name": "Phone", "role": "shop"}
    assert at("192.168.1.9").post("/api/phone/join", json=me).status_code == 403  # the usual start asks for a code
    monkeypatch.setenv("SUITE_PHONE_OPEN", "1")
    assert at("8.8.8.8").post("/api/phone/join", json=me).status_code == 403  # nobody from outside
    got = at("192.168.1.9").post("/api/phone/join", json=me).json()
    assert got["role"] == "shop" and ui.accounts.phone(f"Bearer {got['key']}")["role"] == "shop"
    assert at("192.168.1.9").post("/api/phone/join", json={**me, "code": "1234 5678"}).status_code == 403  # a wrong code stays wrong

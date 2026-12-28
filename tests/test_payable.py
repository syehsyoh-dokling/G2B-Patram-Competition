"""The step "Pay": the rules alone, and the module through its API. No model is needed."""
import csv
import importlib
import io
import json
import sys
import time
from datetime import date

import pytest

from suite import payable

OK = {"trucks": "ok", "invoices": "ok", "books": "ok"}
BILL = {"supplier_name": "Konkan Supplies (SYNTHETIC)", "supplier_gstin": "27ZZZFX4208G6ZD", "invoice_number": "SYN/26-27/2938", "invoice_date": "2026-12-07",
        "grand_total": 312807.62, "accepted_on": "2026-12-11", "accepted_from": "arrival", "steps": OK}
SAVED = {"account": "990200117284821", "ifsc": "SYNB0004208", "holder": "Konkan Supplies", "size": "small", "agreed_days": None}
SAME = {"state": "sure", "account": "990200117284821", "ifsc": "SYNB0004208", "holder": "Konkan Supplies"}
OTHER = {**SAME, "account": "880100553190467", "ifsc": "SYNB0007731"}
NONE = {"state": "none", "account": None, "ifsc": None, "holder": None}
TODAY = date(2026, 12, 18)


def go(bill=None, read=SAME, supplier=SAVED, paid=(), today=TODAY):
    return payable.decide({**BILL, **(bill or {})}, read, supplier, list(paid), today)


def test_everything_in_order():
    d = go()
    assert (d["outcome"], d["due"], d["late"], d["need"], d["account"]["account"]) == ("READY", "2026-12-26", False, [], SAVED["account"])
    assert go(read=NONE)["outcome"] == "READY"  # nothing on the bill: the saved account counts


def test_last_day_to_pay():
    small = lambda n: payable.due(BILL, {"size": "small", "agreed_days": n})[0]  # noqa: E731
    assert small(None) == date(2026, 12, 26) and small(30) == date(2027, 1, 10) and small(45) == small(90) == date(2027, 1, 25)
    assert payable.due(BILL, {"size": "other", "agreed_days": None})[0] is None and payable.due(BILL, {"size": "other", "agreed_days": 90})[0] == date(2027, 3, 11)
    assert payable.due(BILL, None)[0] == date(2026, 12, 26)  # not known: the shorter time
    assert not go(today=date(2026, 12, 26))["late"] and go(today=date(2026, 12, 27))["late"]
    assert "date of the invoice" in payable.due({**BILL, "accepted_from": "invoice"}, None)[1]


def test_another_account_is_held():
    d = go(read=OTHER)
    assert d["outcome"] == "HOLD" and d["need"] == ["account"] and d["account"] is None and "0467" in d["why"][0] and "4821" in d["why"][0]
    assert go(read={**SAME, "ifsc": "SYNB0009999"})["outcome"] == "HOLD"  # the same number at another branch
    assert go(read={**OTHER, "state": "doubt"})["outcome"] == "PERSON"  # a doubtful reading accuses nobody


def test_first_payment_needs_a_person():
    for read in (SAME, NONE, {**NONE, "state": "doubt"}):
        d = go(read=read, supplier=None)
        assert d["outcome"] == "PERSON" and d["need"] == ["account"] and d["account"] is None
    assert any("another name" in x for x in go(read={**SAME, "holder": "R K Traders"}, supplier=None)["why"])
    assert not any("another name" in x for x in go(read={**SAME, "holder": "KONKAN SUPPLIES PVT LTD"}, supplier=None)["why"])


def test_never_twice():
    paid = {**BILL, "approved": "2026-12-15T10:00:00"}
    d = go(paid=[{**paid, "invoice_number": "syn/26-27/2938"}])
    assert d["outcome"] == "HOLD" and d["blocked"]
    assert go(paid=[{**paid, "invoice_number": "SYN/26-27/2937"}])["outcome"] == "READY"
    assert go({"invoice_number": "101"}, paid=[{**paid, "invoice_number": "101", "invoice_date": "2026-02-07"}])["outcome"] == "READY"  # another financial year


def test_the_steps_before_count():
    assert go({"steps": {**OK, "invoices": "stop"}})["blocked"]
    assert go({"steps": {"books": "ok"}})["outcome"] == "PERSON" and not go({"steps": {"books": "ok"}})["blocked"]
    assert go({"steps": {**OK, "trucks": "person"}})["outcome"] == "PERSON"
    assert go({"grand_total": None})["blocked"]


def test_two_looks_at_the_bank_details():
    a = '{"account_holder": "Konkan Supplies", "account_number": "9902 0011 7284 821", "ifsc": "SYNB0004208"}'
    assert payable.bank([a, "```json\n" + a + "```"]) == SAME
    assert payable.bank([a, a.replace("821", "827")])["state"] == "doubt" and payable.bank([a, "no idea"])["state"] == "doubt"
    assert payable.bank(['{"account_number": null, "ifsc": null}'] * 2)["state"] == "none"
    assert payable.bank([a.replace("SYNB0004208", "27ZZZFX4208G6ZD")] * 2)["state"] == "doubt"  # a GSTIN is no IFSC


@pytest.mark.parametrize("text", ["The bill may be paid now to the account ending 0467; the saved one ends in 4821.", "Pay Rs 9,99,999.00 now."])
def test_a_wrong_note_is_not_shown(text):
    said, _ = payable.note(lambda *_: text, BILL, go(read=OTHER))
    assert said.by == "engine" and "HOLD" in said.text


def test_money_is_written_the_indian_way():
    assert [payable.rupees(x) for x in (5, 999.5, 1000, 312807.62, 12345678)] == ["Rs 5.00", "Rs 999.50", "Rs 1,000.00", "Rs 3,12,807.62", "Rs 1,23,45,678.00"]


PROVED = {**SAVED, "first_paid": "2026-11-04"}
RULE = {"on": True, "limit": 500_000, "day_limit": 1_000_000}


def test_when_a_bill_is_paid_without_a_person():
    why = lambda bill=None, read=SAME, supplier=PROVED, rule=RULE, spent=0: payable.not_automatic({**BILL, **(bill or {})}, read, supplier, go(bill, read, supplier), rule, spent)  # noqa: E731
    assert why() == []
    assert why(rule={**RULE, "on": False}) and why(supplier=SAVED) and why(supplier=None) and why(read=OTHER) and why(read=NONE)
    assert why(read={**SAME, "by": "person"}) and why({"steps": {"books": "ok"}}) and why({"grand_total": 500_000.01}) and why(spent=700_000)
    assert why({"order": "PO-1", "by_hand": False}) == [] and "PO-1 asks for a person" in why({"order": "PO-1", "by_hand": True})[0] and "without a purchase order" in why({"by_hand": True})[0]


def test_a_passbook_only_raises_questions():
    proof = lambda p, read=SAME, s=SAVED: payable.decide(BILL, read, s, [], TODAY, p)  # noqa: E731
    assert proof(SAME)["outcome"] == "READY" and proof(OTHER)["outcome"] == "PERSON" and proof({**SAME, "holder": "R K Traders"})["outcome"] == "PERSON"
    assert proof(OTHER, read=OTHER)["outcome"] == "HOLD"  # a passbook for the changed account does not lift the hold
    assert proof(SAME, s=None)["need"] == ["account"]
    a = '{"account_number": "290643157281", "ifsc": "SYNB0004208", "account_holder": "x"}'
    assert payable.bank([a, a[:-1] + ', "cif": "290643157281"}'])["state"] == "doubt"  # the customer number taken for the account
    assert payable.bank([a.replace("2906431", "XXXXXXX")] * 2)["state"] == "doubt"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from fastapi.testclient import TestClient

    mp = pytest.MonkeyPatch()
    for k, v in {"SUITE_DATA": str(tmp_path_factory.mktemp("pay")), "SUITE_MODE": "demo", "SUITE_TODAY": "2026-12-18", "SUITE_TOKEN": ""}.items():
        mp.setenv(k, v)
    from suite import bank_client, common
    for m in ("suite.modules.bank", "suite.modules.payments"):  # another test file may have opened them with its own data
        if m in sys.modules:
            importlib.reload(sys.modules[m])
    from suite.modules import bank, payments

    counter = TestClient(bank.app)  # the sandbox bank, reached through the same client as in the application
    mp.setattr(bank_client.httpx, "Client", lambda **_: counter)

    looks = {"now": SAME}

    def look(_, prompt, __):
        x = looks["now"]
        return json.dumps({"account_holder": x["holder"], "account_number": x["account"], "ifsc": x["ifsc"]})

    def no_words():
        def ask(*_):
            raise common.NotInDemo
        return ask

    mp.setattr(payments, "patram", lambda: look)
    mp.setattr(payments, "patram_text", no_words)
    with TestClient(payments.app) as c:
        c.bank = bank
        yield c, looks
    mp.undo()


def send(client, looks, read, **bill):
    from PIL import Image

    looks["now"] = read
    b = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(b, "JPEG")
    r = client.post("/v1/records", files={"files": ("b.jpg", b.getvalue())}, data={"bill": json.dumps({**BILL, **bill})})
    assert r.status_code == 202, r.text
    return ready(client, r.json()["id"])


def ready(client, i):
    for _ in range(200):
        r = client.get(f"/v1/records/{i}").json()
        if r["state"] not in ("queued", "running", "new", "paying"):
            return r
        time.sleep(0.05)
    raise AssertionError(r)


def test_from_the_books_to_the_bank_reference(client):
    c, looks = client
    post = lambda i, what, **b: c.post(f"/v1/records/{i}/{what}", json=b)  # noqa: E731
    r = send(c, looks, SAME)
    i, twin = r["id"], send(c, looks, SAME)["id"]
    assert r["result"]["outcome"] == "READY"
    assert c.get(f"/v1/records/{i}/instruction.csv").status_code == 409 and post(i, "paid", note="UTR123").status_code == 409
    assert post(i, "approve").json()["state"] == "approved"
    assert post(twin, "approve", note="please").status_code == 409  # both were open; the second is refused at the last moment
    row = list(csv.reader(io.StringIO(c.get(f"/v1/records/{i}/instruction.csv").text.lstrip("\ufeff"))))
    assert dict(zip(*row))["amount"] == "312807.62" and dict(zip(*row))["account_number"] == SAVED["account"]
    assert post(i, "paid", note="").status_code == 422 and post(i, "paid", note="UTR123").json()["state"] == "paid"
    assert post(i, "reject", note="too late").status_code == 409


def test_another_account_must_be_confirmed_by_a_person(client):
    c, looks = client
    i = send(c, looks, OTHER, invoice_number="SYN/26-27/2991")["id"]
    assert c.post(f"/v1/records/{i}/approve", json={"note": "it is fine"}).status_code == 409
    a = {"holder": "Konkan Supplies", "account": SAVED["account"], "ifsc": "SYNB0004208", "size": "small", "how": "called them"}
    assert c.post(f"/v1/records/{i}/account", json={**a, "account": "12"}).status_code == 422 and c.post(f"/v1/records/{i}/account", json={**a, "how": ""}).status_code == 422
    c.post(f"/v1/records/{i}/account", json=a)
    r = ready(c, i)
    assert r["result"]["outcome"] == "READY" and r["bank"]["read"]["account"] == OTHER["account"]  # what the bill said stays on record
    assert c.post(f"/v1/records/{i}/approve", json={}).json()["instruction"]["account_number"] == SAVED["account"]


def test_the_first_account_of_a_supplier_that_is_not_the_one_on_the_bill_is_held(client):
    """An invoice that asks for another account than the one the supplier gave on the telephone: seen before the payment, not after it."""
    c, looks = client
    new = {**BILL, "supplier_gstin": "27ZZZFX4208G6Z3", "supplier_name": "Yamuna Lighting", "invoice_number": "Y1"}
    i = send(c, looks, {**OTHER, "holder": "Yamuna Lighting"}, **new)["id"]
    a = {"holder": "Yamuna Lighting", "account": "8736224296", "ifsc": "SYNB0002951", "how": "called them"}
    c.post(f"/v1/records/{i}/account", json=a)
    r = ready(c, i)
    assert r["result"]["outcome"] == "HOLD" and OTHER["account"][-4:] in r["result"]["why"][0] and "4296" in r["result"]["why"][0]
    assert c.post(f"/v1/records/{i}/approve", json={"note": "it is fine", "pay": True}).status_code == 409
    c.post(f"/v1/records/{i}/account", json={**a, "how": "called them again, the bill is wrong"})
    assert ready(c, i)["result"]["outcome"] == "READY" and c.post(f"/v1/records/{i}/approve", json={}).json()["instruction"]["account_number"] == "8736224296"


def test_a_missing_step_needs_a_reason_and_wrong_input_is_refused(client):
    c, looks = client
    i = send(c, looks, SAME, invoice_number="7", steps={"books": "ok"})["id"]
    assert c.post(f"/v1/records/{i}/approve", json={}).status_code == 422 and c.post(f"/v1/records/{i}/approve", json={"note": "small order, seen by me"}).status_code == 200
    assert c.post("/v1/records", files={"files": ("b.jpg", b"x")}, data={"bill": "{}"}).status_code == 422
    assert c.post("/v1/records", files={"files": ("b.jpg", b"x")}, data={"bill": json.dumps({**BILL, "accepted_on": "2027-01-01"})}).status_code == 422


def orders(c, i):
    return [dict(r) for r in c.bank.db.execute("SELECT * FROM transfers WHERE request_id LIKE ? ORDER BY n", (f"g2b-%-{i}-%",))]


def test_pay_goes_through_the_sandbox_bank(client):
    c, looks = client
    i = send(c, looks, SAME, invoice_number="P1")["id"]
    assert c.post(f"/v1/records/{i}/approve", json={"pay": True}).json()["state"] == "paying"
    assert c.post(f"/v1/records/{i}/pay").status_code == 409 and c.post(f"/v1/records/{i}/paid", json={"note": "UTR1"}).status_code == 409
    assert c.post(f"/v1/records/{i}/reject", json={"note": "stop"}).status_code == 409
    r = ready(c, i)
    o = orders(c, i)
    assert r["state"] == "paid" and r["reference"] == o[0]["utr"] and len(o) == 1 and o[0]["paise"] == 31280762 and o[0]["account"] == SAVED["account"]


def test_a_lost_answer_does_not_pay_twice(client):
    from suite import bank_client

    c, looks = client
    order = {"pay_to": "Konkan Supplies", "account_number": SAVED["account"], "ifsc": SAVED["ifsc"], "amount": "10.00", "invoice_number": "X"}
    b = bank_client.Bank()
    one = b.send("g2b-test-777-1", order)
    assert b.send("g2b-test-777-1", order)["id"] == one["id"] and len(orders(c, 777)) == 1


def test_only_sandboxes(monkeypatch):
    from suite import bank_client

    for url in ("https://api.airwallex.com", "https://api.sandbox.airwallex.com.evil.test", "http://10.0.0.5"):
        monkeypatch.setenv("BANK_URL", url)
        with pytest.raises(ValueError):
            bank_client.Bank()


def test_a_returned_payment(client):
    c, looks = client
    new = {**BILL, "supplier_gstin": "27ZZZFX4208G6Z1", "supplier_name": "Lotus Electricals", "invoice_number": "R1"}
    i = send(c, looks, NONE, **new)["id"]
    a = {"holder": "Lotus Electricals", "account": "7700110000", "ifsc": "SYNB0004208", "how": "called them"}
    c.post(f"/v1/records/{i}/account", json=a)
    assert ready(c, i)["result"]["outcome"] == "READY"
    c.post(f"/v1/records/{i}/approve", json={"pay": True})
    r = ready(c, i)
    assert r["state"] == "returned" and "does not exist" in r["transfer"]["why"] and not r["supplier"]["first_paid"]
    c.post(f"/v1/records/{i}/account", json={**a, "account": "7700110001"})
    assert ready(c, i)["state"] == "ready"
    c.post(f"/v1/records/{i}/approve", json={"pay": True})
    r = ready(c, i)
    assert r["state"] == "paid" and r["supplier"]["first_paid"] and [o["status"] for o in orders(c, i)] == ["FAILED", "PAID"]


def test_automatic_payment(client):
    c, looks = client
    assert c.get("/v1/auto").json()["on"] is False
    new = {"supplier_gstin": "27ZZZFX4208G6Z2", "supplier_name": "Tapti Fasteners"}
    me = {**SAME, "holder": "Tapti Fasteners", "account": "5512340987"}
    c.post("/v1/auto", json={"on": True, "limit": 400000, "day_limit": 700000})
    i = send(c, looks, me, invoice_number="A1", **new)["id"]
    c.post(f"/v1/records/{i}/account", json={"holder": "Tapti Fasteners", "account": "5512340987", "ifsc": "SYNB0004208", "size": "small", "how": "called them"})
    r = ready(c, i)
    assert r["state"] == "ready" and any("new" in x for x in r["result"]["not_automatic"])  # the first payment waits for a person
    c.post(f"/v1/records/{i}/approve", json={"pay": True})
    assert ready(c, i)["state"] == "paid"
    r = send(c, looks, me, invoice_number="A2", **new)
    assert r["state"] == "paid" and r["auto"] == 1 and len(orders(c, r["id"])) == 1
    assert send(c, looks, me, invoice_number="A2", **new)["result"]["outcome"] == "HOLD"  # the same invoice again
    assert send(c, looks, {**me, "account": "5512340988"}, invoice_number="A3", **new)["state"] == "ready"  # another account
    assert send(c, looks, me, invoice_number="A4", **new, grand_total=399000.5)["state"] == "ready"  # the limit of the day
    c.post("/v1/auto", json={"on": False, "limit": 400000, "day_limit": 700000})
    assert send(c, looks, me, invoice_number="A5", **new, grand_total=10)["state"] == "ready"


def test_a_photo_of_the_passbook(client):
    from PIL import Image

    c, looks = client
    i = send(c, looks, OTHER, invoice_number="Q1")["id"]
    b = io.BytesIO()
    Image.new("RGB", (60, 40), "white").save(b, "JPEG")
    looks["now"] = {**OTHER, "holder": "R K Traders"}
    assert c.get(f"/v1/records/{i}/pages/2").status_code == 404
    assert c.post(f"/v1/records/{i}/proof", files={"files": ("p.jpg", b.getvalue())}).status_code == 200
    r = ready(c, i)
    assert r["result"]["outcome"] == "HOLD" and "same account as the bill and another account than the saved one" in r["result"]["proof"]
    assert any("R K Traders" in x for x in r["result"]["why"]) and r["pages"] == 2 and c.get(f"/v1/records/{i}/pages/2").status_code == 200


def test_keys_of_a_sandbox_come_from_this_installation(tmp_path, monkeypatch):
    from suite import bank_client

    monkeypatch.setenv("G2B_KEYS", str(tmp_path))
    monkeypatch.setenv("SUITE_DATA", str(tmp_path))
    assert bank_client.ways() == ["local"]
    for k, v in (("CLIENT_ID", "one"), ("API_KEY", "two\n"), ("BASE_URL", "https://api-demo.airwallex.com")):
        (tmp_path / f"AIRWALLEX_{k}").write_text(v, encoding="utf-8")
    assert (bank_client.secret("AIRWALLEX_CLIENT_ID"), bank_client.secret("AIRWALLEX_API_KEY")) == ("one", "two")
    assert bank_client.Bank(way="airwallex").base == "https://api-demo.airwallex.com"
    bank_client.save("three", "", "")
    assert bank_client.ways() == ["local"]  # never the key of another account
    bank_client.saved().unlink()
    (tmp_path / "AIRWALLEX_BASE_URL").write_text("https://api.airwallex.com", encoding="utf-8")
    with pytest.raises(ValueError):
        bank_client.Bank(way="airwallex")  # the live system
    assert bank_client.branch("SYNB0004208") == "SYNB0004208"
    monkeypatch.setattr(bank_client, "WHICH", "airwallex")
    assert bank_client.branch("SYNB0004208") == bank_client.REAL_BRANCH and bank_client.branch("ZZGB0123456") == "ZZGB0123456"


def test_the_answers_of_the_bank_are_kept(client):
    c, looks = client
    i = send(c, looks, SAME, invoice_number="LOG1")["id"]
    c.post(f"/v1/records/{i}/approve", json={"pay": True, "bank": "local"})
    r, log = ready(c, i), c.get(f"/v1/records/{i}/bank-log").json()
    assert r["transfer"]["way"] == "local" and [x["status"] for x in log if x["status"]][-1] == "PAID"
    assert any(x["call"].startswith("POST /api/v1/transfers/create") and x["http"] == 201 for x in log) and all("token" not in json.dumps(x) for x in log)


def test_a_bank_without_keys_cannot_be_chosen(client):
    c, looks = client
    i = send(c, looks, SAME, invoice_number="LOG2")["id"]
    assert list(ready(c, i)["banks"]) == ["local"]
    assert c.post(f"/v1/records/{i}/approve", json={"pay": True, "bank": "airwallex"}).status_code in (409, 422) and ready(c, i)["state"] == "ready"
    assert c.post("/v1/auto", json={"on": True, "bank": "airwallex", "limit": 1000, "day_limit": 1000}).status_code in (409, 422)


def test_the_private_part_of_an_answer_is_left_out(monkeypatch):
    import httpx

    from suite import bank_client

    monkeypatch.setenv("BANK_URL", "http://127.0.0.1:8108")
    kept = []
    answers = lambda q: httpx.Response(200, json={"token": "t"} if "login" in str(q.url) else {"id": "1", "payer": {"name": "x"}, "payer_id": "y"}, headers={"x-awx-trace-id": "abc"})  # noqa: E731

    class Net:
        post = staticmethod(lambda url, **kw: answers(httpx.Request("POST", url)))
        request = staticmethod(lambda method, url, **kw: answers(httpx.Request(method, url)))

    b = bank_client.Bank(Net(), "local")
    b.record = lambda *a: kept.append(a)
    b.look("1")
    assert kept == [("GET /api/v1/transfers/1", 200, "abc", {"id": "1"})]


def test_a_payment_that_failed_can_be_refused_and_one_purchase_is_paid_once(client):
    c, looks = client
    i = send(c, looks, SAME, invoice_number="F1")["id"]
    payments = __import__("sys").modules["suite.modules.payments"]
    payments.run("UPDATE payments SET state='failed' WHERE id=?", (i,))
    assert c.post(f"/v1/records/{i}/reject", json={"note": "not needed"}).json()["state"] == "rejected"
    from PIL import Image

    Image.new("RGB", (40, 60), "white").save(b := io.BytesIO(), "JPEG")
    one = lambda n: c.post("/v1/records", files={"files": ("b.jpg", b.getvalue())}, data={"bill": json.dumps({**BILL, "invoice_number": n}), "txn": "TX-000077"})  # noqa: E731
    assert one("T1").status_code == 202 and one("T2").status_code == 409


def test_a_hold_without_an_account_in_its_reason_has_its_sentence():
    from suite import payable
    d = {"outcome": "HOLD", "why": ["Invoice 7 of this supplier was already approved for payment on 1 December 2026."], "need": ["account"], "due": None, "account": None}
    assert "already approved" in " ".join(payable.facts(BILL, d)[0])


def test_the_standing_approval_does_not_reach_back(client):
    c, looks = client
    a = {"on": True, "limit": 1e7, "day_limit": 1e8, "bank": "local"}
    first = c.post("/v1/auto", json=a).json()
    assert first["from"] and c.post("/v1/auto", json={**a, "limit": 2e7}).json()["from"] == first["from"]  # another limit does not begin it anew
    c.post("/v1/auto", json={**a, "on": False})


def test_the_same_bill_with_an_ending_is_asked_about():
    """A-17 and A-17/1 with the same day and amount: a person compares the two pictures. Another day, amount or number raises no question."""
    old = {**BILL, "invoice_number": "A-17", "approved": "2026-12-12", "payment": "PY-1"}
    for n in ("A-17/1", "A-17-A", "a-17 (2)"):
        assert go({"invoice_number": n}, paid=[old])["outcome"] == "PERSON", n
    assert go({"invoice_number": "A-171"}, paid=[old])["outcome"] == go({"invoice_number": "A-18"}, paid=[old])["outcome"] == "READY"
    assert go({"invoice_number": "A-17/1", "grand_total": 5000.0}, paid=[old])["outcome"] == "READY"

"""The same papers a second time, a bill without a GSTIN that is there already, and two people for a new account. No model is needed."""
import json
from datetime import date

from test_payable import BILL, NONE, OTHER, SAME, SAVED, TODAY, client, ready, send  # noqa: F401
from test_trips import fresh

from suite import payable


def values(trucks, bill="563708413502", invoice="SYN/26-27/5401", vehicle="MH23DK3135"):
    """All looks at three papers that agree."""
    e1 = {"document_title": "TAX INVOICE", "invoice_number": invoice, "invoice_date": "2026-12-13", "seller_gstin": "27ZZZFX4208G6ZD", "buyer_gstin": "24ZZZFJ9904E4ZQ", "packages": "29", "grand_total": "83839.00"}
    e2 = {"document_title": "E-WAY BILL", "bill_number": bill, "generated_date": "2026-12-14", "valid_until": "2026-12-18", "distance_km": "640", "invoice_number": invoice, "invoice_date": "2026-12-13", "seller_gstin": e1["seller_gstin"],
          "buyer_gstin": e1["buyer_gstin"], "invoice_value": "83839.00", "vehicle_number": vehicle}
    e3 = {"document_title": "LORRY RECEIPT", "receipt_number": "LR-98137", "dispatch_date": "2026-12-15", "vehicle_number": vehicle, "invoice_number": invoice, "bill_number": bill, "packages": "29"}
    page = {"1": e1, "2": e2, "3": e3}
    return {f"{b['id']}.{f['key']}": trucks.engine.clean(page[b["pages"]["list"]].get(f["key"], False if f["key"] == "altered" else None), f["kind"]) for b in trucks.BLOCKS for f in b["fields"]}


def test_one_e_way_bill_lets_one_truck_through(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    t = fresh(monkeypatch, tmp_path, "suite.modules.trucks")
    monkeypatch.setattr(t, "patram_text", lambda: (_ for _ in ()).throw(t.NotInDemo()))
    db = t.db

    def put(**k) -> int:
        i = db.add("papers.pdf", [], "2026-12-16")
        got = t.used(i, t.judge(values(t, **k), None, date(2026, 12, 16)))
        db.run("UPDATE records SET state='ready', outcome=?, result=? WHERE id=?", (got["outcome"], json.dumps(got, default=str), i))
        return i

    one = lambda i: db.one(i)  # noqa: E731
    first, again = put(), put()
    assert one(first)["outcome"] == "GO", one(first)["result"]["why"]
    assert one(again)["outcome"] == "PERSON" and "used before: e-way bill 563708413502" in one(again)["result"]["why"][0] and f"check {first}" in one(again)["result"]["note"]["text"]
    assert one(put(bill="563708413599", invoice="SYN/26-27/5402"))["outcome"] == "GO"  # another purchase of the same supplier
    other = put(bill="563708413777")  # the same invoice under a new e-way bill
    assert one(other)["outcome"] == "PERSON" and "invoice SYN/26-27/5401" in one(other)["result"]["why"][0]
    assert t.used(again, one(again)["result"])["why"] == one(again)["result"]["why"]  # said once

    c = TestClient(t.app)
    a, b = put(bill="111122223333", invoice="N1"), put(bill="444455556666", invoice="N2")
    db.run("UPDATE records SET outcome='HOLD' WHERE id IN (?,?)", (a, b))
    x = one(a)["result"]
    db.run("UPDATE records SET result=? WHERE id=?", (json.dumps(x), b))  # two open records with the same papers
    say = lambda i, d="GO": c.post(f"/v1/records/{i}/decision", json={"decision": d, "note": "the carrier explained it"})  # noqa: E731
    assert say(a).status_code == 200
    no = say(b)  # let through since this page was opened: the person sees it first
    assert no.status_code == 409 and "used before" in no.text and any("used before" in w for w in one(b)["result"]["why"]) and not one(b)["decision"]
    assert say(b).status_code == 200  # and may still decide, with a reason


def test_papers_that_were_held_may_come_again(monkeypatch, tmp_path):
    t = fresh(monkeypatch, tmp_path, "suite.modules.trucks")
    monkeypatch.setattr(t, "patram_text", lambda: (_ for _ in ()).throw(t.NotInDemo()))
    i = t.db.add("papers.pdf", [], "2026-12-16")
    got = t.judge(values(t), None, date(2026, 12, 16))
    t.db.run("UPDATE records SET state='ready', outcome='HOLD', result=? WHERE id=?", (json.dumps(got, default=str), i))
    assert t.used(i + 1, got)["outcome"] == "GO"  # corrected papers after a hold are no second use
    t.db.run("UPDATE records SET outcome='GO', decision='HOLD' WHERE id=?", (i,))
    assert t.used(i + 1, got)["outcome"] == "GO"  # a person sent the first truck away


def test_a_bill_without_gstin_that_is_here_already(client):  # noqa: F811
    c, looks = client
    shop = {"supplier_gstin": None, "supplier_name": "Ram Kirana Store", "invoice_number": "K-12", "grand_total": 4200.0}
    first = send(c, looks, NONE, **shop)
    assert not any("already" in w for w in first["result"]["why"])
    assert any(f"payment {first['id']}" in w and "same number" in w for w in send(c, looks, NONE, **{**shop, "supplier_name": "RAM KIRANA STORE", "grand_total": 4300.0})["result"]["why"])
    assert any("same day and amount" in w for w in send(c, looks, NONE, **{**shop, "invoice_number": None})["result"]["why"])
    assert not any("already" in w for w in send(c, looks, NONE, **{**shop, "supplier_name": "Another Store"})["result"]["why"])
    assert payable.decide(BILL, SAME, SAVED, [], TODAY)["outcome"] == "READY"


def test_two_people_for_a_new_account(client):  # noqa: F811
    c, looks = client
    rule = {"on": False, "bank": "local", "limit": 1000, "day_limit": 1000}
    a = {"holder": "New Mills", "account": "880100553190467", "ifsc": "SYNB0007731", "size": "small", "how": "called them"}
    post = lambda i, what, by, body: c.post(f"/v1/records/{i}/{what}", json=body, headers={"x-by": by})  # noqa: E731

    def bill(gstin: str) -> int:
        i = send(c, looks, OTHER, supplier_name="New Mills", supplier_gstin=gstin, invoice_number="N-1")["id"]
        assert post(i, "account", "asha%40x", a).status_code == 200
        ready(c, i)
        return i

    assert c.post("/v1/auto", json={**rule, "two": True}).json()["two"] and c.post("/v1/auto", json=rule).json()["two"]  # a page that does not know the rule leaves it as it is
    i = bill("08ZZZCE2032M1Z0")
    no = post(i, "approve", "asha%40x", {"note": "it is right"})
    assert no.status_code == 409 and "Another person" in no.text
    assert post(i, "approve", "ravi%40x", {"note": "it is right"}).json()["state"] == "approved"
    assert post(i, "pay", "asha%40x", {"bank": "local"}).status_code == 409 and post(i, "paid", "asha%40x", {"note": "UTR1234"}).status_code == 409
    c.post("/v1/auto", json={**rule, "two": False})
    assert post(bill("29ZZZCE2032M1ZX"), "approve", "asha%40x", {"note": "it is right"}).status_code == 200

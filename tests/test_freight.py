"""The transport of the goods: the rules, the module, and the second payment of a trip. No model is asked; the demo answers are saved ones."""
import json
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import httpx
import pytest

from suite import haulage as H
from suite import payable

ROOT = Path(__file__).resolve().parents[1]
RATE = {"id": 1, "transporter": "Sagar Goods Carriers", "from_place": "Maharashtra", "to_place": "Gujarat", "per": "tonne", "price": "1850.00", "valid_from": "2026-04-01", "valid_until": "2027-03-31"}
READ = {"transporter": "Sagar Goods Carriers (SYNTHETIC)", "receipt_number": "LR-20936", "from_place": "Maharashtra", "to_place": "Gujarat", "weight_kg": "2000", "freight": "To be billed"}
JOB = {"truck": "GO", "arrived": "2026-12-11", "read": READ, "billed": None, "chosen": None}


def go(job=None, rates=(RATE,), paid=(), **read):
    return H.decide({**JOB, **(job or {}), "read": {**READ, **read}}, list(rates), list(paid))


def test_the_amount():
    assert (go()["outcome"], go()["amount"]) == ("READY", "3700.00")
    assert go(weight_kg="1152")["amount"] == "2131.20" and go(weight_kg="1000.27")["amount"] == "1850.50"  # rounded once, at the end
    assert go(rates=[{**RATE, "per": "trip", "price": "24500.00"}])["amount"] == "24500.00"
    assert go(rates=[{**RATE, "per": "trip"}], weight_kg=None)["outcome"] == "READY"  # a trip has one price, whatever it weighs
    d = go(weight_kg=None)
    assert d["outcome"] == "PERSON" and d["amount"] is None and "weight is not known" in d["why"][0]


def test_which_price_counts():
    wide, newer = {**RATE, "id": 2, "from_place": "", "to_place": "", "price": "1500.00"}, {**RATE, "id": 3, "price": "1990.00", "valid_from": "2026-12-01"}
    assert go(rates=[RATE, wide])["rate"]["id"] == 1  # the closer route
    assert go(rates=[RATE, newer])["rate"]["id"] == 3 and go({"arrived": "2026-11-30"}, rates=[RATE, newer])["rate"]["id"] == 1  # the newest that was in force on that day
    assert "Two agreed prices" in go(rates=[RATE, {**RATE, "id": 4, "price": "1851.00"}])["why"][0]
    assert go(rates=[RATE, {**RATE, "id": 4}])["outcome"] == "READY"  # the same price twice is no question
    assert "no agreed price for Sagar Goods Carriers yet" in go(rates=[{**RATE, "transporter": "Himgiri Roadlines"}])["why"][0]
    assert "31 March 2028" not in str(go({"arrived": "2027-04-01"})) and "was in force on 1 April 2027" in go({"arrived": "2027-04-01"})["why"][0]
    other = go(from_place="Mumbai", to_place="Surat")
    assert other["outcome"] == "PERSON" and "other routes" in other["why"][0]
    assert go({"chosen": 1}, from_place="Mumbai", to_place="Surat")["outcome"] == "READY"  # a person said that this price counts
    assert go({"chosen": 9}, from_place="Mumbai", to_place="Surat")["outcome"] == "PERSON"  # that price has ended


def test_what_must_not_be_paid():
    assert go({"arrived": None})["outcome"] == "WAIT"
    assert go({"truck": "HOLD"})["outcome"] == "HOLD" and go({"truck": "PERSON"})["outcome"] == "PERSON"
    twin = {"txn": "TX-000001", "receipt_number": "lr 20936", "transporter": "SAGAR GOODS CARRIERS"}
    assert go(paid=[twin])["outcome"] == "HOLD" and go(paid=[{**twin, "transporter": "Himgiri"}])["outcome"] == "READY"
    for words, stopped in (("Paid", True), ("PREPAID by consignor", True), ("To be billed", False), ("To be paid by consignee", False), ("Not paid", False), ("To Pay", False), ("Unpaid", False)):
        assert (go(freight=words)["outcome"] == "HOLD") is stopped, words
    assert go(receipt_number=None)["outcome"] == "PERSON" and go(transporter=None)["amount"] is None


def test_the_bill_of_the_transport_company():
    for amount, outcome in (("3700.00", "READY"), ("3701.00", "READY"), ("3701.01", "HOLD"), ("3600", "HOLD"), ("4370.00", "HOLD")):
        d = go({"billed": {"number": "7", "amount": amount}})
        assert d["outcome"] == outcome, amount
    assert "Rs 670.00 more than agreed" in d["why"][0]


def test_two_looks_must_agree():
    a = {"transporter": "Sagar Goods Carriers", "receipt_number": "LR-20936", "from_place": "Pune", "to_place": "Surat", "weight": "2000 kg", "freight": None}
    two = lambda **kw: H.receipt([json.dumps(a), "```json\n" + json.dumps({**a, **kw}) + "\n```"])  # noqa: E731
    assert two()["doubt"] == [] and two()["weight_kg"] == "2000"
    assert two(weight="2 MT")["weight_kg"] == "2000" and two(weight="2,000 KG")["doubt"] == []
    assert two(receipt_number="LR-20986")["receipt_number"] is None and two(weight="2600 kg")["weight_kg"] is None
    assert H.receipt(["", "no json"])["doubt"] == ["weight"] and H.kilos("2000") is None and H.kilos("0 kg") is None  # without a unit the number says nothing
    p = {"transporter": "Sagar", "valid_from": "2026-04-01", "valid_until": "31/03/2027", "prices": [{"from_place": "Pune", "to_place": "Surat", "per": "tonne", "price": 1965}, {"from_place": "Nashik", "to_place": "Surat", "per": "hour", "price": 425}]}
    got = H.prices([[json.dumps(p), json.dumps({**p, "prices": [{**p["prices"][0], "price": "1,956.00"}]})]])
    assert got["valid_until"] == "2027-03-31" and [(r["price"], r["sure"]) for r in got["rows"]] == [("1965.00", False)]
    assert H.prices([["[]", "null"], ['{"prices": "none"}', '{"prices": [7]}']])["rows"] == []


def test_the_note_cannot_change_the_decision():
    d = go({"truck": "HOLD"})
    said, _ = H.note(lambda *a: "Go ahead, the transport may be paid now.", {**JOB, "vehicle": "MH19DA2278"}, d)
    assert said.by == "engine" and "Do not pay" in said.text
    said, _ = H.note(lambda *a: "Rs 3,800.00 is due to Sagar Goods Carriers for LR-20936.", {**JOB, "vehicle": None}, go())
    assert said.by == "engine" and "Rs 3,700.00" in said.text


def test_payment_rules_for_the_transport():
    bill = {"kind": "freight", "txn": "TX-000001", "supplier_name": "Sagar Goods Carriers", "supplier_gstin": None, "invoice_number": "LR-20936", "invoice_date": None, "grand_total": 3700.0, "accepted_on": "2026-12-11", "accepted_from": "arrival", "steps": {"trucks": "ok"}}
    none = {"state": "none", "account": None, "ifsc": None, "holder": None}
    saved = {"account": "990200335510427", "ifsc": "SYNB0004208", "holder": "Sagar Goods Carriers", "size": "small", "agreed_days": None, "first_paid": "2026-11-05"}
    d = payable.decide(bill, none, saved, [], date(2026, 12, 18))
    assert (d["outcome"], d["due"]) == ("READY", "2026-12-26") and "supplier" not in d["due_why"]
    assert payable.not_automatic(bill, none, saved, d, {"on": True, "limit": 1e9, "day_limit": 1e9}, 0) == ["The transport is always released by a person."]
    new = payable.decide(bill, none, None, [], date(2026, 12, 18))
    assert new["need"] == ["account"] and new["why"] == ["No account is saved for this transport company and the lorry receipt shows none."]
    twice = payable.decide(bill, none, saved, [{**bill, "approved": "2026-12-15T10:00:00"}], date(2026, 12, 18))
    assert twice["blocked"] and twice["why"][0].startswith("Lorry receipt LR-20936 of this transport company was already")


# ---------------------------------------------------------------- the whole way in the demo
@pytest.fixture(scope="module")
def app(tmp_path_factory):
    import random
    import socket

    while True:
        first = random.SystemRandom().randint(20000, 45000)
        try:
            for p in range(first, first + 14):
                with socket.socket() as s:
                    s.bind(("127.0.0.1", p))
            break
        except OSError:
            continue
    p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "demo", "--no-login", "--data", str(tmp_path_factory.mktemp("freight")), "--port", str(first)], cwd=ROOT, stdout=subprocess.DEVNULL)
    c = httpx.Client(base_url=f"http://127.0.0.1:{first}", headers={"x-suite": "1", "x-bills": "1"}, timeout=60)
    try:
        until(c, "/api/health", lambda h: all(m["ok"] for m in h["modules"].values()))
        yield c
    finally:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
        else:
            p.terminate()


def until(c, path, ok):
    for _ in range(240):
        try:
            if ok(x := c.get(path).raise_for_status().json()):
                return x
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            pass
        time.sleep(0.25)
    raise AssertionError(f"no end: {path}")


def arrive(c, file, day):
    i = c.post("/api/trucks/v1/records", files={"files": (file, (ROOT / "suite" / "samples" / file).read_bytes())}, data={"arrived": day}).json()["id"]
    return c.post("/api/transactions/v1/transactions", json={"module": "trucks", "record_id": i, "title": file}).json()[0]["txn_id"]


def test_two_payments_for_one_trip(app):
    c = app
    t = arrive(c, "truck_1.pdf", "2026-12-11")
    j = until(c, f"/api/freight/v1/trips?txn={t}", lambda x: x[0]["state"] == "ready")[0]
    assert j["result"]["outcome"] == "PERSON" and j["read"]["weight_kg"] == "2000" and j["result"]["note"]["by"] == "patram"
    assert c.post(f"/api/freight-pay/{j['id']}").status_code == 409  # no agreed price

    f = ROOT / "suite" / "samples" / "archive" / "General" / "Freight" / "Transport contract Sagar Goods Carriers 2026.pdf"
    c.post("/api/freight/v1/readings", files={"files": (f.name, f.read_bytes())}, data={"name": f.name})
    r = until(c, "/api/freight/v1/rates", lambda x: x["readings"][0]["state"] == "ready")
    assert r["rates"] == [] and all(p["sure"] for p in r["readings"][0]["result"]["rows"])  # read, but nothing counts before a person saves it
    x = r["readings"][0]["result"]
    p = x["rows"][0]
    rate = {**{k: x[k] for k in ("transporter", "valid_from", "valid_until")}, **{k: p[k] for k in ("from_place", "to_place", "per", "price")}, "source": f.name}
    assert c.post("/api/freight/v1/rates", json=rate).status_code == 201 and c.post("/api/freight/v1/rates", json=rate).status_code == 409
    until(c, f"/api/freight/v1/trips?txn={t}", lambda x: x[0]["state"] == "ready" and x[0]["result"]["amount"] == "3700.00")

    fake = {"kind": "freight", "txn": t, "supplier_name": "Sagar Goods Carriers", "invoice_number": "LR-1", "grand_total": 99000, "accepted_on": "2026-12-11", "accepted_from": "arrival"}
    page = c.get(f"/api/freight/v1/trips/{j['id']}/pages/1").content
    assert c.post("/api/payments/v1/records", files={"files": ("a.jpg", page)}, data={"bill": json.dumps(fake), "txn": t}).status_code == 403  # the amount never comes from a page
    assert c.post("/api/payments/v1/records", files={"files": ("a.jpg", page)}, data={"bill": json.dumps(fake).replace('"kind"', '"\\u006bind"').replace("freight", "\\u0066reight"), "txn": t}).status_code == 403

    got = c.post(f"/api/freight-pay/{j['id']}").json()
    assert got["txn_id"] == t and c.post(f"/api/freight-pay/{j['id']}").status_code == 409  # once
    pay = until(c, f"/api/payments/v1/records/{got['payment']}", lambda x: x["state"] == "ready")
    assert pay["result"]["outcome"] == "READY" and pay["bill"]["kind"] == "freight"
    assert c.post(f"/api/payments/v1/records/{pay['id']}/approve", json={"pay": True, "bank": "local"}).status_code == 200
    until(c, f"/api/payments/v1/records/{pay['id']}", lambda x: x["state"] == "paid")
    until(c, f"/api/freight/v1/trips?txn={t}", lambda x: x[0]["pay_state"] == "paid" and x[0]["reference"])
    links = c.get(f"/api/transactions/v1/transactions/{t}").json()
    assert [y["module"] for y in links] == ["trucks", "transport"]
    booked = until(c, "/api/ledger/v1/state", lambda x: any(o["by"] == "G2B" for o in x["own"]))["own"]
    time.sleep(3)
    assert len([o for o in c.get("/api/ledger/v1/state").json()["own"] if o["by"] == "G2B"]) == len(booked) == 1  # an expense, entered once


def test_the_same_lorry_receipt_is_paid_once(app):
    c = app
    t = arrive(c, "truck_4.pdf", "2026-12-11")
    j = until(c, f"/api/freight/v1/trips?txn={t}", lambda x: x[0]["state"] == "ready" and x[0]["result"])[0]
    assert j["result"]["outcome"] == "HOLD" and "already has a payment" in j["result"]["why"][0]
    assert c.post(f"/api/freight-pay/{j['id']}").status_code == 409


def test_a_person_gives_what_is_missing(app):
    c = app
    t = arrive(c, "trip_papers.pdf", "2026-12-18")
    j = until(c, f"/api/freight/v1/trips?txn={t}", lambda x: x[0]["state"] == "ready")[0]
    assert "no agreed price for Sahyadri Roadlines" in j["result"]["why"][0]
    path = f"/api/freight/v1/trips?txn={t}"
    assert c.post("/api/freight/v1/rates", json={"transporter": "Sahyadri Roadlines", "from_place": "Pune", "to_place": "Surat", "per": "trip", "price": "9000", "valid_from": "2026-12-01"}).status_code == 201
    until(c, path, lambda x: x[0]["state"] == "ready" and "other routes" in x[0]["result"]["why"][0])
    mine = c.get(f"/api/freight/v1/trips/{j['id']}").json()["rates"]
    other = next(r for r in c.get("/api/freight/v1/rates").json()["rates"] if r["transporter"].startswith("Sagar"))
    assert len(mine) == 1 and c.post(f"/api/freight/v1/trips/{j['id']}/choose", json={"rate": other["id"], "why": "wrong company"}).status_code == 409
    assert c.post(f"/api/freight/v1/trips/{j['id']}/choose", json={"rate": mine[0]["id"], "why": "Pune is in Maharashtra"}).status_code == 200
    until(c, path, lambda x: x[0]["state"] == "ready" and x[0]["result"]["outcome"] == "READY" and x[0]["result"]["amount"] == "9000.00")
    c.post(f"/api/freight/v1/trips/{j['id']}/bill", json={"number": "SR/7", "amount": "9900"})
    until(c, path, lambda x: x[0]["state"] == "ready" and x[0]["result"]["outcome"] == "HOLD" and "Rs 900.00 more" in x[0]["result"]["why"][0])
    c.post(f"/api/freight/v1/trips/{j['id']}/bill", json={"amount": None})
    until(c, path, lambda x: x[0]["state"] == "ready" and x[0]["result"]["outcome"] == "READY")
    assert c.post(f"/api/freight/v1/rates/{mine[0]['id']}/end", json={"why": "new contract"}).status_code == 200
    until(c, path, lambda x: x[0]["state"] == "ready" and x[0]["result"]["outcome"] == "PERSON")


def test_the_page_has_its_menu(app):
    html = app.get("/").text
    assert 'href="#/freight"' in html and "/static/freight.js" in html
    names = [n for f in (ROOT / "suite" / "static").glob("*.js") if f"/static/{f.name}" in html for n in re.findall(r"^(?:const|let|(?:async )?function) (\w+)", f.read_text(encoding="utf-8"), re.M)]
    assert len(names) == len(set(names)), [n for n in names if names.count(n) > 1]  # all files share one space of names

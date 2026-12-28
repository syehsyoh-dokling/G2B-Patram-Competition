"""Upload Any Document: what is read, where it goes, and what is never entered by itself. No key, no model."""
import asyncio
import importlib
import io
import json
import sys
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from suite import anything as a
from test_desk import fresh

US = {"name": "Tapti Wholesale", "gstin": "24ZZZFJ9904E4ZQ"}
KONKAN = {"id": 1, "kind": "goods", "name": "Konkan Supplies", "gstin": "27ZZZFX4208G6ZD"}
GOOD = {"name": "Konkan Supplies", "gstin": "27ZZZFX4208G6ZD"}


def picture(colour="white"):
    b = io.BytesIO()
    Image.new("RGB", (300, 200), colour).save(b, "PNG")
    return b.getvalue()


def test_where_a_paper_belongs():
    go = lambda kind, v, vendors=(), doubt=(), us=US, **k: a.plan(kind, v, list(doubt), us, list(vendors), **k)  # noqa: E731
    assert go("REGISTRATION", GOOD)["steps"] == [["vendor", "goods"], ["papers", "Registration"]]
    assert go("REGISTRATION", US)["steps"][0] == ["company"] and go("REGISTRATION", US, us={"name": "Tapti Wholesale", "gstin": ""})["steps"][0] == ["company"]
    assert go("REGISTRATION", {**US, "gstin": GOOD["gstin"]})["steps"][0] == ["vendor", "goods"]  # the same name with another number is another company
    assert "own company, or a vendor" in go("REGISTRATION", GOOD, us={})["vendor"] and go("REGISTRATION", GOOD, us={}, doubt=["seen"])["steps"][0] == ["vendor", "goods"] and go("OWN", GOOD, us={})["steps"][0] == ["company"]
    assert go("LORRY", {"name": "Satpura Movers"})["steps"] == [["vendor", "transport"]] and go("PROFILE", {"name": "Satpura Roadlines"})["steps"] == [["vendor", "transport"]]
    assert go("ORDER", GOOD)["steps"] == [["vendor", "goods"], ["order", "ORDER"]] and go("CONTRACT", {"name": "Konkan Supplies"})["steps"] == [["order", "CONTRACT"]]
    assert go("PRICES", GOOD)["steps"][1] == ["papers", "Price memos"] and go("RULE", {})["steps"] == [["archive", "General"]]
    assert not go("EWAY", {})["steps"] and not go("INVOICE", US)["steps"]
    # a person is asked
    assert "check digit" in go("INVOICE", {**GOOD, "gstin": "27ZZZFX4208G6ZE"})["ask"] and "No GSTIN" in go("INVOICE", {"name": "Konkan Supplies"})["ask"]
    assert "differ" in go("INVOICE", GOOD, doubt=["name"])["ask"] and "own company" in go("ORDER", US)["ask"] and go(None, {})["ask"]
    # a bank paper goes to its vendor only
    assert go("BANK", {"holder": "KONKAN SUPPLIES"}, [KONKAN])["steps"] == [["bank", 1]] and "R K Traders" in go("BANK", {"holder": "R K Traders"}, [KONKAN])["vendor"]
    assert go("BANK", {"holder": "R K Traders"}, [KONKAN], vendor=1)["steps"] == [["bank", 1]] and not go("BANK", {"holder": "Tapti Wholesale"}, [KONKAN])["steps"] and go("BANK", {})["ask"]


def test_a_name_that_only_looks_alike():
    """Part of a name is not the name: a person says who it is."""
    go = lambda kind, v, vendors=(), us=US, doubt=(): a.plan(kind, v, list(doubt), us, list(vendors))  # noqa: E731
    steel = {"name": "Tapti Steel Works", "gstin": GOOD["gstin"]}
    assert "own company, or a vendor" in go("REGISTRATION", steel, us={"name": "Tapti", "gstin": ""})["vendor"]
    assert go("REGISTRATION", steel, us={"name": "Tapti", "gstin": ""}, doubt=["seen"])["steps"][0] == ["vendor", "goods"]
    assert "Jai Shree" in go("BANK", {"holder": "Jai Shree Traders Pune"}, [{**KONKAN, "name": "Shree Traders"}])["vendor"]
    assert "RK" in go("BANK", {"holder": "RK"}, [{**KONKAN, "name": "Bharkhand Steel"}])["vendor"]
    assert go("BANK", {"holder": "KONKAN SUPPLIES PVT. LTD."}, [KONKAN])["steps"] == [["bank", 1]]
    assert go("PROFILE", {"name": "Freight Pack Industries", "gstin": GOOD["gstin"]})["steps"][0] == ["vendor", "goods"]
    two = [{**GOOD, "city": "Pune"}, {**GOOD, "city": "Nashik"}]
    said = iter(json.dumps(x) for x in two)
    assert a.company(lambda *_: next(said), "page", "INVOICE")[1] == ["city"]


def test_what_a_person_entered_stays():
    old = {**KONKAN, "contact": "Ravi", "phone": "", "emails": ["a@b.example"], "note": "call before noon"}
    new, more = a.filled(old, {**GOOD, "name": "KONKAN", "contact": "Somebody", "phone": "00000 12345", "email": "x@y.example", "address": "Pune"}, "goods")
    assert (new["name"], new["contact"], new["emails"], new["note"], new["phone"]) == ("Konkan Supplies", "Ravi", ["a@b.example"], "call before noon", "00000 12345") and more == ["phone"]


def test_only_what_two_looks_agree_on():
    two = [{**GOOD, "phone": "00000 11111", "email": "a@b.example"}, {"name": "KONKAN SUPPLIES (SYNTHETIC)", "gstin": "27ZZZFX4208G6ZE", "phone": "00000 11112", "email": "A@B.example"}]
    said = iter(json.dumps(x) for x in two)
    v, doubt = a.company(lambda *_: next(said), "page", "INVOICE")
    assert v == {**GOOD, "email": "a@b.example"} and doubt == ["phone"]  # the check digit chose the GSTIN, the phone is not entered
    said = iter(("ORDER", "INVOICE", "INVOICE"))
    assert a.kind_of(lambda *_: next(said), "page") == "INVOICE"
    assert a.parts(["REGISTRATION", "OTHER", "BANK", "INVOICE", "INVOICE", "ORDER", "ORDER"]) == [("REGISTRATION", [1, 2]), ("BANK", [3]), ("INVOICE", [4]), ("INVOICE", [5]), ("ORDER", [6, 7])]


@pytest.fixture
def inbox(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.inbox", SUITE_MODE="own")
    monkeypatch.setattr(m, "_generate", lambda page, prompt, n: "INVOICE" if prompt.startswith("What is this page") else json.dumps(GOOD))
    with TestClient(m.app) as c:
        yield c


def until(c, i, *states):
    for _ in range(100):
        if (p := next(p for p in c.get("/v1/anything").json()["papers"] if p["id"] == i))["state"] in states:
            return p
        time.sleep(0.05)
    raise AssertionError(p)


def test_a_paper_is_read_once_and_claimed_once(inbox):
    f = {"files": ("bill.png", picture(), "image/png")}
    i = inbox.post("/v1/anything", files=f).json()[0]["id"]
    assert until(inbox, i, "read")["values"] == GOOD
    again = inbox.post("/v1/anything", files=f).json()[0]
    assert again["id"] == i and not again["new"]
    assert inbox.post(f"/v1/anything/{i}/values", json={"kind": "INVOICE", "values": GOOD}).status_code == 409  # it waits for nobody
    assert inbox.post(f"/v1/anything/{i}/claim").status_code == 200 and inbox.post(f"/v1/anything/{i}/claim").status_code == 409
    assert inbox.post(f"/v1/anything/{i}/placed", json={"state": "ask", "why": "x"}).json()["state"] == "ask"
    assert inbox.post(f"/v1/anything/{i}/values", json={"kind": "INVOICE", "values": {**GOOD, "gstin": "27 ZZZFX4208G6ZD"}}).json()["values"] == GOOD
    assert inbox.get(f"/v1/anything/{i}/pages/1").status_code == 200 and inbox.get(f"/v1/anything/{i}/pages/2").status_code == 404
    assert inbox.post("/v1/anything", files={"files": ("x.txt", b"hello")}).status_code == 415


def test_entered_by_the_ui_server(monkeypatch, tmp_path):
    ui = fresh(monkeypatch, tmp_path, "suite.modules.ui", SUITE_MODE="own")
    import httpx

    papers = [{"id": 1, "state": "read", "kind": "BANK", "values": {"holder": "Konkan Supplies"}, "doubt": [], "vendor": None, "pages": [2], "name": "all.pdf"},
              {"id": 2, "state": "read", "kind": "INVOICE", "values": {**GOOD, "phone": "00000 12345"}, "doubt": [], "vendor": None, "pages": [1], "name": "all.pdf"},
              {"id": 3, "state": "read", "kind": "REGISTRATION", "values": {**US, "city": "Surat"}, "doubt": [], "vendor": None, "pages": [3], "name": "all.pdf"}]
    vendors, sent, placed = [], [], {}
    acc = sys.modules["suite.accounts"]
    acc.save_company(acc.Company(name="Tapti Wholesale"))

    async def ask(module, method, path, **kw):
        body = {}
        if path == "v1/anything":
            body = {"papers": papers}
        elif path == "v1/vendors" and method == "GET":
            body = {"vendors": vendors}
        elif path == "v1/vendors":
            vendors.append({**kw["json"], "id": 9})
            body = vendors[-1]
        elif path.endswith("/placed"):
            placed[int(path.split("/")[2])] = kw["json"]
        elif path == "v1/documents":
            body = [{"state": "waiting"}]
        elif method == "POST":
            sent.append(path)
        return httpx.Response(200, json=body)

    monkeypatch.setattr(ui, "ask", ask)
    asyncio.run(ui.enter_papers())
    assert [p["state"] for p in (placed[2], placed[1], placed[3])] == ["done"] * 3 and "v1/vendors/9/passbook" in sent  # the vendor first, then its cheque
    assert not any(p.endswith("/account") for p in sent)  # an account is never confirmed from a paper
    us = acc.company()
    assert us["gstin"] == US["gstin"] and us["city"] == "Surat"


def test_who_may(monkeypatch, tmp_path):
    fresh(monkeypatch, tmp_path, "suite.modules.ui", SUITE_MODE="own")
    acc = importlib.import_module("suite.accounts")
    who = {"root": False, "parts": ["goods"], "pays": True}
    assert acc.may(who, "POST", "/api/inbox/v1/anything") and not acc.may(who, "GET", "/api/inbox/v1/anything")
    monkeypatch.setenv("SUITE_MODE", "demo")
    assert not acc.may(who, "POST", "/api/inbox/v1/anything") and acc.may(who, "POST", "/api/inbox/v1/sources")
    ui = sys.modules["suite.modules.ui"]
    assert ui.INTERNAL.fullmatch("inbox/v1/anything/3/placed") and not ui.INTERNAL.fullmatch("inbox/v1/anything/3/values")

"""The account tree (root above truck company, distributor and operations), bills to customers, uploaded tables, and the one journal of the company. No network and no key."""
import io
import json
import sys
import zipfile
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_trips import fresh, jpg  # noqa: E402

from suite import selling, sheets  # noqa: E402

OWN = {"name": "Tapti Wholesale", "gstin": "24ZZZFJ9904E4ZQ"}


@pytest.fixture
def billing(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.billing", SUITE_MODE="demo", SUITE_TODAY="2026-12-18")
    with TestClient(m.app) as c:
        c.post("/company", json=OWN)
        yield c
    m.db.close()


@pytest.fixture
def ledger(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.ledger", SUITE_MODE="demo", SUITE_TODAY="2026-12-18")
    with TestClient(m.app) as c:
        yield c
    m.db.close()


@pytest.fixture
def ui(monkeypatch, tmp_path):
    def make(**env):
        return TestClient(fresh(monkeypatch, tmp_path, "suite.modules.ui", **env).app, headers={"x-suite": "1", "x-bills": "1"})
    return make


# ---------------------------------------------------------------- who may do what
def person(*parts, pays=False):
    return {"email": "p@x", "name": "P", "root": False, "parts": list(parts), "pays": pays}


def test_the_rules_of_the_tree(ui):
    ui()
    accounts = sys.modules["suite.accounts"]
    root, truck, goods, office = {**person(), "root": True}, person("transport"), person("goods"), person("office")
    for path in ("/api/people", "/api/company", "/api/model", "/api/phones", "/api/programs", "/api/made-up"):  # what is not named is for root only
        assert accounts.may(root, "POST", path) == "" and all(accounts.may(p, m, path) for p in (truck, goods, office) for m in ("GET", "POST")), path
    for path in ("/books/api/state", "/api/payments/v1/records", "/api/freight-pay/1", "/api/trucks/v1/records", "/api/library/v1/find"):
        assert not accounts.may(goods, "GET", path) and accounts.may(truck, "GET", path) and accounts.may(office, "GET", path), path
    assert all(not accounts.may(p, "POST", f"/api/{m}/v1/x") for p in (truck, goods, office) for m in ("ledger", "billing"))  # these two filter by part themselves
    for path in ("/api/inbox/v1/sources", "/api/inbox/v1/sources/2/remove", "/api/inbox/v1/rule", "/api/payments/v1/auto", "/api/passes/v1/account", "/api/library/v1/places"):
        assert accounts.may(goods, "POST", path) and not accounts.may(goods, "GET", path), path
    assert not accounts.may(goods, "POST", "/api/inbox/v1/sources/2/check")
    for what in ("approve", "pay", "paid", "account", "reject"):
        assert accounts.may(goods, "POST", f"/api/payments/v1/records/3/{what}") and not accounts.may(person("goods", pays=True), "POST", f"/api/payments/v1/records/3/{what}")
    assert accounts.may(person("transport", pays=True), "POST", "/api/payments/v1/records/3/pay")


def test_the_life_of_an_account(ui):
    c = ui(SUITE_MODE="own", SUITE_MODULES="{}")
    c.post("/api/setup", json={"company": "Our Shop", "name": "A", "email": "a@shop.example", "password": "long enough 1"})
    who = c.get("/api/front").json()["who"]
    assert who["root"] and who["pays"] and len(who["parts"]) == 3
    new = {"email": "Driver@shop.example", "name": "D", "parts": ["transport"]}
    assert c.post("/api/people", json={**new, "parts": []}).status_code == 422
    code = c.post("/api/people", json=new).json()["code"]
    assert c.post("/api/people", json={"email": "a@shop.example", "name": "A", "parts": ["goods"]}).status_code == 409  # the only root stays root
    assert c.post("/api/people/remove", json={"email": "a@shop.example"}).status_code == 409
    d = TestClient(c.app, headers={"x-suite": "1", "x-bills": "1"})
    assert d.post("/api/login", json={"email": "driver@shop.example", "password": ""}).status_code == 401  # no password before the code is used
    assert d.post("/api/join", json={"email": "driver@shop.example", "code": "0000-0000-0000", "password": "my own words 1"}).status_code == 403
    assert d.post("/api/join", json={"email": "driver@shop.example", "code": code, "password": "my own words 1"}).status_code == 200
    assert d.post("/api/join", json={"email": "driver@shop.example", "code": code, "password": "my own words 2"}).status_code == 403  # once only
    who = d.get("/api/front").json()["who"]
    assert (who["root"], who["parts"], who["pays"]) == (False, ["transport"], False)
    assert d.get("/api/people").status_code == 403 and d.post("/api/company", json={"name": "Mine now"}).status_code == 403 and d.get("/books/api/state").status_code == 403
    assert d.get("/api/ledger/v1/state").status_code == 503  # allowed; the module is only not running here
    assert d.get("/api/ledger/v1/%2e%2e/feed").status_code == 400 and d.get("/api/health/..%2fpeople").status_code == 400
    c.post("/api/people", json={**new, "parts": ["goods"]})
    assert d.get("/api/front").json()["who"]["parts"] == ["goods"]  # counts at once
    again = c.post("/api/people/code", json={"email": "driver@shop.example"}).json()["code"]
    assert d.post("/api/login", json={"email": "driver@shop.example", "password": "my own words 1"}).status_code == 200 and again != code
    c.post("/api/people/remove", json={"email": "driver@shop.example"})
    assert d.get("/api/health").status_code == 401 and [p["email"] for p in c.get("/api/people").json()["people"]] == ["a@shop.example"]
    assert code.replace("-", "").encode() not in (Path(sys.modules["suite.accounts"].data_folder("ui")) / "accounts.db").read_bytes()


def test_an_older_database_makes_root(monkeypatch, tmp_path):
    import sqlite3
    (tmp_path / "data" / "ui").mkdir(parents=True)
    with sqlite3.connect(tmp_path / "data" / "ui" / "accounts.db") as db:
        db.executescript("CREATE TABLE people (email TEXT PRIMARY KEY, name TEXT, salt BLOB, hash BLOB, created TEXT); CREATE TABLE sessions (key TEXT PRIMARY KEY, email TEXT, name TEXT, until REAL);")
        db.execute("INSERT INTO people VALUES ('old@x','Old',x'00',x'01','2026')")
    db.close()
    m = fresh(monkeypatch, tmp_path, "suite.modules.ui", SUITE_MODE="own")
    a = sys.modules["suite.accounts"]
    assert m and a.people()[0]["root"] and a.who(a.session("old@x", "Old", "*"))["root"]


def test_the_demo_as_one_part(ui):
    c = ui(SUITE_MODE="demo")
    assert c.post("/api/demo", json={"part": "office"}).status_code == 200 and c.get("/api/front").json()["who"]["parts"] == ["office"]
    assert c.get("/api/people").status_code == 403
    assert c.post("/api/demo").status_code == 200 and c.get("/api/people").status_code == 200


# ---------------------------------------------------------------- bills to customers
PRICE = {"unit": "transport", "from_place": "Maharashtra", "to_place": "Gujarat", "per": "tonne", "price": "2100", "valid_from": "2026-04-01"}
BILL = {"unit": "transport", "customer": "Konkan Supplies", "date": "2026-12-11", "from_place": "Maharashtra", "to_place": "Gujarat", "weight_kg": "2000", "receipt": "LR-20936"}


def test_which_price_and_which_tax():
    p = lambda i, **x: {"id": i, "unit": "goods", "customer": "", "item": "Steel fasteners", "from_place": "", "to_place": "", "per": "tonne", "price": "90000.00", "rate": "18", "hsn": "7318", "valid_from": "2026-04-01", "valid_until": None, **x}  # noqa: E731
    x = {"unit": "goods", "customer": "Rao Stores", "item": "steel fasteners", "from_place": "", "to_place": "", "day": "2026-12-11", "weight_kg": "1250", "pieces": None, "gstin": "", "place": "24"}
    b = selling.work_out(x, [p(1), p(2, customer="Rao Stores", price="88000.00"), p(3, customer="Other", price="1.00")], OWN)
    assert (b["price"], b["taxable"], b["tax"]["cgst"], b["tax"]["igst"], b["total"]) == (2, "110000.00", "9900.00", "0.00", "129800.00")
    assert selling.work_out({**x, "place": "27"}, [p(1)], OWN)["tax"] == {"cgst": "0.00", "sgst": "0.00", "igst": "20250.00"}
    for bad, words in (({"place": ""}, "state"), ({"weight_kg": None}, "weight"), ({"customer": "TAPTI Wholesale (Surat)"}, "own company"), ({"day": "2026-03-31"}, "in force"), ({"item": "Bolts"}, "No price fits")):
        with pytest.raises(selling.NoBill, match=words):
            selling.work_out({**x, **bad}, [p(1)], OWN)
    with pytest.raises(selling.NoBill, match="Two prices"):
        selling.work_out(x, [p(1), p(4, price="91000.00")], OWN)
    with pytest.raises(selling.NoBill, match="own GSTIN"):
        selling.work_out(x, [p(1)], {"name": "T"})
    assert selling.number("goods", "2027-03-31", 41) == "G/26-27/0042" and selling.number("transport", "2027-04-01", 0) == "T/27-28/0001"


def test_from_the_price_to_the_paid_bill(billing, ledger):
    c = billing
    assert c.post("/v1/quote", json=BILL).status_code == 422  # no price yet
    assert c.post("/v1/prices", json={"rows": [PRICE]}).json()["new"] == 1 and c.post("/v1/prices", json={"rows": [PRICE]}).status_code == 409
    q = c.post("/v1/quote", json=BILL).json()
    assert q["total"] == "4200.00" and not c.get("/v1/state").json()["bills"]
    assert c.post("/v1/bills", json={**BILL, "total": "4100"}).status_code == 409
    b = c.post("/v1/bills", json={**BILL, "total": q["total"]}).json()
    assert (b["number"], b["due"], b["state"], b["open"]) == ("T/26-27/0001", "2027-01-10", "open", "4200.00")
    assert c.post("/v1/bills", json={**BILL, "receipt": "lr 20936", "total": "4200"}).status_code == 409  # one lorry receipt, one bill
    pay = lambda **x: c.post(f"/v1/bills/{b['id']}/received", json={"date": "2026-12-15", "amount": "1200", **x})  # noqa: E731
    assert pay(amount="4200.01").status_code == 409 and pay(date="2026-12-10").status_code == 422 and pay(date="2026-12-19").status_code == 422
    assert pay().json()["state"] == "part" and c.post(f"/v1/bills/{b['id']}/cancel", json={"why": "wrong"}).status_code == 409
    done = pay(amount="3000", reference="UTR 7").json()
    assert done["state"] == "paid" and done["open"] == "0.00"

    feed = c.get("/books").json()
    for _ in range(2):  # the same state twice changes nothing
        assert ledger.post("/feed", json=feed).status_code == 200
    r = ledger.get("/v1/reports/cash?period=2026-12").json()
    assert r["parts"][0]["rows"][0]["c"] == ["Truck company", 0, 4200, 0, 4200] and all(ok for _, ok in r["checks"])
    assert ledger.get("/v1/reports/receivables?period=2026-12").json()["parts"][0]["rows"][-1]["c"][1] == 0
    c.post(f"/v1/bills/{b['id']}/received/{done['money'][1]['id']}/withdraw", json={"why": "bounced"})
    ledger.post("/feed", json=c.get("/books").json())
    assert ledger.get("/v1/reports/cash?period=2026-12").json()["parts"][1]["rows"][-1]["c"] == ["Company", 0, 1200, 3000, 0]


def test_a_cancelled_bill_leaves_the_books_but_not_the_numbers(billing, ledger):
    billing.post("/v1/prices", json={"rows": [PRICE]})
    b = billing.post("/v1/bills", json={**BILL, "total": "4200"}).json()
    ledger.post("/feed", json=billing.get("/books").json())
    assert billing.post(f"/v1/bills/{b['id']}/cancel", json={"why": "wrong customer"}).json()["state"] == "cancelled"
    ledger.post("/feed", json=billing.get("/books").json())
    assert ledger.get("/v1/state").json()["entries"] == 0
    assert billing.post("/v1/bills", json={**BILL, "total": "4200"}).json()["number"] == "T/26-27/0002"


def test_a_part_sees_only_its_own_bills(billing):
    t, g = {"x-parts": "transport"}, {"x-parts": "goods"}
    billing.post("/v1/prices", json={"rows": [PRICE]}, headers=t)
    b = billing.post("/v1/bills", json={**BILL, "total": "4200"}, headers={**t, "x-by": "Asha%20Rao"}).json()
    assert b["by"] == "Asha Rao"
    paper = billing.post("/v1/papers", data={"unit": "transport"}, files={"file": ("a.jpg", jpg(), "image/jpeg")}, headers=t)
    for r in (billing.get("/v1/bills/1", headers=g), billing.post("/v1/prices", json={"rows": [PRICE]}, headers=g), billing.post("/v1/quote", json=BILL, headers=g), billing.post("/v1/prices/1/end", json={"why": "mine"}, headers=g),
              billing.post("/v1/bills/1/received", json={"date": "2026-12-15", "amount": "1"}, headers=g), billing.post("/v1/bills/1/cancel", json={"why": "mine"}, headers=g), billing.get("/v1/papers/1", headers=g)):
        assert r.status_code == 403
    assert paper.status_code in (201, 502)
    assert billing.get("/v1/state", headers=g).json()["bills"] == [] == billing.get("/v1/state", headers=g).json()["prices"] and billing.get("/v1/state", headers={"x-parts": "office"}).json()["units"] == []


def test_a_price_table(billing):
    text = "Prices from April\n\nGoods;Customer;Price (Rs);Per;GST;HSN;Valid from;Valid until\nSteel fasteners;;90,000.00;tonne;18%;7318;01/04/2026;31/03/2027\nBolts;Rao;12.50;piece;18;7318;1 Apr 2026;\nNuts;;x;tonne;18;;01/04/2026;\nNuts;;5;trip;18;;01/04/2026;\nNuts;;5;tonne;12;;01/04/2026;soon\n"
    r = billing.post("/v1/prices/table", data={"unit": "goods"}, files={"file": ("p.csv", text.encode(), "text/csv")}).json()["rows"]
    assert [bool(x["bad"]) for x in r] == [False, False, True, True, True] and r[0]["row"] == 4
    assert r[0]["values"] | {"customer": ""} == {"unit": "goods", "customer": "", "item": "Steel fasteners", "from_place": "", "to_place": "", "hsn": "7318", "per": "tonne", "price": "90000.00", "rate": "18", "valid_from": "2026-04-01", "valid_until": "2027-03-31"}
    assert billing.post("/v1/prices", json={"rows": [x["values"] for x in r[:2]]}).json()["new"] == 2
    assert billing.post("/v1/prices/table", data={"unit": "goods"}, files={"file": ("p.csv", b"a,b\n1,2\n", "text/csv")}).status_code == 422


# ---------------------------------------------------------------- the one journal
def test_each_part_and_the_whole_company(ledger):
    say = lambda part="*", **x: ledger.post("/v1/entries", json={"date": "2026-12-10", **x}, headers={"x-parts": part})  # noqa: E731
    assert say("office", kind="opening", opening={"bank": 100000}).status_code == 201 and say("goods", kind="opening", opening={"stock": 40000, "cash": 500}).status_code == 201
    assert say("office", kind="opening", opening={"bank": 1}).status_code == 409 and say("transport", kind="opening", opening={"stock": 1}).status_code == 409
    assert say("transport", kind="expense", account="Fuel", amount=3000, way="cash").status_code == 201
    assert say("office", kind="expense", account="Rent", amount=18000, way="bank").status_code == 201
    assert say("transport", kind="expense", account="Rent", amount=5, unit="office").status_code == 403 and say("transport", kind="stock", amount=5).status_code == 422
    r = ledger.get("/v1/reports/cash?period=2026-12").json()
    assert {x["c"][0]: x["c"][1:] for x in r["parts"][0]["rows"]} == {"Truck company": [0, 0, 3000, -3000], "Distributor and warehouse": [500, 0, 0, 500], "Operations": [100000, 0, 18000, 82000], "Company": [100500, 0, 21000, 79500]}
    assert all(ok for _, ok in r["checks"]) and ledger.get("/v1/reports/balance").json()["checks"][0][1]
    b = ledger.get("/v1/reports/profit?period=2026-12").json()["parts"][0]["rows"]
    assert next(x["c"][1] for x in b if x["c"][0] == "Profit before tax") == -21000  # the opening of an office says nothing about the stock of the warehouse
    truck = {"x-parts": "transport"}
    table = ledger.get("/v1/reports/table", headers=truck).json()["parts"][0]["rows"][:-1]
    assert len(table) == 2 and {x["c"][-1] for x in table} == {"Truck company"}
    assert next(x["c"][1] for x in ledger.get("/v1/reports/profit", headers=truck).json()["parts"][0]["rows"] if x["c"][0] == "Profit before tax") == -3000  # a truck company has no stock to count
    for key in ("balance", "loan", "gstr1", "itr4"):
        assert ledger.get(f"/v1/reports/{key}", headers=truck).status_code == 403
    assert ledger.get("/v1/reports/tax/xlsx", headers=truck).status_code == 404 and ledger.post("/v1/letter", headers=truck).status_code == 403 and ledger.get("/v1/brief", headers=truck).status_code == 403
    s = ledger.get("/v1/state", headers=truck).json()
    assert list(s["units"]) == ["transport"] and len(s["own"]) == 1 and "balance" not in s["reports"]
    rent = next(x["key"] for x in ledger.get("/v1/state").json()["own"] if x["kind"] == "Expense" and x["unit"] == "office")
    assert ledger.post(f"/v1/entries/{rent}/withdraw", json={"why": "not mine"}, headers=truck).status_code == 403


BANK = """Statement of December
Date,Description,Withdrawal,Deposit,What for,Name
05/12/2026,Diesel pump 4,"2,500.00",,diesel,
06/12/2026,NEFT Rao Stores,,"1,000.00",A customer paid a bill,Rao Stores
07/12/2026,Unknown,75,,,
31/12/2026,Later,10,,Rent,
08/12/2026,Both,1,2,Rent,
,,,,,
"""


def test_a_table_of_money_in_and_out(ledger):
    office = {"x-parts": "office", "x-by": "Office%20desk"}
    up = lambda data=BANK.encode(), name="bank.csv": ledger.post("/v1/import", files={"file": (name, data)}, headers=office)  # noqa: E731
    r = up().json()
    assert [(x["row"], x["in"], x["amount"], x["what"], bool(x["bad"]), x["twin"]) for x in r["rows"]] == [(3, False, 2500, "Fuel", False, False), (4, True, 1000, "customer", False, False), (5, False, 75, "", False, False), (6, False, 10, "Rent", True, False), (7, True, 2, "", True, False)]
    assert ledger.get("/v1/state").json()["entries"] == 0  # looking enters nothing
    rows = {3: {"kind": "expense", "account": "Fuel", "date": "2026-12-05", "amount": 2500, "way": "bank"}, 4: {"kind": "customer", "date": "2026-12-06", "amount": 1000, "way": "bank", "party": "Rao Stores"}}
    many = lambda rows: ledger.post("/v1/entries/many", json={"file": r["file"], "rows": rows}, headers=office)  # noqa: E731
    assert many({**rows, 5: {"kind": "expense", "account": "Gold", "date": "2026-12-07", "amount": 75}}).status_code == 422 and ledger.get("/v1/state").json()["entries"] == 0  # all or none
    assert many(rows).json() == {"entered": 2, "before": 0} and many(rows).json() == {"entered": 0, "before": 2}
    assert [x["twin"] for x in up().json()["rows"]][:3] == [True, True, False]
    own = ledger.get("/v1/state", headers=office).json()["own"]
    assert {x["by"] for x in own} == {"Office desk"} and {x["unit"] for x in own} == {"office"}


def xlsx(sheet: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Date</t></si><si><r><t>Money</t></r><r><t> in</t></r></si></sst>')
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return b.getvalue()


def test_reading_tables():
    ok = '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row><c r="A1" t="s"><v>0</v></c><c r="C1" t="s"><v>1</v></c></row><row><c r="A2"><v>46361</v></c><c r="C2"><v>1250.5</v></c></row></sheetData></worksheet>'
    heads, rows = sheets.table("a.xlsx", xlsx(ok), {"date": ("date",), "in": ("money in",)})
    assert heads == ["date", "in"] and sheets.day(rows[0][1]["date"]) == date(2026, 12, 5) and str(sheets.amount(rows[0][1]["in"])) == "1250.50"
    for bad in (xlsx('<!DOCTYPE x [<!ENTITY a "b">]><worksheet/>'), xlsx("<worksheet"), b"PK\x03\x04 no zip", b"\xd0\xcf\x11\xe0", b"a\x00b"):
        with pytest.raises(ValueError):
            sheets.lines("a", bad)
    assert sheets.day("05/12/2026") == sheets.day("5 Dec 2026") == sheets.day("2026-12-05 10:00:00") == date(2026, 12, 5) and sheets.day("31/02/2026") is None
    assert [str(sheets.amount(x)) for x in ("₹ 1,250", "Rs. 75/-", "-5", "", "12 Dr", "1.234,50")] == ["1250.00", "75.00", "None", "None", "None", "None"]


def test_the_menu_shows_each_account_only_what_it_may_open():
    import re
    page = (ROOT / "suite" / "static" / "index.html").read_text(encoding="utf-8")
    links = re.findall(r'<a href="#/([a-z]*)"([^>]*)>', page.split('<nav id="nav"')[1].split("</nav>")[0])
    assert len(links) > 10 and all("data-for=" in more for _, more in links), "every page says for whom it is"
    assert {p for p, more in links if 'data-for="any"' in more} == {"accounts"} and {p for p, more in links if 'data-for="sells"' in more} == {"billing"} and {p for p, more in links if 'data-for="root"' in more} == {"settings", "results"}
    json.dumps(links)

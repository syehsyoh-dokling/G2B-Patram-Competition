"""The archive: filing, quick search, and invoices against agreed prices. No key and no model."""
import json
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track2"), str(ROOT)]
from suite import archive, folders, matching, quickfind  # noqa: E402
from suite.documents import Store  # noqa: E402

GST = "27ZZZFX4208G6ZD"


def filed(root, tmp, txn="TX-000001", module="trucks", record=1, name=None, invoice="SYN/1", **more):
    src = tmp / f"{module}{record}.pdf"
    src.write_bytes(f"%PDF-{module}{record}".encode())
    papers = ["Tax invoice", "E-way bill", "Lorry receipt"] if module == "trucks" else ["Tax invoice"]
    return archive.file_away(root, txn, module, record, originals=[src], papers=papers, values={"Tax invoice": {"invoice_number": invoice}}, supplier={"gstin": GST, "name": name}, invoice=invoice, day="2026-12-14", more=more)


def test_one_folder_for_each_trip_and_the_supplier_gets_its_name_later(tmp_path):
    root = tmp_path / "archive"
    a = filed(root, tmp_path)
    assert a == root / "Suppliers" / GST / "Trips" / "2026-12" / "TX-000001 SYN_1" and (a / "Papers.pdf").read_bytes() == b"%PDF-trucks1"
    b = filed(root, tmp_path, module="invoices", record=4, name="Konkan Supplies (SYNTHETIC)", date="2026-12-14", lines=[])
    assert b.parents[2].name == f"Konkan Supplies {GST}" and not a.exists()
    assert sorted(p.name for p in b.iterdir()) == ["Papers.pdf", "_g2b_invoices_4.json", "_g2b_trucks_1.json"]  # the invoice is page 1 of the papers: not kept twice
    assert filed(root, tmp_path) == b and filed(root, tmp_path, txn="TX-000010") != b
    assert {n["txn"] for n in archive.notes(root)} == {"TX-000001", "TX-000010"}


def test_corrected_papers_stand_beside_the_first_ones(tmp_path):
    root = tmp_path / "archive"
    a = filed(root, tmp_path)
    filed(root, tmp_path, record=2, invoice="SYN/1")
    filed(root, tmp_path)
    assert sorted(p.name for p in a.glob("*.pdf")) == ["Papers (record 2).pdf", "Papers.pdf"]


def test_a_name_cannot_lead_out_of_the_archive():
    assert archive.inside("../../Windows\\..\\x") == "Windows/x" and archive.inside("C:/a|b/CON") == "C/a_b/file CON"
    assert archive.inside("/") == ""


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(folders, "QUIET", 0.0)
    return Store(tmp_path / "library", tmp_path / "archive")


def pic(color) -> bytes:
    import io

    from PIL import Image

    b = io.BytesIO()
    Image.new("RGB", (40, 50), color).save(b, "PNG")
    return b.getvalue()


def test_files_that_a_person_moves_changes_or_takes_away(store):
    d = store.take("memo.png", pic("red"), "upload", folder="Suppliers/A/Price memos")
    assert d["name"] == "Suppliers/A/Price memos/memo.png"
    store.run("UPDATE documents SET state='ready' WHERE id=1")
    (store.folder / "Old papers").mkdir()
    store.file(d).replace(store.folder / "Old papers" / "memo.png")
    store.here()
    assert [(r["name"], r["state"]) for r in store.rows("SELECT * FROM documents")] == [("Old papers/memo.png", "ready")]  # not read again
    (store.folder / "Old papers" / "memo.png").write_bytes(pic("blue"))
    store.here()
    assert [r["state"] for r in store.rows("SELECT * FROM documents ORDER BY id")] == ["replaced", "waiting"]
    (store.folder / "Old papers" / "memo.png").unlink()
    store.here()
    assert [r["state"] for r in store.rows("SELECT * FROM documents ORDER BY id")] == ["replaced", "gone"]


def index(store, name, *pieces):
    d = store.take(name.rsplit("/")[-1], pic((len(name), len(pieces), len(str(pieces)) % 250)), "upload", folder=name.rpartition("/")[0])
    quickfind.put(store.run, store.rows, d["id"], list(pieces))
    return d["id"]


def test_quick_search_names_the_page(store):
    a = index(store, "Suppliers/A/Contracts/contract.png", (1, "text", "Supply contract of Konkan Supplies"), (3, "text", "Damaged packages are reported within 48 hours"))
    b = index(store, "General/fuel.png", (1, "text", "डीज़ल का नया मूल्य 95.20 रुपये"), (2, "text", "Invoice total 1,00,494.00, vehicle MH19DA2278"))
    find = lambda q, folder="": [(h["doc"], h["page"]) for h in quickfind.find(store.rows, q, folder)["hits"]]  # noqa: E731
    assert find("damaged pack") == [(a, 3)] and find("मूल्य") == [(b, 1)]
    assert find("100494") == [(b, 2)] and find("1,00,494.00") == [(b, 2)] and find("MH 19 DA 2278") == [(b, 2)]
    assert find("konkan 48 hours")[0][0] == a  # the words stand on two pages
    assert find("konkan", "General") == [] and find("konkan", "Suppliers/A") == [(a, 1)]
    got = quickfind.find(store.rows, "damagd")
    assert got["read_as"] == "damaged" and "\u0001Damaged\u0002" in got["hits"][0]["text"]
    assert find('") OR x:*') == [] and find("???") == [] and find("zzzz") == []


# ---------------------------------------------------------------- agreed prices
def term(price, since="2026-04-01", until=None, article="Steel fasteners", doc=1, **more):
    d = matching.when
    return {"article": article, "hsn": "7318", "unit": None, "price": price and str(price), "old": None, "change": None, "sure": True, "doc": doc, "page": 1, "kind": "price memo", "gstin": GST, "supplier": None, "from": d(since), "until": d(until), "dated": d(since), **more}


def bill(rate, day="2026-12-14", txn="TX-000001", number="A/1", article="Steel fasteners"):
    return {"txn": txn, "gstin": GST, "supplier": "Konkan", "number": number, "date": matching.when(day), "folder": "", "lines": [{"n": 1, "article": article, "hsn": "7318", "quantity": Decimal(40), "rate": Decimal(str(rate)), "sure": True}]}


def states(bills, terms, same=lambda a, b: None):
    return [f["state"] for f in matching.compare(bills, terms, same)]


def test_the_newest_price_in_force_counts():
    contract, memo = term(3313.64, until="2027-03-31"), term(2450, since="2026-12-10", doc=2)
    [f] = matching.compare([bill(2512.35)], [memo, contract])
    assert (f["state"], f["stop"], f["gap"], f["total"]) == ("HIGHER", True, Decimal("62.35"), Decimal("2494.00")) and f["term"]["doc"] == 2
    assert states([bill(3313.64, day="2026-12-07")], [memo, contract]) == ["SAME"]
    assert states([bill(2400)], [memo, contract]) == ["LOWER"]
    [f] = matching.compare([bill(3313.64)], [memo, contract])
    assert f["old"]["doc"] == 1 and "The invoice still uses the price from before." in matching.facts(f)[0]


def test_ended_changed_twice():
    assert states([bill(100)], [term(100, until="2026-12-01")]) == ["ENDED"]
    assert states([bill(100, day="2026-11-01", txn="TX-000001", number="A/0"), bill(106, txn="TX-000002")], []) == ["CHANGED"]
    assert states([bill(100), bill(100, txn="TX-000002")], []) == ["TWICE"]
    assert states([bill(100)], []) == [] and states([bill(100)], [{**term(90), "gstin": "24ZZZFJ9904E4ZQ"}]) == []


def test_doubt_goes_to_a_person_and_other_goods_do_not_count():
    assert states([bill(100)], [term(90, sure=False)]) == ["UNSURE"] and states([bill(100)], [term(90, since=None)]) == ["UNSURE"]
    assert states([bill(100)], [term(9)]) == ["UNSURE"]  # probably another unit
    m8, m10 = "Hex bolts M8", "Hex bolts M10"
    assert states([bill(100, article=m8)], [term(90, article=m10)]) == []
    steel = [term(90, article="Fasteners of steel, zinc")]
    assert states([bill(100)], steel) == ["UNSURE"] and states([bill(100)], steel, lambda a, b: False) == []


def test_a_change_in_per_cent_counts_from_the_price_before():
    [f] = matching.compare([bill(105)], [term(100, until="2027-03-31"), term(None, since="2026-12-01", doc=2, change="5")])
    assert f["state"] == "SAME" and f["term"]["price"] == "105.00"


PAGE = "Dated 1 December 2026. From 10 December 2026 steel fasteners cost Rs 2,450.00 instead of Rs 3,313.64."


def look(**more):
    return json.dumps({"kind": "price memo", "supplier": "Konkan", "supplier_gstin": GST, "document_date": "2026-12-01", "applies_from": "2026-12-10", "applies_until": None, "prices": [{"article": "steel fasteners", "price": "Rs 2,450.00", "old_price": "3,313.64"}], **more})


def test_only_what_is_printed_is_taken_from_a_page():
    x = matching.merge(look(), look(applies_until="2026-12-09"), PAGE)
    assert x["applies_from"] == date(2026, 12, 10) and x["applies_until"] is None and x["prices"][0]["sure"] and x["prices"][0]["price"] == "2450.00"
    swapped = look(prices=[{"article": "steel fasteners", "price": "3,313.64"}])
    assert not matching.merge(look(), swapped, PAGE)["prices"][0]["sure"]
    x = matching.merge(swapped, look(), PAGE, lambda a: "Rs 2,450.00")["prices"][0]
    assert x["price"] == "2450.00" and x["sure"]
    invented = look(prices=[{"article": "steel fasteners", "price": "2,540.00"}])
    assert matching.merge(invented, invented, PAGE)["prices"] == []
    assert matching.dates_in("१० दिसंबर 2026, 05/06/2026, June 7, 2026") == {date(2026, 12, 10), date(2026, 6, 5), date(2026, 6, 7)}


def test_the_text_must_not_turn_the_verdict_around():
    [f] = matching.compare([bill(2512.35)], [term(2450)])
    assert matching.tell(lambda p, n=300: "The invoice charges Rs 2,512.35 and the memo gives Rs 2,450.00, so the invoice is lower.", f).by == "engine"
    said = matching.tell(lambda p, n=300: "The invoice charges Rs 2,512.35, but the price memo gives Rs 2,450.00.", f)
    assert said.by == "patram"


# ---------------------------------------------------------------- the module in the demo
@pytest.fixture
def demo(tmp_path, monkeypatch):
    import importlib

    from fastapi.testclient import TestClient

    for k, v in {"SUITE_MODE": "demo", "SUITE_TOKEN": "", "SUITE_DATA": str(tmp_path)}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(folders, "QUIET", 0.0)
    sys.modules.pop("suite.modules.library", None)
    m = importlib.import_module("suite.modules.library")

    def no_answer():
        def ask(prompt, max_tokens=300):
            raise m.NotInDemo
        return ask

    monkeypatch.setattr(m, "patram_text", no_answer)
    with TestClient(m.app) as c:
        yield c, m, tmp_path
    sys.modules.pop("suite.modules.library", None)


def wait(f):
    for _ in range(300):
        if x := f():
            return x
        time.sleep(0.1)
    raise AssertionError


def test_a_price_paper_that_cannot_be_read_is_named(demo):
    c, m, tmp = demo
    lines = [{"description": "Steel fasteners", "hsn": "7318", "quantity": 40, "rate": 2512.35, "sure": True}]
    filed(tmp / "archive", tmp, module="invoices", record=1, name="Konkan Supplies", invoice="SYN/26-27/2991", date="2026-12-14", lines=lines)
    assert c.post("/v1/documents/samples").json()["new"] == 6
    wait(lambda: c.get("/v1/matches?txn=TX-000001&record=1").json()["ready"])
    assert c.get("/v1/matches?txn=TX-000001").json()["unread"] == []
    m.store.run("UPDATE documents SET state='failed' WHERE name LIKE '%Price memo 2026-12.jpg' OR name LIKE '%Gate rules/%' OR name LIKE '%2025-06.jpg'")
    assert c.get("/v1/matches?txn=TX-000001").json()["unread"] == ["Price memo 2026-12.jpg"]  # not the gate rule, not the old memo
    assert c.get("/v1/matches?txn=TX-000009").json()["unread"] == []


def test_a_pdf_that_does_not_open_at_once_is_tried_again(tmp_path, monkeypatch):
    import pypdfium2

    from suite import documents

    real, calls = pypdfium2.PdfDocument, []

    def shaky(data):
        calls.append(1)
        if len(calls) < 3:
            raise pypdfium2.PdfiumError("Failed to load document")
        return real(data)

    monkeypatch.setattr(pypdfium2, "PdfDocument", shaky)
    monkeypatch.setattr(documents.time, "sleep", lambda s: None)
    store = documents.Store(tmp_path)
    pdf = next((Path(documents.__file__).parent / "samples/archive").rglob("*.pdf"))
    assert len(store.draw(store.take("a.pdf", pdf.read_bytes(), "upload"))) >= 1 and len(calls) == 4


def test_the_sample_archive_finds_the_wrong_price(demo):
    c, m, tmp = demo
    lines = [{"description": "Steel fasteners", "hsn": "7318", "quantity": 40, "rate": 2512.35, "sure": True}]
    filed(tmp / "archive", tmp, module="invoices", record=1, name="Konkan Supplies", invoice="SYN/26-27/2991", date="2026-12-14", lines=lines)
    assert c.post("/v1/documents/samples").json()["new"] == 6
    x = wait(lambda: (y := c.get("/v1/matches?txn=TX-000001&record=1").json())["ready"] and y)
    [f] = x["found"]
    assert (f["state"], f["price"], f["gap"], f["total"], f["accepted"]) == ("HIGHER", 2450.0, 62.35, 2494.0, None) and f["paper"]["name"].endswith("Price memos/Price memo 2026-12.jpg")
    assert not c.get("/v1/matches?txn=TX-000001&record=2").json()["ready"]
    assert c.post("/v1/matches/accept", json={"key": f["key"], "note": "ok"}).status_code == 422
    c.post("/v1/matches/accept", json={"key": f["key"], "note": "agreed by phone"})
    assert c.get("/v1/matches").json()["found"][0]["accepted"]["note"] == "agreed by phone"
    hit = c.get("/v1/find?q=damaged 48 hours").json()["hits"][0]
    assert (hit["page"], hit["pages"], hit["folder"].split("/")[-1]) == (3, 3, "Contracts")
    r = c.get(f"/v1/documents/{hit['id']}/file")
    assert r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF") and "inline" in r.headers["content-disposition"]
    got = c.post("/v1/records", json={"question": "Within how many hours must damaged packages be reported to Konkan Supplies?"}).json()["result"]
    assert "48" in got["answer"] and got["sources"][0]["page"] == 3 and got["sources"][0]["file"].endswith("KS-TW-2026-04.pdf")
    top = c.get("/v1/documents").json()
    assert {f["name"] for f in top["folders"]} == {"Suppliers", "General"} and not top["samples"]


def test_ready_never_speaks_of_newer_papers_than_the_findings(demo, monkeypatch):
    """A comparison that ends while the answer is put together must not make the old findings look finished."""
    _, m, _ = demo
    papers = [{"id": 1}]
    old = {"key": 1, "found": [], "seen": {"TX-000001": 1}, "papers": []}
    monkeypatch.setattr(m, "_match", dict(old))
    monkeypatch.setattr(m, "price_papers", lambda: m._match.update(papers=papers) or papers)  # the new comparison arrives right now
    assert m.matches("TX-000001", 1)["ready"] is False
    assert m.matches("TX-000001", 1)["ready"] is True

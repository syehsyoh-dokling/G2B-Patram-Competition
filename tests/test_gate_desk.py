"""Papers handed in at the gate, pictures from a web address, the roles below root, and the words in Hindi. No network and no key."""
import http.server
import importlib
import io
import json
import re
import sys
import threading
import time
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import accounts, camera_cloud, common, mail_in, weblist  # noqa: E402

PAPERS = [("INVOICE", "gate_paper_invoice.png"), ("EWAY", "gate_paper_eway.png"), ("LORRY", "gate_paper_lorry.png")]


@pytest.fixture
def inbox(tmp_path, monkeypatch):
    monkeypatch.setenv("SUITE_DATA", str(tmp_path))
    monkeypatch.setenv("SUITE_MODE", "hosted")
    monkeypatch.delenv("SUITE_TOKEN", raising=False)
    sys.modules.pop("suite.modules.inbox", None)
    m = importlib.import_module("suite.modules.inbox")

    def nothing_saved(*_):
        raise common.NotInDemo
    m._generate = nothing_saved
    yield m, TestClient(m.app)
    m.db.close()
    sys.modules.pop("suite.modules.inbox", None)


def hand_in(web, papers, **more):
    return web.post("/v1/manual", files=[("files", (f, (ROOT / "suite" / "samples" / f).read_bytes())) for _, f in papers], data={"kinds": [k for k, _ in papers], **more}, headers={"x-by": "Lata%20Vasava"})


def sorted_(m, i):
    m.sort_brought(m.rows("SELECT * FROM items WHERE id=?", (i,))[0])
    return m.shown(m.item(i) if "vehicles" not in m.item(i) else m.rows("SELECT * FROM items WHERE id=?", (i,))[0], m.rule())


def test_the_papers_of_a_driver_stand_among_the_letters(inbox):
    m, web = inbox
    r = hand_in(web, [PAPERS[2], PAPERS[0], ("SLIP", "gate_1.jpg"), PAPERS[1]], vehicle="mh 19 da 2278", day="2026-12-11")
    assert r.status_code == 201, r.text
    x = sorted_(m, r.json()["id"])
    assert (x["state"], x["module"], x["order"], x["pages"]) == ("ready", "trucks", [2, 4, 1], 4)  # the order of the gate, whatever order the person chose; the slip stays outside
    assert x["channel"] == "manual" and x["known"] and x["name"] == "Lata Vasava" and x["subject"] == "Truck MH19DA2278" and x["received"].startswith("2026-12-11")
    assert web.get("/v1/items").json()[0]["id"] == x["id"]
    assert web.post(f"/v1/items/{x['id']}/claim", json={}).json()["order"] == [2, 4, 1]


def test_a_missing_paper_waits_for_a_person(inbox):
    m, web = inbox
    x = sorted_(m, hand_in(web, PAPERS[:2]).json()["id"])
    assert x["state"] == "unclear" and x["module"] is None and "Lorry receipt" in x["why"]


def test_patram_sees_another_paper_than_the_person_said(inbox):
    m, web = inbox
    i = hand_in(web, PAPERS).json()["id"]
    m._generate = lambda *_: "INVOICE"
    x = sorted_(m, i)
    assert x["state"] == "unclear" and "Page 2 was given as E-way bill, Patram takes it for Tax invoice" in x["why"] and mail_in.kind_of("INVOICE") == "INVOICE"


def test_what_the_form_refuses(inbox):
    _, web = inbox
    assert hand_in(web, [PAPERS[0], PAPERS[0]]).status_code == 422
    assert hand_in(web, [("PASSPORT", PAPERS[0][1])]).status_code == 422
    assert hand_in(web, [("INVOICE", "truck_1.pdf")]).status_code == 422  # one page for each paper


# ---------------------------------------------------------------- pictures from a web address
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@pytest.fixture
def disk(tmp_path):
    folder = tmp_path / "disk"
    folder.mkdir()
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=str(folder)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield folder, f"http://127.0.0.1:{s.server_address[1]}/"
    s.shutdown()


def test_a_folder_page_and_a_list(disk):
    folder, at = disk
    Image.new("RGB", (40, 30)).save(folder / "gate one.jpg")
    (folder / "notes.txt").write_text("x")
    assert [p.name for p in weblist.pictures(at)] == ["gate one.jpg"] and weblist.fetch(weblist.pictures(at)[0].address, 10**6)[:2] == b"\xff\xd8"
    (folder / "list.json").write_text(json.dumps({"pictures": [{"name": "b.jpg", "url": "/b.jpg", "at": "2026-12-18T10:00:00"}, {"name": "a.jpg", "url": "/a.jpg", "at": "2026-12-18T09:00:00"}, {"url": "https://elsewhere.example/c.jpg"}]}))
    assert [p.name for p in weblist.pictures(at + "list.json")] == ["a.jpg", "b.jpg"]  # oldest first, and nothing of another server


@pytest.mark.parametrize("address", ["ftp://x.example/", "http://user:pass@127.0.0.1/", "http://169.254.169.254/latest/", "file:///etc/passwd", "http://8.8.8.8/"])
def test_addresses_that_are_not_read(address):
    with pytest.raises(weblist.WebError):
        weblist.pictures(address)


def test_the_camera_reads_new_pictures_of_the_address_and_its_first_folder(tmp_path, monkeypatch, disk):
    folder, at = disk
    monkeypatch.setenv("SUITE_DATA", str(tmp_path))
    monkeypatch.setenv("SUITE_GATE_FOLDER", str(tmp_path / "gate_camera"))
    monkeypatch.delenv("SUITE_TOKEN", raising=False)
    sys.modules.pop("suite.modules.camera", None)
    m = importlib.import_module("suite.modules.camera")
    m.first_folder()
    m.first_folder()
    web = TestClient(m.app)
    dirs = web.get("/v1/folders").json()
    assert len(dirs) == 1 and Path(dirs[0]["path"]).is_dir() and dirs[0]["said"].startswith("Connected")
    web.post(f"/v1/folders/{dirs[0]['id']}/remove")
    m.first_folder()
    assert web.get("/v1/folders").json() == []  # a person removed it: it does not come back
    assert web.post("/v1/links", json={"name": "Gate 1", "address": at + "missing/"}).status_code == 422
    assert web.post("/v1/links", json={"name": "Gate 1", "address": at}).status_code == 201
    link = m.rows("SELECT * FROM links")[0]
    m.look_at(link)
    assert m.rows("SELECT * FROM sightings") == []
    Image.new("RGB", (400, 300), "red").save(folder / "gate1_20261218_101500.jpg")
    m.look_at(link)
    m.look_at(link)
    seen = m.rows("SELECT * FROM sightings")
    assert len(seen) == 1 and seen[0]["source"] == "Gate 1" and seen[0]["at"] == "2026-12-18T10:15:00"
    m.db.close()
    sys.modules.pop("suite.modules.camera", None)


def test_the_example_cloud_gives_only_its_own_pictures():
    web = TestClient(camera_cloud.make({"testserver"}))
    first = web.get("/pictures.json").json()["pictures"]
    assert len(first) == 2 and web.post("/arrive").status_code == 201 and web.post("/arrive").status_code == 429
    now = web.get("/pictures.json").json()["pictures"]
    assert len(now) == 3 and Image.open(io.BytesIO(web.get(now[-1]["url"]).content)).format == "JPEG"
    assert web.get("/pictures/other.jpg").status_code == 404 and web.get("/", headers={"host": "evil.example"}).status_code == 403


# ---------------------------------------------------------------- roles
def person(job):
    return {"email": "x@y.example", "name": "X", "root": False, "parts": accounts.JOBS[job]["parts"], "pays": accounts.JOBS[job]["pays"], "job": job}


@pytest.mark.parametrize("job, method, path, yes", [
    ("gate", "POST", "/api/inbox/v1/manual", True), ("gate", "GET", "/api/camera/v1/sightings", True), ("gate", "GET", "/api/payments/v1/records", False), ("gate", "GET", "/api/ledger/v1/state", False), ("gate", "GET", "/books/api/state", False),
    ("store", "GET", "/api/orders/v1/orders", True), ("store", "GET", "/api/payments/v1/records", False), ("purchase", "GET", "/api/invoices/v1/records", True),
    ("audit", "GET", "/api/payments/v1/records", True), ("audit", "GET", "/api/ledger/v1/state", True), ("audit", "POST", "/api/inbox/v1/manual", False), ("audit", "POST", "/api/ledger/v1/entries", False),
    ("fleet", "GET", "/api/trucks/v1/records", False), ("finance", "POST", "/api/people", False), ("gate", "POST", "/api/camera/v1/links", False)])
def test_what_a_role_may_do(job, method, path, yes):
    assert (accounts.may(person(job), method, path) == "") == yes


def test_a_role_decides_the_parts_and_not_the_form(tmp_path, monkeypatch):
    made = accounts.save_person(accounts.Person(email=f"g{time.time()}@y.example", name="G", job="gate", parts=["office"], pays=True))
    assert made
    row = next(p for p in accounts.people() if p["job"] == "gate" and p["name"] == "G")
    assert row["parts"] == ["goods"] and not row["pays"]
    accounts.remove_person(row["email"], "root@y.example")
    with pytest.raises((HTTPException, ValueError)):
        accounts.Person(email="a@b.example", name="A", job="king")


# ---------------------------------------------------------------- Hindi
def test_every_name_in_the_menu_has_a_hindi_word():
    words = (ROOT / "suite" / "static" / "lang.js").read_text(encoding="utf-8")
    menu = (ROOT / "suite" / "static" / "index.html").read_text(encoding="utf-8")
    names = [x.replace("&amp;", "&").strip() for x in re.findall(r">([A-Z][^<>]+?) ?<(?:/a|b class=.num)", menu.split('<nav')[1].split("</nav>")[0])]
    assert len(names) > 35 and not [n for n in names if f'"{n}": "' not in words]
    assert re.search("[\u0900-\u097f]", words)

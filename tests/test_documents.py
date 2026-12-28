"""The page Documents: upload, API, and an address on this computer or in the network. No network outside this computer and no key."""
import importlib
import io
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import documents, folders  # noqa: E402
from suite.documents import DocumentError, Store, safe_name  # noqa: E402


def png(color="white") -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (400, 500), color).save(b, "PNG")
    return b.getvalue()


def pdf(pages=1) -> bytes:
    b = io.BytesIO()
    a, *more = [Image.new("RGB", (300, 400), (255, 255, 10 * k)) for k in range(pages)]
    a.save(b, "PDF", save_all=True, append_images=more)
    return b.getvalue()


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(folders, "QUIET", 0.0)
    return Store(tmp_path)


def states(s):
    return {d["name"]: d["state"] for d in s.rows("SELECT * FROM documents")}


def test_a_file_is_judged_by_its_content_and_kept_once(store):
    d = store.take("Price list.exe", pdf(2), "upload")
    assert d["new"] and d["name"] == "Price list.pdf" and store.file(d).exists() and store.draw(d) == ["D1-1", "D1-2"]
    assert not store.take("copy.pdf", store.file(d).read_bytes(), "api")["new"]
    with pytest.raises(DocumentError):
        store.take("page.pdf", b"<html>", "upload")
    assert store.take("Price list.pdf", pdf(3), "upload")["name"] == "Price list (2).pdf"


def test_names_cannot_leave_the_folder():
    assert safe_name("..\\..\\windows\\evil.pdf", ".pdf") == "evil.pdf"
    assert safe_name("../../etc/passwd", ".pdf") == "passwd.pdf"
    assert safe_name("CON.pdf", ".pdf") == "file CON.pdf" and safe_name("???", ".pdf") == "document.pdf"
    assert safe_name("परिपत्र 12.pdf", ".pdf").startswith("पर")


def test_a_file_put_into_our_folder_by_hand_is_taken_and_a_removed_one_stays_away(store):
    (store.folder / "notice.png").write_bytes(png())
    store.here()
    assert states(store) == {"notice.png": "waiting"}
    store.remove(1)
    store.here()
    assert states(store) == {"notice.png": "removed"} and (store.aside / "1 notice.png").exists()
    assert store.take("notice.png", png(), "upload")["state"] == "waiting"


def test_a_connected_folder_is_only_read_and_a_newer_file_replaces_the_old(store, tmp_path):
    there = tmp_path / "server" / "2026"
    there.mkdir(parents=True)
    (there / "fuel.png").write_bytes(png("red"))
    (there / "notes.txt").write_text("no")
    i = store.connect(str(tmp_path / "server"), 15)
    s = store.rows("SELECT * FROM sources WHERE id=?", (i,))[0]
    assert store.look(s) == "1 new" and store.look(s) == "Nothing new"
    (there / "fuel.png").write_bytes(png("blue"))
    assert store.look(s) == "1 new"
    assert [d["state"] for d in store.rows("SELECT * FROM documents ORDER BY id")] == ["replaced", "waiting"]
    assert sorted(p.name for p in there.iterdir()) == ["fuel.png", "notes.txt"]
    for bad in (str(tmp_path / "server"), str(tmp_path / "nothing"), "papers", str(store.folder), str(tmp_path)):
        with pytest.raises(DocumentError):
            store.connect(bad, 15)


@pytest.fixture
def server():
    files = {"/c/one.png": png("green"), "/c/two%20b.pdf": pdf(), "/c/fake.pdf": b"<html>login</html>"}
    asked = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            if self.path == "/c/":
                body, kind = b'<a href="one.png">1</a><a href="two%20b.pdf">2</a><a href="fake.pdf">3</a><a href="http://192.0.2.1/x.pdf">other server</a><a href="readme.txt">t</a>', "text/html"
            elif self.path == "/away":
                self.send_response(302)
                self.send_header("Location", "http://192.0.2.1/x.pdf")
                self.end_headers()
                return
            elif self.path == "/secret/":
                self.send_error(401)
                return
            elif self.path in files:
                if self.headers.get("If-None-Match") == '"1"':
                    self.send_response(304)
                    self.end_headers()
                    return
                body, kind = files[self.path], "application/octet-stream"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            if self.path != "/c/":
                self.send_header("ETag", '"1"')
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    s = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}", asked
    s.shutdown()


def test_an_address_in_the_network(store, server):
    url, asked = server
    look = lambda a: store.look(store.rows("SELECT * FROM sources WHERE id=?", (store.connect(a, 15),))[0])  # noqa: E731
    assert look(url + "/c/") == "2 new, 1 could not be taken"
    assert set(states(store)) == {"127.0.0.1/one.png", "127.0.0.1/two b.pdf"} and not any("192.0.2.1" in a for a in asked)
    assert store.look(store.rows("SELECT * FROM sources")[0]) == "Nothing new, 1 could not be taken"
    assert look(url + "/c/one.png") == "Nothing new"
    assert "another server" in look(url + "/away") and "login" in look(url + "/secret/") and "404" in look(url + "/gone.pdf")
    with pytest.raises(DocumentError):
        store.connect("http://me:password@127.0.0.1/", 15)


def test_too_much_is_refused(store, monkeypatch):
    monkeypatch.setattr(documents, "MAX_PAGES", 1)
    with pytest.raises(DocumentError):
        store.draw(store.take("long.pdf", pdf(2), "upload"))
    monkeypatch.setattr(documents, "MAX_FILE", 100)
    with pytest.raises(DocumentError):
        store.take("big.png", png(), "upload")


# ---------------------------------------------------------------- the module, with a stand-in for Patram
@pytest.fixture
def lib(tmp_path, monkeypatch):
    for k, v in {"SUITE_MODE": "own", "SUITE_TOKEN": "", "SUITE_DATA": str(tmp_path)}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(folders, "QUIET", 0.0)
    sys.modules.pop("suite.modules.library", None)
    m = importlib.import_module("suite.modules.library")
    asked = []

    class Stand(m.engine.Patram):
        def ask(self, images, prompt, max_tokens=1536, note=None):
            asked.append(prompt)
            text = "The gate closes at 21:45 on Sunday."
            if "document_number" in prompt:
                text = '{"document_number": "G/7", "date": "1 May 2026", "title": "Gate hours"}'
            elif "Return JSON" in prompt:
                text = '{"answer": "21:45", "calculation": null, "pages": [1], "evidence": "The gate closes at 21:45 on Sunday."}'
            elif "Answer in a few words" in prompt:
                text = "21:45"
            return {"text": text, "seconds": 0.0}

    monkeypatch.setattr(m.engine, "Patram", Stand)
    with TestClient(m.app) as c:
        yield c, m, asked
    sys.modules.pop("suite.modules.library", None)


def until(c, state):
    for _ in range(100):
        d = c.get("/v1/documents").json()["documents"]
        if d and all(x["state"] == state for x in d):
            return d
        time.sleep(0.1)
    raise AssertionError(d)


def test_from_the_upload_to_the_answer(lib):
    c, m, asked = lib
    got = c.post("/v1/documents", files=[("files", ("gate.png", png(), "image/png")), ("files", ("x.pdf", b"nothing", "application/pdf"))]).json()
    assert [g["state"] for g in got] == ["waiting", "refused"]
    d = until(c, "ready")[0]
    assert (d["number"], d["title"], d["pages"], d["way"]) == ("G/7", "Gate hours", 1, "Upload")
    x = c.post("/v1/records", json={"question": "When does the gate close on Sunday?"}).json()["result"]
    assert x["answer"] == "21:45" and x["sources"] == [{"page_id": "D1-1", "page": 1, "number": "G/7", "title": "Gate hours", "date": "1 May 2026", "document": 1, "file": "gate.png", "pages": 1}]
    assert c.get("/v1/pages/D1-1").headers["content-type"] == "image/jpeg" and c.get("/v1/pages/D9-1").status_code == 404
    c.post("/v1/documents/1/remove")
    assert m.own() is None


# ---------------------------------------------------------------- keys for other programs
def test_a_key_can_add_documents_and_nothing_else(tmp_path, monkeypatch):
    for k, v in {"SUITE_MODE": "own", "SUITE_TOKEN": "", "SUITE_DATA": str(tmp_path), "SUITE_LOGIN": "on", "SUITE_MODULES": json.dumps({"library": "http://127.0.0.1:9"}), "SUITE_PHONE": "", "SUITE_HOSTS": "", "SUITE_SAMPLES": ""}.items():
        monkeypatch.setenv(k, v)
    for n in ("suite.accounts", "suite.modules.ui"):
        importlib.reload(sys.modules[n]) if n in sys.modules else importlib.import_module(n)
    ui, accounts = sys.modules["suite.modules.ui"], sys.modules["suite.accounts"]
    seen = []

    async def handed(request, module, path, files, data):
        seen.append((module, path, data, [f.filename for f in files]))
        return {}

    async def asked(module, method, path, **kw):
        seen.append((module, method, path, kw.get("json")))
        return httpx.Response(200, json={"id": 7, "kind": "po", "state": "check", "number": "PO-1", "values": {}, "confirmed": None, "read": {"values": {"grand_total": "9"}}, "via": "api", "came": {"sender": "Scanner"}})

    monkeypatch.setattr(ui, "handed", handed)
    with TestClient(ui.app) as c:
        key = accounts.add_program(accounts.Program(name="Scanner"))
        h, f = {"Authorization": f"Bearer {key}"}, [("files", ("a.pdf", b"%PDF-", "application/pdf"))]
        assert c.post("/api/documents", files=f, headers=h).status_code == 201
        assert seen == [("library", "v1/documents", {"way": "api", "origin": "Scanner", "folder": ""}, ["a.pdf"])]
        assert c.post("/api/documents", files=f).status_code == 401
        assert c.post("/api/documents", files=f, headers={"Authorization": "Bearer g2b_wrong"}).status_code == 401
        seen.clear()
        real = ui.handed

        async def order(*a):
            await real(*a)
            return {"id": 7, "kind": "po", "state": "queued", "pages": 1}
        monkeypatch.setattr(ui, "handed", order)
        monkeypatch.setattr(ui, "ask", asked)
        assert c.post("/api/purchase-orders", files=f, headers=h).json() == {"id": 7, "kind": "po", "state": "queued", "pages": 1}
        assert seen[0] == ("orders", "v1/orders", {"kind": "po"}, ["a.pdf"]) and seen[1][:3] == ("orders", "POST", "v1/orders/7/came") and (seen[1][3]["way"], seen[1][3]["sender"]) == ("api", "Scanner")
        assert c.post("/api/purchase-orders", files=f, data={"kind": "invoice"}, headers=h).status_code == 422
        assert c.get("/api/purchase-orders/7", headers=h).json() == {"id": 7, "kind": "po", "state": "check", "number": None, "confirmed": None}  # no prices
        other = {"Authorization": f"Bearer {accounts.add_program(accounts.Program(name=chr(66)))}"}
        assert c.get("/api/purchase-orders/7", headers=other).status_code == 404 and c.get("/api/documents/7", headers=other).status_code == 404  # sent by another program
        assert c.post("/api/purchase-orders", files=f).status_code == 401
        for path in ("/api/orders/v1/orders", "/api/library/v1/documents", "/api/programs", "/api/transactions/v1/transactions", "/api/phones"):
            assert c.get(path, headers=h).status_code == 401, path
        assert c.post("/api/phone/papers", files=f, headers=h).status_code == 401
        accounts.forget_program(1)
        assert c.post("/api/documents", files=f, headers=h).status_code == 401
        assert not any(key.encode() in p.read_bytes() for p in tmp_path.rglob("*") if p.is_file())

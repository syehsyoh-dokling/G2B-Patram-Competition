"""G2B stands on its own: no key, path or file from outside its folder, data that can move to another computer, and a server that strangers cannot take over."""
import importlib
import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import placement  # noqa: E402

CODE = [p for d in ("suite", "patram_orch", "engines", "track1", "track2", "track3", "track4") for p in (ROOT / d).rglob("*.py") if "data" not in p.relative_to(ROOT).parts[:2] and "frozen_code" not in p.parts]


def test_no_code_looks_outside_the_project():
    assert len(CODE) > 100
    for p in CODE:
        t = p.read_text(encoding="utf-8")
        assert not re.search(r"Path\.home\(\)|expanduser|[A-Z]:[\\/]+Users|/home/\w+", t), p


def test_a_key_comes_from_the_environment_or_the_own_folder(tmp_path, monkeypatch):
    from patram_orch import keys
    from patram_orch.reader import api_key

    monkeypatch.setenv("G2B_KEYS", str(tmp_path))
    assert api_key() == ""
    (tmp_path / "PATRAM_API_KEY").write_text("from-the-file\n", encoding="utf-8")
    assert api_key() == "from-the-file"
    monkeypatch.setenv("PATRAM_API_KEY", "from-the-server")
    assert api_key() == "from-the-server" and keys.FOLDER == ROOT / "suite" / "data" / "keys"


def test_the_data_can_move_to_another_computer(tmp_path):
    (tmp_path / "inbox").mkdir()
    old = "C:\\Work\\g2b\\data"
    with sqlite3.connect(tmp_path / "inbox" / "inbox.db") as d:
        d.execute("CREATE TABLE sources (id INTEGER PRIMARY KEY, config TEXT)")
        d.executemany("INSERT INTO sources (config) VALUES (?)", [(json.dumps({"address": a, "days": 3}),) for a in (old + "\\examples\\Office", "bills@shop.example", "C:\\Work\\g2b\\database", "D:\\Other")])
    d.close()
    assert placement.moved(tmp_path) == 0  # the first start only writes down where it stands
    (tmp_path / "where.txt").write_text(old + "\n", encoding="utf-8")
    assert placement.moved(tmp_path) == 1 and placement.moved(tmp_path) == 0
    with sqlite3.connect(tmp_path / "inbox" / "inbox.db") as d:
        got = [json.loads(r[0]) for r in d.execute("SELECT config FROM sources ORDER BY id")]
    d.close()
    assert [g["address"] for g in got] == [str(tmp_path / "examples" / "Office"), "bills@shop.example", "C:\\Work\\g2b\\database", "D:\\Other"] and got[0]["days"] == 3


def test_without_a_key_the_answer_comes_at_once(monkeypatch, tmp_path):
    import httpx
    from fastapi import HTTPException

    for k, v in {"SUITE_MODE": "hosted", "PATRAM_UPSTREAM": "https://patram.example/v1", "SUITE_DATA": str(tmp_path), "SUITE_TOKEN": ""}.items():
        monkeypatch.setenv(k, v)
    m, asked = importlib.reload(importlib.import_module("suite.modules.patram_gate")), []
    monkeypatch.setattr(m, "http", httpx.Client(transport=httpx.MockTransport(lambda r: asked.append(r.url.path) or httpx.Response(401))))
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    with pytest.raises(HTTPException) as e:
        m.ask({"messages": []})
    assert e.value.status_code == 403 and len(asked) == 1


@pytest.fixture
def server(tmp_path, monkeypatch):
    def start(mode):
        for k, v in {"SUITE_MODE": mode, "SUITE_TOKEN": "", "SUITE_DATA": str(tmp_path / mode), "SUITE_LOGIN": "on", "SUITE_MODULES": "{}", "SUITE_PHONE": "https://g2b.example.org", "SUITE_SAMPLES": "",
                     "SUITE_PUBLIC": "https://g2b.example.org", "SUITE_START_CODE": "right-code", "SUITE_HOSTS": "g2b.example.org"}.items():
            monkeypatch.setenv(k, v)
        for n in ("suite.accounts", "suite.modules.ui"):
            importlib.reload(sys.modules[n]) if n in sys.modules else importlib.import_module(n)
        return TestClient(sys.modules["suite.modules.ui"].app, base_url="https://g2b.example.org", headers={"x-suite": "1"}, client=("127.0.0.1", 5000))
    yield start
    for k in ("SUITE_PUBLIC", "SUITE_START_CODE", "SUITE_HOSTS", "SUITE_PHONE"):
        monkeypatch.delenv(k, raising=False)
    for n in ("suite.accounts", "suite.modules.ui"):
        importlib.reload(sys.modules[n])


def test_a_stranger_cannot_make_the_first_account_of_a_server(server):
    me = {"company": "Tapti Wholesale", "name": "Asha", "email": "asha@tapti.example", "password": "a-long-password"}
    with server("own") as c:
        assert c.get("/api/front").json()["first"] and c.get("/api/front").json()["code"]
        assert c.post("/api/setup", json=me).status_code == 403 and c.post("/api/setup", json={**me, "start": "wrong"}).status_code == 403
        assert c.get("/api/front", headers={"host": "127.0.0.1"}).status_code == 403  # only the public address
        r = c.post("/api/setup", json={**me, "start": "right-code"})
        assert r.status_code == 200 and "secure" in r.headers["set-cookie"].lower()
        assert c.get("/api/front").json()["who"] and c.post("/api/demo", json={"start": "right-code"}).status_code == 403


def test_the_address_for_programs_answers_nothing_else(server, monkeypatch):
    monkeypatch.setenv("SUITE_API_HOST", "api.example.org")
    with server("own") as c:
        c.app  # the hosts are read at the start
        sys.modules["suite.modules.ui"].HOSTS.add("api.example.org")
        h = {"host": "api.example.org"}
        assert [c.get(p, headers=h).status_code for p in ("/", "/api/front", "/api/people", "/static/app.js")] == [404] * 4
        assert c.post("/api/setup", json={}, headers=h).status_code == 404 and c.get("/api/purchase-orders/1", headers=h).status_code == 401


def test_nothing_is_answered_without_encryption(server):
    with server("own") as c:
        r = c.get("/", headers={"x-forwarded-proto": "http"}, follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (308, "https://g2b.example.org/")
        assert c.post("/api/login", json={"email": "a@b.example", "password": "x"}, headers={"x-forwarded-proto": "http"}).status_code == 403
        assert "max-age" in c.get("/", headers={"x-forwarded-proto": "https"}).headers["strict-transport-security"]


def test_the_other_program_hands_the_key_on_and_keeps_nothing(monkeypatch):
    import httpx
    from suite import external_app

    seen = []
    monkeypatch.setattr(external_app.httpx, "request", lambda way, url, **k: seen.append((way, url, k["headers"])) or httpx.Response(401, json={"detail": "This key is not known"}))
    with TestClient(external_app.make("https://api.example.org", {"testserver"})) as c:
        assert c.get("/").status_code == 200 and c.get("/", headers={"host": "x.example"}).status_code == 403
        assert c.post("/send", data={"kind": "po"}, headers={"x-key": "g2b_wrong"}).status_code == 401 and c.get("/state/3", headers={"x-key": "g2b_wrong"}).status_code == 401
        assert c.post("/send", data={"kind": "other"}, headers={"x-key": "k"}).status_code == 422
    assert [s[:2] for s in seen] == [("POST", "https://api.example.org/api/purchase-orders"), ("GET", "https://api.example.org/api/purchase-orders/3")] and seen[0][2] == {"Authorization": "Bearer g2b_wrong"}


def test_the_demo_on_a_server_asks_for_the_code(server):
    with server("demo") as c:
        assert c.post("/api/demo").status_code == 403 and c.post("/api/demo", json={"part": "goods", "start": "x"}).status_code == 403
        assert c.post("/api/demo", json={"start": "right-code"}).status_code == 200

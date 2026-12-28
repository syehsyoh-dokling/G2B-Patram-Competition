"""One trip of a truck: papers from a folder or a phone, the go-ahead by mail, the picture at the gate, the log. No network and no key."""
import base64
import importlib
import io
import json
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient  # noqa: E402

from suite import folders  # noqa: E402


def jpg(color="white", when=None, size=(900, 1200)) -> bytes:
    im, b = Image.new("RGB", size, color), io.BytesIO()
    exif = im.getexif()
    if when:
        exif.get_ifd(0x8769)[0x9003] = when
    im.save(b, "JPEG", exif=exif)
    return b.getvalue()


def fresh(monkeypatch, tmp_path, name, **env):
    for k, v in {"SUITE_DATA": str(tmp_path / "data"), "SUITE_MODE": "own", "SUITE_TODAY": "2026-12-18", "SUITE_TOKEN": "", "SUITE_LOGIN": "on", "SUITE_SAMPLES": "", "SUITE_MODULES": "{}", "SUITE_PHONE": "", "SUITE_HOSTS": "", **env}.items():
        monkeypatch.setenv(k, v)
    for m in ("suite.accounts", name):
        if m in sys.modules:
            importlib.reload(sys.modules[m])
    return importlib.import_module(name)


def until(get, ok, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if ok(got := get()):
            return got
        time.sleep(0.1)
    raise AssertionError(got)


# ---------------------------------------------------------------- folders
def test_when_a_picture_was_taken():
    at = datetime(2026, 12, 18, 9, 12, 33)
    assert folders.taken_at("x.jpg", jpg(when="2026:12:18 09:12:33"), 0) == (at, "camera")
    for name in ("IMG_20261218_091233.jpg", "2026-12-18 09-12-33.png", "gate 2026-12-18T09.12.33.jpg"):
        assert folders.taken_at(name, jpg(), 0) == (at, "name"), name
    assert folders.taken_at("gate 20261345_996033.jpg", jpg(), at.timestamp()) == (at, "file")


@pytest.fixture
def inbox(monkeypatch, tmp_path):
    monkeypatch.setattr(folders, "QUIET", 0.0)
    m = fresh(monkeypatch, tmp_path, "suite.modules.inbox")
    m.stop.clear()
    m._generate = lambda page, question, n: "INVOICE"
    with TestClient(m.app) as c:
        yield c, m, tmp_path


def test_a_folder_holds_one_set_for_each_truck(inbox):
    c, m, tmp = inbox
    box = tmp / "drive"
    (box / "truck 1").mkdir(parents=True)
    (box / "truck 2").mkdir()
    for k in range(3):
        (box / "truck 1" / f"{k + 1}.jpg").write_bytes(jpg())
    (box / "truck 2" / "1.jpg").write_bytes(jpg())
    (box / "loose.jpg").write_bytes(jpg())
    (box / "notes.txt").write_text("x")
    kinds = {3: iter(["LORRY", "INVOICE", "EWAY"])}
    m._generate = lambda page, question, n: next(kinds[3]) if "Which kind" in question and page.name.startswith("000001") else "OTHER" if "Which kind" in question else "{}"
    assert c.post("/v1/sources", json={"kind": "folder", "address": str(tmp / "nowhere")}).status_code == 422
    assert c.post("/v1/sources", json={"kind": "folder", "address": "drive"}).status_code == 422
    s = c.post("/v1/sources", json={"kind": "folder", "address": str(box), "minutes": 0}).json()
    assert c.post("/v1/sources", json={"kind": "folder", "address": str(box)}).status_code == 409
    assert c.post(f"/v1/sources/{s['id']}/check").json()["new"] == 3 and c.post(f"/v1/sources/{s['id']}/check").json()["new"] == 0
    got = {x["subject"]: x for x in until(lambda: c.get("/v1/items").json(), lambda r: len(r) == 3 and all(x["state"] in ("ready", "unclear") for x in r))}
    assert got["truck 1"]["module"] == "trucks" and got["truck 1"]["order"] == [2, 3, 1] and got["truck 1"]["known"] and got["truck 2"]["state"] == "unclear"
    (box / "truck 2" / "2.jpg").write_bytes(jpg())  # the missing paper comes later: the whole folder is taken again
    assert c.post(f"/v1/sources/{s['id']}/check").json()["new"] == 1
    states = sorted((x["pages"], x["state"]) for x in until(lambda: c.get("/v1/items").json(), lambda r: all(x["state"] in ("ready", "unclear", "aside") for x in r)) if x["subject"] == "truck 2")
    assert states == [(1, "aside"), (2, "unclear")] and sorted(p.name for p in box.iterdir()) == ["loose.jpg", "notes.txt", "truck 1", "truck 2"]


def test_a_phone_sends_again_after_a_lost_answer(inbox):
    c, m, tmp = inbox
    files = [("files", ("a.jpg", jpg()))]
    for _ in range(2):
        assert c.post("/v1/phone", files=files, data={"who": "Gate 1", "note": "../../MH 19", "key": "k1"}).status_code == 201
    x = until(lambda: c.get("/v1/items").json(), lambda r: r and r[0]["state"] == "ready")
    assert len(x) == 1 and x[0]["channel"] == "phone" and x[0]["known"] and x[0]["name"] == "Gate 1"
    assert c.post("/v1/phone", files=[("files", ("a.jpg", b"no picture"))]).status_code == 415
    kept = list((tmp / "data" / "inbox" / "incoming").iterdir())
    assert len(kept) == 1 and [p.name for p in kept[0].iterdir()] == ["1.jpg"]


def test_papers_before_the_drive_do_not_wait_for_the_truck(inbox):
    c, m, _ = inbox
    kinds = iter(["INVOICE", "EWAY", "LORRY"])
    m._generate = lambda page, question, n: next(kinds) if "Which kind" in question else "{}"
    c.post("/v1/phone", files=[("files", (f"{k}.jpg", jpg())) for k in range(3)])
    until(lambda: c.get("/v1/items").json(), lambda r: r and r[0]["state"] == "ready")
    c.post("/v1/rule", json={"start": True})
    assert c.get("/v1/due").json() == []
    c.post("/v1/rule", json={"start": True, "ahead": True})
    assert c.get("/v1/due").json() == [1]


def test_pictures_from_the_gate(monkeypatch, tmp_path):
    monkeypatch.setattr(folders, "QUIET", 0.0)
    m = fresh(monkeypatch, tmp_path, "suite.modules.camera")
    m.stop.clear()
    m._generate = lambda page, question, n: "TRUCK" if "What stands in it" in question else '{"upper_line": "MH19DA", "lower_line": "2278"}' if "upper_line" in question else "M H 1 9 D A 2 2 7 8"
    box = tmp_path / "gate"
    box.mkdir()
    (box / "IMG_20261218_091233.jpg").write_bytes(jpg("gray"))
    (box / "IMG_20261218_091201.jpg").write_bytes(jpg("silver"))  # the same truck, half a minute before
    (box / "broken.jpg").write_bytes(b"x")
    with TestClient(m.app) as c:
        assert c.post("/v1/folders", json={"path": str(tmp_path / "none")}).status_code == 422
        assert c.post("/v1/folders", json={"path": str(box)}).status_code == 201
        x = until(lambda: c.get("/v1/sightings").json(), lambda r: len(r) == 2 and all(s["state"] in ("truck", "again") for s in r))
        assert sorted(s["state"] for s in x) == ["again", "truck"] and {s["at"] for s in x} == {"2026-12-18T09:12:01", "2026-12-18T09:12:33"} and all(s["clock"] == "name" and s["why"] == "photo" for s in x)
        assert "1 could not be read" in c.get("/v1/folders").json()[0]["said"]
        for _ in range(2):
            c.post("/v1/photos", files=[("files", ("a.jpg", jpg("red", "2026:12:18 15:00:00")))], data={"source": "Phone Gate 1", "key": "k"})
        x = until(lambda: c.get("/v1/sightings").json(), lambda r: r[0]["state"] == "truck")
        assert len(x) == 3 and x[0]["at"] == "2026-12-18T15:00:00" and x[0]["source"] == "Phone Gate 1"


# ---------------------------------------------------------------- the go-ahead
class Smtp(socketserver.StreamRequestHandler):
    got: list = []
    refuse = ""

    def handle(self):
        say = lambda t: self.wfile.write(t.encode() + b"\r\n")  # noqa: E731
        say("220 test")
        to = ""
        while line := self.rfile.readline().decode().strip():
            word = line.split()[0].upper()
            if word == "EHLO":
                say("250-test")
                say("250 AUTH PLAIN")
            elif word == "AUTH":
                Smtp.login = base64.b64decode(line.split()[2]).decode().split("\0")[1]
                say("235 ok")
            elif word == "RCPT":
                to = line.split("<")[1].split(">")[0]
                say("550 no" if to == Smtp.refuse else "250 ok")
            elif word == "DATA":
                say("354 go")
                body = b""
                while (part := self.rfile.readline()) != b".\r\n":
                    body += part
                Smtp.got.append((to, body.decode()))
                say("250 ok")
            elif word == "QUIT":
                return say("221 bye")
            else:
                say("250 ok")


GOOD = {"txn": "TX-000001", "record": 1, "outcome": "GO", "company": "Tapti Wholesale", "vehicle": "MH19DA2278", "invoice": "SYN/26-27/2938", "bill": "181234567890", "until": "2026-12-19", "packages": 35}


@pytest.fixture
def passes(monkeypatch, tmp_path):
    def make(**env):
        m = fresh(monkeypatch, tmp_path, "suite.modules.passes", **env)
        m.stop.clear()
        m.patram_text = lambda: lambda prompt, n: "The truck MH19DA2278 with tax invoice SYN/26-27/2938 has the go-ahead. Its e-way bill is valid until 19 December 2026."
        return m
    Smtp.got, Smtp.refuse = [], ""
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Smtp)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield make, {"provider": "other", "host": "127.0.0.1", "port": server.server_address[1], "address": "desk@tapti.example", "secret": "pass-word"}
    server.shutdown()


def settled(c, n=1):
    return until(lambda: c.get("/v1/passes").json(), lambda r: r and len(r[0]["mails"]) >= n and all(m["state"] in ("sent", "kept", "failed", "stopped") for m in r[0]["mails"]))[0]


def test_each_person_gets_one_mail_and_is_told_if_it_is_withdrawn(passes):
    make, account = passes
    with TestClient(make().app) as c:
        assert c.post("/v1/account", json=account).status_code == 200 and "pass-word" not in c.get("/v1/account").text
        for role, name, mail, vehicle in (("driver", "Ravi", "ravi@x.example", "MH 19 DA 2278"), ("guard", "Gate", "gate@x.example", ""), ("owner", "Other", "other@x.example", "GJ05AB1234")):
            assert c.post("/v1/people", json={"role": role, "name": name, "email": mail, "vehicle": vehicle}).status_code == 201
        assert c.post("/v1/people", json={"role": "guard", "name": "x\r\nBcc: a@b.example", "email": "n@x.example"}).status_code == 422
        assert c.post("/v1/people", json={"role": "guard", "name": "x", "email": "a@x.example,b@x.example"}).status_code == 422
        for _ in range(3):
            c.post("/v1/passes", json=GOOD)
        p = settled(c, 2)
        time.sleep(2.5)
        assert sorted(to for to, _ in Smtp.got) == ["gate@x.example", "ravi@x.example"] and p["written"] == "patram"
        body = Smtp.got[0][1]
        assert "TX-000001" in body and "19 December 2026" in body and "181234567890" in body and "ravi@x.example" not in next(b for t, b in Smtp.got if t == "gate@x.example")
        c.post("/v1/passes", json={**GOOD, "outcome": "HOLD"})
        settled(c, 4)
        assert len(Smtp.got) == 4 and all("WITHDRAWN" in b for _, b in Smtp.got[2:]) and c.post("/v1/passes/TX-000001/send").status_code == 409


def test_a_server_with_its_own_user_name(passes):
    """Amazon SES: the login is not the address, and the mail still comes from the address."""
    make, account = passes
    with TestClient(make().app) as c:
        assert c.post("/v1/account", json={**account, "provider": "ses"}).status_code == 422
        assert c.post("/v1/account", json={**account, "provider": "ses", "user": "AKIDEXAMPLE"}).status_code == 200 and Smtp.login == "AKIDEXAMPLE"
        c.post("/v1/people", json={"role": "guard", "name": "Gate", "email": "gate@x.example"})
        c.post("/v1/passes", json=GOOD)
        assert settled(c)["mails"][0]["state"] == "sent" and "desk@tapti.example" in Smtp.got[0][1]
        c.post("/v1/account", json={**account, "secret": ""})  # back to the address as user name: the saved password does not go along
        assert not c.get("/v1/account").json()["secret_set"]


def test_cloudflare_has_one_user_name_for_everybody(passes, monkeypatch):
    make, account = passes
    m = make()
    monkeypatch.setitem(m.mail_out.PROVIDERS, "cloudflare", {**m.mail_out.PROVIDERS["cloudflare"], "host": account["host"], "port": account["port"]})
    with TestClient(m.app) as c:
        assert c.post("/v1/account", json={**account, "provider": "cloudflare"}).status_code == 200 and Smtp.login == "api_token"


def test_what_never_leaves(passes):
    make, account = passes
    with TestClient(make().app) as c:
        c.post("/v1/account", json=account)
        c.post("/v1/people", json={"role": "guard", "name": "Gate", "email": "gate@x.example"})
        for k, change in enumerate(({"outcome": "HOLD"}, {"outcome": "PERSON"}, {"until": "2026-12-17"}, {"vehicle": None}, {"arrived": "2026-12-18T09:00:00"}), 1):
            c.post("/v1/passes", json={**GOOD, **change, "txn": f"TX-{k:06d}"})
        time.sleep(3)
        assert Smtp.got == [] and all(not p["mails"] for p in c.get("/v1/passes").json())


def test_the_demo_sends_nothing_and_a_refused_address_is_shown(passes):
    make, account = passes
    with TestClient(make(SUITE_MODE="demo").app) as c:
        c.post("/v1/account", json=account)
        c.post("/v1/passes", json=GOOD)
        assert {m["state"] for m in settled(c, 4)["mails"]} == {"kept"} and Smtp.got == []


def test_a_refused_address_is_shown(passes):
    make, account = passes
    Smtp.refuse = "bad@x.example"
    with TestClient(make().app) as c:
        c.post("/v1/account", json=account)
        for a in ("bad@x.example", "good@x.example"):
            c.post("/v1/people", json={"role": "other", "name": a[:4], "email": a})
        c.post("/v1/passes", json=GOOD)
        assert {m["email"]: m["state"] for m in settled(c, 2)["mails"]} == {"bad@x.example": "failed", "good@x.example": "sent"}


# ---------------------------------------------------------------- phones
def test_a_code_joins_one_phone_and_opens_nothing_else(monkeypatch, tmp_path):
    ui = fresh(monkeypatch, tmp_path, "suite.modules.ui", SUITE_MODE="demo", SUITE_PHONE="http://192.168.1.5:8100")
    with TestClient(ui.app, client=("127.0.0.1", 5)) as desk, TestClient(ui.app, client=("192.168.1.9", 5)) as phone:
        mine = {"x-suite": "1"}
        assert phone.post("/api/demo", headers=mine).status_code == 403 and not phone.get("/api/front").json()["demo"]  # only on the computer itself
        assert phone.post("/api/phones/code", headers=mine).status_code == 401
        assert desk.post("/api/demo", headers=mine).status_code == 200
        code = desk.post("/api/phones/code", headers=mine).json()["code"]
        assert phone.post("/api/phone/join", json={"code": "0000 0000" if code != "0000 0000" else "1111 1111", "name": "Gate 1"}).status_code == 403
        key = phone.post("/api/phone/join", json={"code": code, "name": "Gate 1"}).json()["key"]
        assert phone.post("/api/phone/join", json={"code": code, "name": "Gate 2"}).status_code == 403  # once
        bear = {"Authorization": f"Bearer {key}"}
        assert phone.get("/api/trucks/v1/records", headers=bear).status_code == 401 and phone.get("/api/phones", headers={**bear, **mine}).status_code == 401
        assert phone.post("/api/phone/gate", files=[("files", ("a.jpg", jpg()))], headers=bear).status_code == 503  # past the lock; the camera is not running here
        assert phone.post("/api/phone/gate", files=[("files", ("a.jpg", jpg()))], headers={"Authorization": "Bearer x"}).status_code == 401
        desk.post("/api/phones/1/remove", headers=mine)
        assert phone.post("/api/phone/gate", files=[("files", ("a.jpg", jpg()))], headers=bear).status_code == 401
        desk.post("/api/phones/code", headers=mine)
        assert [phone.post("/api/phone/join", json={"code": "1", "name": "x"}).json()["detail"][:8] for _ in range(6)] == ["The code"] * 5 + ["There is"]


JAVA = '''
import app.g2b.phone.Sender;
import java.nio.file.*;
import java.util.*;
public class Try {
    public static void main(String[] a) throws Exception {
        for (String bad : new String[] {"http://8.8.8.8:8100", "http://u:p@127.0.0.1", "ftp://x y", "https://127.0.0.1/path"})
            try { Sender.address(bad); System.out.println("TAKEN " + bad); } catch (java.io.IOException e) { System.out.println("refused"); }
        String at = Sender.address("127.0.0.1:" + a[0]);
        String[] got = Sender.join(at, a[1], "Gate \\u0967 \\"A\\"");
        System.out.println("company " + got[1]);
        Sender.send(at, got[0], "gate", Arrays.asList(new Sender.Paper("a \\"b\\".jpg", Files.readAllBytes(Paths.get(a[2])))), "", "once");
        try { Sender.send(at, "wrong", "gate", new ArrayList<>(), "", "x"); } catch (Sender.Refused e) { System.out.println(e.status + " " + e.getMessage()); }
        System.out.println("role " + got[2] + " " + Sender.amount("\\u20b9 1,250.50"));
        Sender.enter(at, a[3], "e1", "kind", "expense", "account", "Rent", "amount", 1250.5, "way", "bank", "date", "2026-12-18");
        System.out.println(Sender.shop(at, a[3]).split("\\n")[1]);
        System.out.println(Sender.trucks(at, got[0], "MH 19 DA 2278").replace("\\n", " / "));
        try { Sender.amount("12a"); } catch (java.io.IOException e) { System.out.println("no amount"); }
    }
}'''


@pytest.mark.skipif(not shutil.which("javac"), reason="needs a JDK")
def test_the_code_of_the_app_talks_to_the_server(monkeypatch, tmp_path):
    import httpx
    import uvicorn

    ui = fresh(monkeypatch, tmp_path, "suite.modules.ui", SUITE_MODE="demo", SUITE_MODULES=json.dumps({n: f"http://{n}" for n in ("camera", "ledger", "books", "passes")}))
    asked, trip = [], {"txn": "TX-000001", "vehicle": "MH19DA2278", "outcome": "GO", "arrived": None, "until": None}
    monkeypatch.setattr(ui, "client", httpx.AsyncClient(transport=httpx.MockTransport(lambda r: asked.append(r) or httpx.Response(201, json=[trip] if r.url.path == "/v1/passes" else {"ok": True, "bills": [], "sold_today": 1, "sold_month": 2, "bills_month": 0, "to_pay": 0, "credit": 0, "on_hold": 0}))))
    server = uvicorn.Server(uvicorn.Config(ui.app, host="127.0.0.1", port=0, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    until(lambda: server.started, bool)
    port = server.servers[0].sockets[0].getsockname()[1]
    (tmp_path / "Try.java").write_text(JAVA, encoding="utf-8")
    (tmp_path / "a.jpg").write_bytes(jpg())
    subprocess.run(["javac", "-encoding", "UTF-8", "-d", str(tmp_path / "out"), str(ROOT / "mobile/src/app/g2b/phone/Sender.java"), str(tmp_path / "Try.java")], check=True, capture_output=True)
    shop, role = ui.accounts.join_phone(ui.accounts.Joining(code=ui.accounts.phone_code("shop")["code"], name="Shop"))
    code = ui.accounts.phone_code()["code"]
    r = subprocess.run(["java", "-cp", str(tmp_path / "out"), "Try", str(port), code, str(tmp_path / "a.jpg"), shop], capture_output=True, text=True, timeout=60, env={**os.environ})
    server.should_exit = True
    assert r.returncode == 0, r.stderr
    assert r.stdout.split("\n")[:5] == ["refused"] * 4 + ["company Tapti Wholesale"] and "401 This phone is not joined" in r.stdout
    assert r.stdout.splitlines()[-4:] == ["role transport 1250.5", "Sold this month: 2", "MH19DA2278 (TX-000001) / GO: the papers agree", "no amount"]
    entry = json.loads(next(x for x in asked if x.url.path == "/v1/entries").content)
    assert role == "shop" and entry["amount"] == 1250.5 and entry["account"] == "Rent" and entry["once"] == "e1"
    sent = [x for x in asked if x.url.path == "/v1/photos"]
    assert len(sent) == 1 and jpg() in sent[0].content and 'Phone Gate १ "A"' in sent[0].content.decode("utf-8", "replace")


def test_a_record_of_an_older_version_does_not_stop_the_gate_list(monkeypatch, tmp_path):
    trucks = fresh(monkeypatch, tmp_path, "suite.modules.trucks")
    old = {"outcome": "GO", "why": [], "fields": [{"field": "Invoice number", "paper": "Tax invoice", "value": "A-1"}]}
    trucks.db.run("INSERT INTO records (created, state, outcome, pages, result) VALUES ('2026-12-23T19:46:27','ready','GO',3,?)", (json.dumps(old),))
    assert trucks.gate_list() == [] and trucks.about(trucks.db.one(1))["values"]
    with pytest.raises(ValueError, match="older version"):
        trucks.kept(old)

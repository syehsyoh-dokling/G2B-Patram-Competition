"""Search outside the archive: a mail server, Google Drive and folders. The servers here are small stand-ins on this computer; no key and no model."""
import imaplib
import importlib
import io
import json
import re
import socketserver
import sys
import threading
import time
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track2"), str(ROOT)]
from suite import archive, outside  # noqa: E402

OFFICE = ROOT / "suite" / "samples" / "outside" / "office"
RATES = OFFICE / "Purchasing" / "Transport" / "Rate card Narmada Roadlines 2026.pdf"


def picture(color="white") -> bytes:
    b = io.BytesIO()
    Image.effect_noise((300, 300), 80).convert("RGB").save(b, "JPEG") if color == "noise" else Image.new("RGB", (40, 50), color).save(b, "JPEG")
    return b.getvalue()


@pytest.fixture
def inbox(monkeypatch, tmp_path):
    for k, v in {"SUITE_DATA": str(tmp_path / "data"), "SUITE_MODE": "own", "SUITE_TOKEN": "", "SUITE_SAMPLES": "", "SUITE_TODAY": "2026-12-18"}.items():
        monkeypatch.setenv(k, v)
    m = importlib.reload(sys.modules["suite.modules.inbox"]) if "suite.modules.inbox" in sys.modules else importlib.import_module("suite.modules.inbox")
    m.stop.clear()
    with TestClient(m.app) as c:
        yield c, m


# ---------------------------------------------------------------- words
def test_what_a_person_types_is_never_a_command():
    assert outside.words('price "memo\\" \r\nA1 LOGOUT') == ["price", "memo", "A1", "LOGOUT"]
    assert outside.words("What does Narmada charge for each hour of waiting?") == ["Narmada", "charge", "each", "hour", "waiting"]
    assert "'" not in "".join(outside.words("x' or name contains 'y"))
    assert outside.tries(["steel", "price", "a"]) == [["steel", "price", "a"], ["steel", "price"], ["steel"]]
    assert outside.words("the of") == ["the", "of"] and outside.words(" ") == []


# ---------------------------------------------------------------- folders
def until_read(c, i, n):
    for _ in range(100):
        s = next(x for x in c.get("/v1/sources").json()["sources"] if x["id"] == i)
        if (s["said"] or "").startswith(f"{n} "):
            return s
        time.sleep(0.05)
    raise AssertionError(s)


def test_a_folder_is_searched_by_name_and_by_the_text_in_its_pdfs(inbox, tmp_path):
    c, m = inbox
    top = tmp_path / "server"
    (top / "Purchasing" / "2026").mkdir(parents=True)
    (top / "Purchasing" / "2026" / "rates.pdf").write_bytes(RATES.read_bytes())
    (top / "Konkan_memo_31.jpg").write_bytes(picture())
    (top / "secret.txt").write_text("waiting costs")
    r = c.post("/v1/sources", json={"kind": "disk", "address": str(top), "minutes": 60})
    assert r.status_code == 201 and c.post("/v1/sources", json={"kind": "disk", "address": str(top)}).status_code == 409
    i = r.json()["id"]
    until_read(c, i, 2)
    assert c.get("/v1/search").json() == [{"id": str(i), "where": "disk", "name": str(top), "busy": None}]
    hit = c.get(f"/v1/search/{i}", params={"q": "what does waiting cost at Narmada"}).json()["hits"][0]
    assert hit["name"] == "rates.pdf" and hit["page"] == 2 and "425.00" in hit["text"] and hit["who"] == "Purchasing/2026"
    got = c.get(f"/v1/search/{i}/file", params={"key": hit["key"]})
    assert got.content == RATES.read_bytes() and got.headers["content-type"] == "application/pdf"
    assert [h["name"] for h in c.get(f"/v1/search/{i}", params={"q": "konkan memo"}).json()["hits"]] == ["Konkan_memo_31.jpg"]
    assert c.get("/v1/items").json() == []  # searching starts nothing
    # a file that went, and one that was changed
    (top / "Konkan_memo_31.jpg").unlink()
    (top / "Purchasing" / "2026" / "rates.pdf").rename(top / "old rates.pdf")
    assert c.post(f"/v1/sources/{i}/check").json()["said"].startswith("1 ")
    assert c.get(f"/v1/search/{i}", params={"q": "konkan"}).json()["hits"] == []
    assert c.get(f"/v1/search/{i}/file", params={"key": hit["key"]}).status_code in (200, 404)  # held for a moment, or gone; never another file
    c.post(f"/v1/sources/{i}/remove")
    assert c.get(f"/v1/search/{i}", params={"q": "rates"}).status_code == 404 and m.disk.rows("SELECT * FROM documents") == m.disk.rows("SELECT * FROM pieces") == []


def test_a_folder_that_cannot_be_reached_keeps_its_index(tmp_path):
    top = tmp_path / "server"
    top.mkdir()
    (top / "memo.jpg").write_bytes(picture())
    d = outside.Disk(tmp_path / "disk.db")
    d.scan(1, str(top))
    top.rename(tmp_path / "away")
    with pytest.raises(outside.OutsideError):
        d.scan(1, str(top))
    assert len(d.find(1, "memo")[0]) == 1 and d.find(2, "memo")[0] == []  # another source never sees it
    with pytest.raises(outside.OutsideError):
        d.file(1, d.find(1, "memo")[0][0]["key"])
    for key in ("../../x", "99", "-1"):
        with pytest.raises(outside.OutsideError):
            d.file(1, key)


# ---------------------------------------------------------------- email
def mail(n: int, subject: str, *files) -> bytes:
    m = EmailMessage()
    m["From"], m["Subject"], m["Date"], m["Message-ID"] = "Konkan Supplies <sales@konkan.example>", subject, f"Thu, {n:02d} Dec 2026 10:00:00 +0530", f"<{n}@x>"
    m.set_content("text")
    for name, data in files:
        m.add_attachment(data, maintype="application" if name.endswith("pdf") else "image", subtype="pdf" if name.endswith("pdf") else "jpeg", filename=name)
    return m.as_bytes()


class Imap(socketserver.StreamRequestHandler):
    mails, log, answer = {}, [], staticmethod(lambda ask: [])

    def handle(self):
        def say(*x):
            for y in x:
                self.wfile.write(y if isinstance(y, bytes) else y.encode() + b"\r\n")
        say("* OK ready")
        while line := self.rfile.readline().decode().strip():
            tag, cmd, *rest = line.split(" ", 2)
            rest, cmd = rest[0] if rest else "", cmd.upper()
            if m := re.search(r"\{(\d+)\}$", rest):  # the client sends a word that is not plain ASCII
                say("+ go on")
                line = line[:line.rindex("{")] + self.rfile.read(int(m[1])).decode()
                self.rfile.readline()
                rest = line.split(" ", 2)[2]
            self.log.append(line)
            if cmd == "CAPABILITY":
                say("* CAPABILITY IMAP4rev1")
            elif cmd == "EXAMINE":
                say("* 3 EXISTS")
            elif cmd == "UID" and rest.startswith("SEARCH"):
                say("* SEARCH " + " ".join(map(str, self.answer(rest))))
            elif cmd == "UID":
                raw = self.mails[int(rest.split()[1])]
                if "BODYSTRUCTURE" in rest:
                    say(f'* 1 FETCH (UID 1 RFC822.SIZE {len(raw)} BODYSTRUCTURE (("text" "plain" NIL){" (" + chr(34) + "image" + chr(34) + " " + chr(34) + "jpeg" + chr(34) + ")" if b"filename" in raw else ""}))')
                else:
                    say(f"* 1 FETCH (BODY[] {{{len(raw)}}}", raw, ")")
            say(f"{tag} OK done")
            if cmd == "LOGOUT":
                return


@pytest.fixture
def server(monkeypatch):
    s = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Imap)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(imaplib, "IMAP4_SSL", lambda host, port, ssl_context, timeout: imaplib.IMAP4("127.0.0.1", s.server_address[1], timeout))
    Imap.log = []
    yield Imap
    s.shutdown()
    s.server_close()


def test_a_mailbox_that_is_connected_already_can_be_searched(inbox, server):
    c, m = inbox
    server.mails = {3: mail(3, "Rates", ("rates.pdf", RATES.read_bytes())), 7: mail(7, "No paper"), 9: mail(9, "New price", ("memo.jpg", picture("noise")))}
    server.answer = staticmethod(lambda ask: [3, 7, 9] if "waiting" in ask and "zzz" not in ask else [])
    i = c.post("/v1/sources", json={"kind": "email", "provider": "gmail", "address": "p@shop.example", "secret": "right-password", "minutes": 0}).json()["id"]
    assert c.get("/v1/search").json()[0]["where"] == "email"
    x = c.get(f"/v1/search/{i}", params={"q": 'waiting "Narmada'}).json()
    assert [h["name"] for h in x["hits"]] == ["memo.jpg", "rates.pdf"] and x["read_as"] is None  # the newest first
    assert x["hits"][1]["page"] == 2 and x["hits"][1]["title"] == "Rates" and x["hits"][1]["at"][:10] == "2026-12-03"
    words = "\n".join(server.log)
    assert 'X-GM-RAW "has:attachment waiting Narmada"' in words and "EXAMINE" in words and "FETCH 7 (BODY.PEEK" not in words
    assert not any(w in words for w in ("STORE", "SELECT", "EXPUNGE", "COPY", "BODY[]"))
    assert c.get(f"/v1/search/{i}", params={"q": "waiting zzz"}).json()["read_as"] == "waiting"
    m.held.held.clear()  # after a restart the paper is fetched again, by its number
    key = x["hits"][1]["key"]
    assert c.get(f"/v1/search/{i}/file", params={"key": key}).content == RATES.read_bytes()
    assert c.get(f"/v1/search/{i}/file", params={"key": key[:-1] + ("0" if key[-1] != "0" else "1")}).status_code == 404


def test_other_mail_servers_and_hindi_words(server):
    server.mails, server.answer = {1: mail(1, "भाड़ा", ("a.jpg", picture("noise")))}, staticmethod(lambda ask: [1])
    out, _ = outside.mail_find({"provider": "zoho", "address": "a@b.in"}, "x", "सूरत rate")
    assert len(out) == 1 and any(line.endswith('SEARCH CHARSET UTF-8 TEXT "rate" TEXT सूरत') for line in server.log)


# ---------------------------------------------------------------- Google Drive
class Google:
    """As much of Google as is needed."""

    def __init__(self):
        self.asked, self.scope = [], outside.SCOPE

    def __call__(self, r: httpx.Request) -> httpx.Response:
        q = {k: v[0] for k, v in parse_qs(r.url.query.decode()).items()}
        path = r.url.path
        self.asked.append((r.method, path, q, r.content.decode("utf-8", "replace")))
        if path == "/token":
            f = {k: v[0] for k, v in parse_qs(r.content.decode()).items()}
            if f["grant_type"] == "refresh_token":
                return httpx.Response(200, json={"access_token": "short", "expires_in": 3600} if f["refresh_token"] == "lasting" else {"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "short", "refresh_token": "lasting", "scope": self.scope, "expires_in": 3600})
        assert r.method == "GET" and r.headers["authorization"] == "Bearer short" and r.url.host == "www.googleapis.com"
        if path.endswith("/about"):
            return httpx.Response(200, json={"user": {"emailAddress": "buyer@shop.example"}})
        if path.endswith("/files"):
            ask = q.get("q", "")
            if "google-apps.folder'" in ask:
                return httpx.Response(200, json={"files": [{"id": "innerfolder1"}] if "topfolder12" in ask else []})
            row = {"id": "file_1234567", "name": "Rates 2026.pdf", "mimeType": "application/pdf", "modifiedTime": "2026-12-01T10:00:00.000Z", "sha256Checksum": "ab" * 32, "webViewLink": "https://drive.google.com/file/d/1/view", "owners": [{"displayName": "Asha"}]}
            doc = {"id": "gdoc_1234567", "name": "Terms", "mimeType": outside.DOC, "webViewLink": "https://evil.example/x"}
            return httpx.Response(200, json={"files": [row, doc] if "zzz" not in ask else []})
        if q.get("alt") == "media" or path.endswith("/export"):
            return httpx.Response(200, content=RATES.read_bytes())
        return httpx.Response(200, json={"id": path.rsplit("/", 1)[-1], "name": "Terms" if "gdoc" in path else "Rates 2026.pdf", "mimeType": outside.DOC if "gdoc" in path else "application/pdf", "size": "1000"})


@pytest.fixture
def google(inbox, monkeypatch):
    c, m = inbox
    g = Google()
    monkeypatch.setattr(m, "web", lambda: httpx.Client(transport=httpx.MockTransport(g)))
    outside._tokens.clear()
    outside._inner.clear()
    return c, m, g


APP = {"client_id": "123-abc.apps.googleusercontent.com", "client_secret": "GOCSPX-secret", "back": "http://127.0.0.1:8200"}


def connect(c, folder="") -> str:
    url = c.post("/v1/google", json={**APP, "folder": folder}).json()["url"]
    q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
    assert url.startswith("https://accounts.google.com/") and q["scope"].endswith("drive.readonly") and q["redirect_uri"] == "http://127.0.0.1:8200/hooks/google" and "GOCSPX" not in url
    return q["state"]


def test_google_drive_is_connected_and_searched(google):
    c, m, g = google
    state = connect(c, "https://drive.google.com/drive/folders/topfolder12?usp=sharing")
    assert c.get("/hooks/google", params={"state": "other", "code": "x"}).status_code == 403
    assert c.get("/hooks/google", params={"state": state, "code": "once"}).status_code == 200
    assert c.get("/hooks/google", params={"state": state, "code": "once"}).status_code == 403  # good for one time
    s = c.get("/v1/sources").json()["sources"][0]
    assert s["kind"] == "drive" and "buyer@shop.example" in s["address"] and not any(x in json.dumps(s) for x in ("lasting", "GOCSPX", "short"))
    i = s["id"]
    x = c.get(f"/v1/search/{i}", params={"q": "waiting costs' or 1"}).json()["hits"]
    ask = g.asked[-1][2]["q"]
    assert "fullText contains 'waiting' and fullText contains 'costs' and fullText contains '1' and trashed=false" in ask and "'topfolder12' in parents or 'innerfolder1' in parents" in ask
    assert [(h["name"], h["who"], h["link"]) for h in x] == [("Rates 2026.pdf", "Asha", "https://drive.google.com/file/d/1/view"), ("Terms.pdf", "", None)]
    assert c.get(f"/v1/search/{i}/file", params={"key": "file_1234567"}).content == RATES.read_bytes()
    assert c.get(f"/v1/search/{i}/file", params={"key": "gdoc_1234567"}).status_code == 200 and g.asked[-1][1].endswith("/export")
    assert c.get(f"/v1/search/{i}/file", params={"key": "../about"}).status_code == 404
    assert c.get(f"/v1/search/{i}", params={"q": "zzz"}).json()["hits"] == []
    assert not any(method != "GET" for method, path, *_ in g.asked if path != "/token")  # only read


def test_google_says_no(google):
    c, m, g = google
    g.scope = "openid"
    assert "not ticked" in c.get("/hooks/google", params={"state": connect(c), "code": "x"}).json()["detail"]
    assert c.get("/hooks/google", params={"state": connect(c), "error": "access_denied"}).status_code == 422 and not c.get("/v1/sources").json()["sources"]
    assert c.post("/v1/google", json={**APP, "back": "http://evil.example"}).status_code == 422
    assert c.post("/v1/google", json={**APP, "folder": "my papers"}).status_code == 422
    g.scope = outside.SCOPE
    c.get("/hooks/google", params={"state": connect(c), "code": "x"})
    m.run("UPDATE sources SET secret=?", (json.dumps({"secret": "ended", "client_id": "a", "client_secret": "b"}),))
    r = c.get("/v1/search/1", params={"q": "rates"})
    assert r.status_code == 502 and "Connect Google Drive again" in r.json()["detail"]


# ---------------------------------------------------------------- into the archive
def test_which_folder_fits():
    firms = ["Suppliers/Konkan Supplies 27ZZZFX4208G6ZD", "Suppliers/Supplier not known"]
    assert archive.fitting(firms, "Price memo.jpg New price sales@konkan-supplies.example") == firms[0] + "/Price memos"
    assert archive.fitting(firms, "scan 27ZZZFX4208G6ZD supply_contract.pdf") == firms[0] + "/Contracts"
    assert archive.fitting(firms, "holiday.pdf") == "General/Other papers"

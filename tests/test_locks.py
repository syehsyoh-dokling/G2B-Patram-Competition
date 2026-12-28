"""What nobody may change, and the keys that anybody with the right may replace but not read. The whole list, tried on every page: suite/pages/LOG.md."""
import json
import socketserver
import threading
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException
from test_desk import Imap, fresh, inbox, ui  # noqa: F401  the fixtures
from test_trips import passes  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "suite" / "pages"


@pytest.mark.skipif(not (PAGES / "results.json").exists(), reason="not run yet")
def test_the_saved_run_over_every_page():
    x, text = json.loads((PAGES / "results.json").read_text(encoding="utf-8")), (PAGES / "LOG.md").read_text(encoding="utf-8")
    good = [r for r in x["tried"] if r["ok"]]
    assert f"**{len(good)} of {len(x['tried'])} attempts ended as they must.**" in text
    assert not [r for r in x["tried"] if r["must"] == "refused" and r["got"] != "refused"]


def test_a_weight_on_the_lorry_receipt_stays(monkeypatch, tmp_path):
    m = fresh(monkeypatch, tmp_path, "suite.modules.freight")
    read = {"transporter": "Sagar", "receipt_number": "A-1", "from_place": "Pune", "to_place": "Surat", "weight_kg": "5000", "weight": "5000 kg", "doubt": []}
    monkeypatch.setattr(m, "free", lambda i: {"read": read, "edits": None})
    monkeypatch.setattr(m, "queue", lambda i: "saved")
    monkeypatch.setattr(m, "run", lambda *a: None)
    v = {k: read[k] for k in ("transporter", "receipt_number", "from_place", "to_place")}
    with pytest.raises(HTTPException) as e:
        m.values(1, m.Values(**v, weight_kg="99000"))
    assert e.value.status_code == 409 and m.values(1, m.Values(**v, weight_kg="5000")) == "saved"
    read["doubt"] = ["weight"]
    assert m.values(1, m.Values(**v, weight_kg="99000")) == "saved"


def test_only_g2b_writes_its_own_records(ui):  # noqa: F811
    c = ui(SUITE_LOGIN="off")
    for path in ("passes/v1/passes", "transactions/v1/transactions/TX-000001/events", "freight/v1/trips/1/payment", "inbox/v1/items/1/claim"):
        assert c.post("/api/" + path, json={}).status_code == 403, path


def test_a_saved_mailbox_gets_another_password(inbox, monkeypatch):  # noqa: F811
    c, m = inbox
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Imap)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    import imaplib
    monkeypatch.setattr(imaplib, "IMAP4_SSL", lambda host, port, ssl_context, timeout: imaplib.IMAP4("127.0.0.1", server.server_address[1], timeout))
    Imap.mails, Imap.log = [], []
    i = c.post("/v1/sources", json={"kind": "email", "provider": "gmail", "address": "p@shop.example", "secret": "right-password-0001", "minutes": 0}).json()["id"]
    change = lambda **j: c.post(f"/v1/sources/{i}/change", json=j)  # noqa: E731
    shown = lambda: c.get("/v1/sources").json()["sources"][0]  # noqa: E731
    assert shown()["secret_end"].endswith("0001") and "right-password" not in c.get("/v1/sources").text
    assert change(secret="wrong-one").status_code == 422 and shown()["secret_end"].endswith("0001")  # the old one stays
    assert change(address="other@shop.example").status_code == 422  # a saved password never goes to another mailbox
    assert change(secret="right-password-0002", days=3).status_code == 200 and shown()["secret_end"].endswith("0002") and shown()["days"] == 3
    server.shutdown()


def test_the_keys_of_the_bank(monkeypatch, tmp_path):
    from suite import bank_client
    for k, v in (("AIRWALLEX_CLIENT_ID", "client-of-the-file-1111"), ("AIRWALLEX_API_KEY", "key-of-the-file-2222")):
        (tmp_path / k).write_text(v + "\n", encoding="utf-8")
    monkeypatch.setenv("G2B_KEYS", str(tmp_path))
    m, seen = fresh(monkeypatch, tmp_path, "suite.modules.payments"), []

    class Sandbox:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass

        def post(self, url, headers):
            seen.append(url)
            return httpx.Response(201 if headers["x-api-key"].startswith("good") else 401)

    monkeypatch.setattr(m.httpx, "Client", Sandbox)
    first = m.bank_keys()
    assert first["ready"] and first["kept"] == "at the start" and first["api_key"].endswith("2222") and "key-of" not in json.dumps(first)
    for bad in ({"client_id": "judge-client-3333", "api_key": "bad-key"}, {"client_id": "judge-client-3333"}):  # refused by the sandbox; the key of another client is never tried
        with pytest.raises(HTTPException):
            m.set_bank_keys(m.BankKeys(**bad))
    assert m.bank_keys() == first and len(seen) == 1
    mine = m.set_bank_keys(m.BankKeys(client_id="judge-client-3333", api_key="good-key-of-judge-4444"))
    assert mine["kept"] == "here" and mine["api_key"].endswith("4444") and bank_client.secret("AIRWALLEX_API_KEY") == "good-key-of-judge-4444"
    assert m.forget_bank_keys() == first and all("sandbox" in u for u in seen)
    with pytest.raises(ValueError):
        m.BankKeys(client_id="a", api_key="b", address="https://api.airwallex.com")


def test_only_root_sees_the_page_of_the_bank_keys():
    from suite import accounts
    assert accounts.BANK_KEYS.match("/api/payments/v1/bank") and accounts.BANK_KEYS.match("/api/payments/v1/bank/remove") and not accounts.BANK_KEYS.match("/api/payments/v1/banks")


def test_a_short_key_shows_nothing():
    from suite.common import masked
    assert masked("") == "" and masked("short-key-123") == "\u2022" * 8 and masked("a-long-key-of-many-characters").endswith("ters")

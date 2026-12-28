"""The open demo beside a G2B on the internet: what goes to it, and what never does."""
import asyncio
import sys
from pathlib import Path

import httpx
import pytest
from fastapi import Request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from suite import accounts, visitors  # noqa: E402
from suite.common import ROOT  # noqa: E402


def ask(path, method="GET", cookie="g2b_demo=KEY; g2b_session=REAL", body=b"", **more):
    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}
    head = {"cookie": cookie, "host": "g2b.example.org", "x-suite": "1", "content-length": str(len(body)), "authorization": "Bearer REAL", **more}
    return Request({"type": "http", "method": method, "path": path, "query_string": b"", "headers": [(k.encode(), v.encode()) for k, v in head.items()]}, receive)


@pytest.fixture
def seen(monkeypatch):
    got = []

    def answer(r):
        got.append(r)
        return httpx.Response(200, json={"root": str(ROOT / "suite"), "who": {"name": "Demo visitor"}}, headers={"set-cookie": "g2b_session=OTHER"})
    monkeypatch.setattr(visitors, "AT", "http://127.0.0.1:8400")
    monkeypatch.setattr(visitors, "client", httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    monkeypatch.setitem(visitors.sent, "bytes", 0)
    return got


def test_who_goes_to_the_demo(seen):
    assert visitors.wants(ask("/api/front")) and visitors.wants(ask("/api/library/v1/documents"))
    assert not visitors.wants(ask("/api/login", "POST")) and not visitors.wants(ask("/api/front", cookie="g2b_session=REAL"))


def test_nothing_of_the_real_login_goes_along_and_no_folder_comes_back(seen):
    r = asyncio.run(visitors.hand_on(ask("/api/library/v1/documents")))
    assert seen[0].headers["cookie"] == "g2b_session=KEY" and "authorization" not in seen[0].headers and "REAL" not in str(seen[0].headers)
    assert b"G2B" in r.body and ROOT.name.encode() not in r.body and "set-cookie" not in r.headers


@pytest.mark.parametrize("path", ["/api/camera/v1/folders", "/api/inbox/v1/sources", "/api/library/v1/places", "/api/library/v1/news", "/api/library/v1/documents/trucks", "/api/model", "/api/people", "/api/people/code", "/api/programs"])
def test_folders_mailboxes_and_settings_stay_closed(seen, path):
    assert asyncio.run(visitors.hand_on(ask(path, "POST"))).status_code == 403 and not seen


def test_no_large_files_and_not_too_many(seen, monkeypatch):
    big = ask("/api/trucks/v1/records", "POST", **{"content-length": "5000000"})
    assert asyncio.run(visitors.hand_on(big)).status_code == 413
    monkeypatch.setitem(visitors.sent, "bytes", visitors.ALL)
    assert asyncio.run(visitors.hand_on(ask("/api/library/v1/records", "POST", body=b"{}"))).status_code == 429 and not seen


def test_a_visitor_is_no_root():
    who = {"root": False, "parts": list(accounts.PARTS), "pays": True}
    assert accounts.may(who, "POST", "/api/inbox/v1/sources") and accounts.may(who, "GET", "/api/people") and accounts.may(who, "GET", "/api/payments/v1/bank")
    looks = {**who, "looks": True}  # the visitor of the open demo opens these pages, and changes nothing there
    for path in ("/api/people", "/api/phones", "/api/programs", "/api/model", "/api/payments/v1/bank"):
        assert not accounts.may(looks, "GET", path) and accounts.may(looks, "POST", path)
    for path in ("/api/payments/v1/auto", "/api/passes/v1/account", "/api/orders/v1/must", "/api/camera/v1/folders", "/api/people/remove", "/api/phones/code"):
        assert accounts.may(looks, "POST", path)
    assert not accounts.may(who, "POST", "/api/library/v1/records")

"""What two testers found on 28 December 2026, when they led ten purchases from the order to the payment. No network and no key."""
import asyncio
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "suite"))
from suite import visitors  # noqa: E402
from suite.modules import ui  # noqa: E402

STATIC = ROOT / "suite" / "static"
read = lambda name: (STATIC / name).read_text(encoding="utf-8")  # noqa: E731


def test_a_picture_is_asked_for_again(monkeypatch):
    """The sample company and the real one have the same addresses, so a kept picture may show the paper of the other one."""
    page = {"it": b"one"}
    monkeypatch.setitem(ui.ADDRESS, "trucks", "http://x")
    monkeypatch.setattr(ui, "client", httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=page["it"], headers={"content-type": "image/jpeg"}))))

    class Ask:
        method, query_params, state = "GET", {}, SimpleNamespace(who={"root": True, "name": "", "email": ""})

        def __init__(self, tag=""):
            self.headers = {"if-none-match": tag}

        async def body(self):
            return b""
    get = lambda tag="": asyncio.run(ui.forward("trucks", "v1/records/1/pages/1", Ask(tag)))  # noqa: E731
    tag = get().headers["etag"]
    assert get(tag).status_code == 304
    page["it"] = b"two"
    again = get(tag)
    assert again.status_code == 200 and again.body == b"two"
    assert "if-none-match" in Path(visitors.__file__).read_text(encoding="utf-8")


def test_a_purchase_that_breaks_its_order_is_never_ready(monkeypatch):
    links = [{"module": m, "record_id": 1, "status": "ok", "summary": "", "txn_id": t, "title": "", "created": "2026-12-18T10:00:00", "updated": "2026-12-18T10:00:00"} for t in ("TX-000001",) for m in ("trucks", "invoices", "books")]
    answer = {"v1/transactions": [{"txn_id": t, "created": "2026-12-18T10:00:00", "title": "", "links": links} for t in ("TX-000001", "TX-000002")], "v1/deliveries": [{"txn": "TX-000002", "stop": True, "why": ["19 on this invoice, but only 13 were ordered"]}],
              "v1/vendors": {"vendors": []}, "api/state": {"bills": []}, "v1/paid": {}}

    async def ask(module, method, path, **_):
        return SimpleNamespace(json=lambda: answer.get(path, []))
    monkeypatch.setattr(ui, "ask", ask)
    all_, held, _ = asyncio.run(ui.purchases_report("", "", "held", "", ""))
    assert {r["txn"]: r["state"] for r in all_} == {"TX-000001": "next", "TX-000002": "held"} and [r["txn"] for r in held] == ["TX-000002"]


def test_the_payment_card_answers_its_own_question():
    text = read("evidence.js")
    first = re.search(r'\{of: "whole".*?main: "([^"]+)", what: "([^"]+)"', text)
    assert first[1] == "0 of 54" and "were paid" in first[2]


def test_the_sample_diary_uses_the_words_of_the_page():
    """Other words are noted a second time when the page is opened: the diary then says that the truck came after the payment."""
    import simulate
    page = read("app.js")
    assert all(f'"{text}"' in page for _, text in simulate.SAY.values())
    source = Path(simulate.__file__).read_text(encoding="utf-8")
    assert "The invoice is right" not in source and '"Approve: invoice is in order"' in source

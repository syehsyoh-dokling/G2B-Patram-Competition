"""The waiting room: papers first, truck first, or both at once. No network and no key."""
import importlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient  # noqa: E402

from suite import pairing  # noqa: E402

NOW = datetime(2026, 12, 11, 12, 0)
A, B = "MH19DA2278", "GJ05AB1234"


def paper(i, vehicles=(A,), received="2026-12-11T08:40:00", **more):
    return {"id": i, "state": "ready", "module": "trucks", "pages": 3, "name": "Konkan", "sender": "a@b.example", "known": True, "received": received,
            "vehicles": None if vehicles is None else list(vehicles), "sure": True, "until": "2026-12-11", **more}


def truck(i, plate=A, at="2026-12-11T11:50:00", state="sure", txn=None, kind="truck"):
    return {"id": i, "state": kind, "plate": {"value": plate, "state": state}, "at": at, "source": "Gate 1", "txn": txn}


def room(papers, trucks, now=NOW, **k):
    r = pairing.room(papers, trucks, now, **k)
    return {p["id"]: p for p in r["papers"]}, {t["id"]: t for t in r["trucks"]}


@pytest.mark.parametrize("received,at", [("2026-12-10T16:00:00", "2026-12-11T11:50:00"), ("2026-12-11T11:58:00", "2026-12-11T11:10:00"), ("2026-12-11T11:50:00", "2026-12-11T11:50:00")])
def test_whoever_comes_first_they_are_joined(received, at):
    p, t = room([paper(1, received=received)], [truck(7, at=at)])
    assert p[1]["state"] == "here" and p[1]["alone"] and p[1]["trucks"][0]["id"] == 7 and t[7]["state"] == "here" and t[7]["papers"] == [1]


def test_they_wait_and_a_person_is_called_when_it_takes_too_long():
    p, t = room([paper(1)], [truck(7, B)])
    assert p[1]["state"] == "waiting" and not p[1]["alone"] and t[7]["state"] == "waiting" and t[7]["minutes"] == 10
    p, t = room([paper(1)], [truck(7, B, at="2026-12-11T11:20:00")])
    assert t[7]["state"] == "late"
    assert room([paper(1)], [], datetime(2026, 12, 11, 23, 59))[0][1]["state"] == "waiting" and room([paper(1)], [], datetime(2026, 12, 12, 0, 1))[0][1]["state"] == "late"
    assert room([paper(1, until=None)], [], datetime(2026, 12, 17))[0][1]["state"] == "waiting" and room([paper(1, until=None)], [], datetime(2026, 12, 19))[0][1]["state"] == "late"


def test_more_than_one_possibility_is_for_a_person():
    p, t = room([paper(1), paper(2)], [truck(7)])  # one truck, two sets of papers
    assert {p[1]["state"], p[2]["state"], t[7]["state"]} == {"choose"} and not p[1]["alone"] and t[7]["papers"] == [1, 2]
    p, _ = room([paper(1)], [truck(7, at="2026-12-11T09:00:00"), truck(8)])  # the same truck twice
    assert p[1]["state"] == "choose" and len(p[1]["trucks"]) == 2
    p, t = room([paper(2)], [truck(7, txn="TX-000001")])  # its picture belongs to a purchase already
    assert p[2]["state"] == "choose" and not p[2]["alone"] and p[2]["trucks"][0]["txn"] == "TX-000001" and not t


def test_a_doubtful_number_never_starts_by_itself():
    assert not room([paper(1, sure=False)], [truck(7)])[0][1]["alone"]
    p, t = room([paper(1)], [truck(7, state="doubt")])
    assert p[1]["state"] == "waiting" and t[7]["plate"] is None and t[7]["papers"] == []
    p, t = room([paper(1)], [truck(7, "MH19DA2279")])  # one sign differs: shown to a person, not joined
    assert p[1]["state"] == "waiting" and p[1]["near"] == [7] and t[7]["near"] == [1]
    assert room([paper(1, vehicles=None)], [truck(7)])[0][1]["state"] == "reading"


def test_another_trip_and_other_things_are_left_out():
    assert room([paper(1)], [truck(7, at="2026-12-10T09:00:00")])[0][1]["trucks"] == []  # yesterday's visit
    assert room([paper(1)], [truck(7, kind="again"), truck(8, kind="vehicle")]) == room([paper(1)], [])
    p, _ = room([paper(1, state="started"), paper(2, module="invoices"), paper(3, pages=4)], [])
    assert not p


def look(bill, bill2, receipt, receipt2, until2="11-12-2026"):
    given = {pairing.engine.prompt(pairing.BLOCKS[k]): v for k, v in (("e2", {"vehicle_number": bill, "valid_until": "11 Dec 2026"}), ("e5", {"vehicle_number": bill2, "valid_until": until2}),
                                                                      ("e3", {"vehicle_number": receipt}), ("e6", {"vehicle_number": receipt2}))}
    return lambda page, question, n: json.dumps(given[question])


def test_the_number_on_the_papers():
    assert pairing.read(look("MH19 DA 2278", A, A, "MHI9DA2278"), "b", "r") == {"vehicles": [A], "sure": True, "until": "2026-12-11"}
    got = pairing.read(look(A, A, B, B), "b", "r")  # the two papers differ: either truck may come, and the gate names the wrong paper
    assert got["vehicles"] == [B, A] and got["sure"]
    assert not pairing.read(look(A, "MH19DA2279", A, A), "b", "r")["sure"]
    assert pairing.read(look(None, None, "x", None, "12-12-2026"), "b", "r") == {"vehicles": [], "sure": False, "until": None}


# ---------------------------------------------------------------- the running modules
@pytest.fixture
def ui(monkeypatch, tmp_path):
    """The UI server with an inbox and a camera that are played by this test."""
    for k, v in {"SUITE_DATA": str(tmp_path), "SUITE_MODE": "demo", "SUITE_TODAY": "2026-12-18", "SUITE_TOKEN": "", "SUITE_LOGIN": "off",
                 "SUITE_MODULES": json.dumps({m: f"http://{m}" for m in ("inbox", "camera", "trucks", "transactions")})}.items():
        monkeypatch.setenv(k, v)
    for m in ("suite.accounts", "suite.modules.ui"):
        if m in sys.modules:
            importlib.reload(sys.modules[m])
    m = importlib.import_module("suite.modules.ui")
    play = {"rule": {"start": True, "known": [], "wait": True, "minutes": 30, "days": 7}, "items": [], "seen": [], "log": []}

    def answer(r):
        at, path = r.url.host, r.url.path
        play["log"].append((r.method, at, path, r.content))
        if at == "inbox":
            if path.endswith("/claim"):
                i = next(x for x in play["items"] if x["id"] == int(path.split("/")[3]))
                if i["state"] != "ready":
                    return httpx.Response(409, json={"detail": "taken"})
                i["state"] = "starting"
                return httpx.Response(200, json={**i, "order": [1, 2, 3], "channel": "email"})
            return httpx.Response(200, json={"/v1/rule": play["rule"], "/v1/items": play["items"], "/v1/due": []}.get(path, {}))
        if at == "camera":
            if path == "/v1/sightings":
                return httpx.Response(200, json=play["seen"])
            if r.method == "GET" and path.count("/") == 3:
                return httpx.Response(200, json=next(x for x in play["seen"] if x["id"] == int(path.split("/")[3])))
            return httpx.Response(200, json={})
        return httpx.Response(201, json={"id": 5} if at == "trucks" else [{"txn_id": "TX-000001"}])
    monkeypatch.setattr(m, "client", httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    with TestClient(m.app, headers={"x-suite": "1"}) as c:
        yield c, play


def sent(play, path):
    return [x for x in play["log"] if x[0] == "POST" and x[2].endswith(path)]


def test_a_known_sender_starts_when_the_truck_is_there(ui):
    c, play = ui
    play["items"] = [paper(1)]
    time.sleep(2.6)
    assert not sent(play, "/claim") and c.get("/api/waiting").json()["papers"][0]["state"] == "late"  # it is 18 December
    play["seen"] = [truck(7)]
    for _ in range(60):
        if sent(play, "/used"):
            break
        time.sleep(0.1)
    form = sent(play, "/v1/records")
    assert len(form) == 1 and b"2026-12-11" in form[0][3] and form[0][3].count(b'filename="') == 4 and b"camera_7.png" in form[0][3]  # the day of the camera, and its picture
    assert json.loads(sent(play, "/used")[0][3]) == {"txn": "TX-000001"}


def test_an_unknown_sender_or_two_sets_wait_for_a_person(ui):
    c, play = ui
    play["items"], play["seen"] = [paper(1, known=False)], [truck(7)]
    time.sleep(2.6)
    play["items"] = [paper(1), paper(2)]
    time.sleep(2.6)
    assert not sent(play, "/claim")
    play["seen"].append(truck(8, kind="vehicle"))
    assert c.post("/api/start/1", json={"module": "trucks", "sighting": 8}).status_code == 409 and not sent(play, "/claim")
    assert c.post("/api/start/1", json={"module": "trucks", "sighting": 7}).status_code == 200


def test_the_inbox_reads_the_number_and_does_not_start_it(monkeypatch, tmp_path):
    for k, v in {"SUITE_DATA": str(tmp_path), "SUITE_MODE": "own", "SUITE_SAMPLES": "1", "SUITE_TOKEN": "", "SUITE_TODAY": "2026-12-18"}.items():
        monkeypatch.setenv(k, v)
    m = importlib.reload(sys.modules["suite.modules.inbox"]) if "suite.modules.inbox" in sys.modules else importlib.import_module("suite.modules.inbox")
    m.stop.clear()
    read, kinds = look(A, A, A, A), iter(["INVOICE", "EWAY", "LORRY"] + ["OTHER"] * 20)
    m._generate = lambda page, question, n: next(kinds) if question == m.mail_in.QUESTION else read(page, question, n)
    monkeypatch.setattr(m.mail_in, "sample_letters", lambda: [("email", m.mail_in.read_email((m.mail_in.SAMPLES / "1_truck.eml").read_bytes()))])
    with TestClient(m.app) as c:
        c.post("/v1/rule", json={"start": True, "known": ["@konkan-supplies.example"]})
        c.post("/v1/sources/1/check")
        for _ in range(100):
            x = c.get("/v1/items").json()
            if x and x[0]["vehicles"] is not None:
                break
            time.sleep(0.1)
        assert x[0]["vehicles"] == [A] and x[0]["sure"] and x[0]["until"] == "2026-12-11" and x[0]["known"]
        assert c.get("/v1/due").json() == []
        c.post("/v1/rule", json={"start": True, "known": ["@konkan-supplies.example"], "wait": False})
        assert c.get("/v1/due").json() == [1]


def test_the_measured_numbers(monkeypatch, capsys):
    from suite import measure_waiting
    monkeypatch.setattr(sys, "argv", ["measure_waiting.py"])
    measure_waiting.main()
    out = capsys.readouterr().out
    assert "right 30, joined by itself but wrong 0, a person chooses 2, still waiting 8" in out and "right 483, joined by itself but wrong 0, a person chooses 21, still waiting 0" in out

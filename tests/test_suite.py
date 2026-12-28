"""The application: every module runs as a real process and is used through its HTTP API; Patram itself is not needed."""
import io
import json
import os
import random
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
FILES = {"trucks": "trucks", "invoices": "invoices", "books": "books", "payments": "payments", "bank": "bank", "inbox": "inbox", "camera": "camera", "passes": "passes", "ledger": "ledger", "library": "library", "transactions": "transactions", "patram": "patram_gate", "ui": "ui"}


def free_port() -> int:
    """By chance, so that two runs at the same time do not take the same one."""
    while True:
        port = random.SystemRandom().randint(20000, 45000)
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                pass


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    ports = {n: free_port() for n in FILES}
    url = {n: f"http://127.0.0.1:{p}" for n, p in ports.items()}
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1", "SUITE_MODE": "demo", "SUITE_LOGIN": "off", "SUITE_TOKEN": TOKEN, "SUITE_TODAY": "2026-12-18", "SUITE_SERVER": "",
           "SUITE_DATA": str(tmp_path_factory.mktemp("suite")), "PATRAM_BASE_URL": url["patram"] + "/v1", "BANK_URL": url["bank"],
           "SUITE_MODULES": json.dumps({n: u for n, u in url.items() if n != "ui"})}
    ps = {n: subprocess.Popen([sys.executable, "-m", "uvicorn", f"suite.modules.{f}:app", "--port", str(ports[n]), "--log-level", "warning"], cwd=ROOT, env=env)
          for n, f in FILES.items()}
    try:
        for n in FILES:
            for _ in range(160):
                assert ps[n].poll() is None, f"{n} did not start"
                try:
                    if httpx.get(url[n] + ("/health" if n != "ui" else "/"), timeout=1).status_code == 200:
                        break
                except httpx.HTTPError:
                    time.sleep(0.25)
        yield url, ps
    finally:
        for p in ps.values():
            p.terminate()


def picture(color="white") -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (60, 80), color).save(b, "JPEG")
    return b.getvalue()


def ui(url, method, path, **kw):
    h = {"x-suite": "1", "x-bills": "1", **kw.pop("headers", {})}
    return httpx.request(method, url["ui"] + path, headers=h, timeout=30, **kw)


def wait(url, path, states=("ready", "failed")):
    for _ in range(120):
        r = ui(url, "GET", path).json()
        if r["state"] in states:
            return r
        time.sleep(0.25)
    raise AssertionError(r)


def not_used(url):
    """The sample trucks 1, 4 and 5 carry the same three papers. A person holds the earlier ones, so that the next test may send them again; test_used_twice.py tests what happens otherwise."""
    for r in ui(url, "GET", "/api/trucks/v1/records?limit=0").json():
        if r["state"] == "ready" and (r["decision"] or r["outcome"]) == "GO":
            assert ui(url, "POST", f"/api/trucks/v1/records/{r['id']}/decision", json={"decision": "HOLD", "note": "sent again by a test"}).status_code == 200


def test_modules_need_the_token(app):
    url, _ = app
    for n, path in (("trucks", "/v1/records"), ("invoices", "/v1/records"), ("payments", "/v1/records"), ("transactions", "/v1/transactions"), ("books", "/api/state"), ("patram", "/v1/models")):
        assert httpx.get(url[n] + path).status_code == 401
        assert httpx.get(url[n] + path, headers=AUTH).status_code == 200


def test_other_web_pages_are_refused(app):
    url, _ = app
    assert httpx.post(url["ui"] + "/api/transactions/v1/transactions", json={}).status_code == 403
    assert httpx.get(url["ui"] + "/", headers={"Host": "evil.example"}).status_code == 403
    assert ui(url, "GET", "/api/patram/v1/models").status_code == 404


def test_one_id_joins_the_modules(app):
    url, _ = app
    t = ui(url, "POST", "/api/transactions/v1/transactions", json={"module": "trucks", "record_id": 901, "title": "a"})
    txn = t.json()[0]["txn_id"]
    assert t.status_code == 201 and txn.startswith("TX-")
    path = f"/api/transactions/v1/transactions/{txn}"
    assert len(ui(url, "POST", path + "/links", json={"module": "invoices", "record_id": 901}).json()) == 2
    assert ui(url, "POST", path + "/links", json={"module": "invoices", "record_id": 901}).status_code == 409  # one record, one transaction
    assert ui(url, "POST", "/api/transactions/v1/transactions/TX-999999/links", json={"module": "books", "record_id": 1}).status_code == 404
    assert ui(url, "POST", "/api/transactions/v1/status", json={"module": "trucks", "record_id": 901, "status": "ok", "summary": "Go"}).status_code == 404  # only a record that passed can be marked so
    assert ui(url, "POST", "/api/transactions/v1/status", json={"module": "trucks", "record_id": 901, "status": "stop", "summary": "Hold"}).status_code == 200
    rows = ui(url, "GET", path).json()
    assert [(r["module"], r["status"]) for r in rows] == [("trucks", "stop"), ("invoices", "running")]
    other = ui(url, "POST", "/api/transactions/v1/transactions", json={"module": "trucks", "record_id": 902}).json()[0]["txn_id"]
    assert other > txn


def test_paper_module_checks_what_it_gets(app):
    url, _ = app
    one = [("files", ("a.jpg", picture(), "image/jpeg"))]
    assert ui(url, "POST", "/api/trucks/v1/records", files=one).status_code == 422  # three pages needed
    assert ui(url, "POST", "/api/invoices/v1/records", files=[("files", ("a.pdf", b"%PDF-broken", "application/pdf"))]).status_code == 415
    assert ui(url, "GET", "/api/trucks/v1/records/777").status_code == 404


def test_unknown_paper_in_demo_fails_openly(app):
    url, _ = app
    r = ui(url, "POST", "/api/invoices/v1/records", files=[("files", ("a.jpg", picture("red"), "image/jpeg"))])
    assert r.status_code == 202
    got = wait(url, f"/api/invoices/v1/records/{r.json()['id']}")
    assert got["state"] == "failed" and got["error"] == "not in the demo"
    assert ui(url, "POST", f"/api/invoices/v1/records/{got['id']}/decision", json={"decision": "APPROVE"}).status_code == 409
    assert ui(url, "GET", f"/api/invoices/v1/records/{got['id']}/pages/1").headers["content-type"] == "image/jpeg"


@pytest.mark.skipif(not (ROOT / "suite" / "demo_answers.jsonl").exists(), reason="saved answers not recorded yet")
def test_samples_from_truck_to_books(app):
    url, _ = app
    sample = lambda f: (ROOT / "suite" / "samples" / f).read_bytes()  # noqa: E731
    got = {}
    for f, day in (("truck_4.pdf", "2026-12-11"), ("truck_1.pdf", "2026-12-11"), ("truck_2.pdf", "2026-10-10"), ("truck_3.pdf", "2026-10-14"), ("truck_5.pdf", "2026-12-11")):
        not_used(url) if f == "truck_1.pdf" else None
        i = ui(url, "POST", "/api/trucks/v1/records", files=[("files", (f, sample(f), "application/pdf"))], data={"arrived": day}).json()["id"]
        got[f] = wait(url, f"/api/trucks/v1/records/{i}")
    assert [g["outcome"] for g in got.values()] == ["GO", "GO", "HOLD", "PERSON", "HOLD"]
    assert got["truck_1.pdf"]["result"]["plate"] is None and got["truck_4.pdf"]["result"]["plate"]["state"] == "sure" and "another truck" in got["truck_5.pdf"]["result"]["note"]["text"]
    page = ui(url, "GET", f"/api/trucks/v1/records/{got['truck_1.pdf']['id']}/pages/1").content
    i = ui(url, "POST", "/api/invoices/v1/records", files=[("files", ("p.jpg", page, "image/jpeg"))]).json()["id"]
    assert wait(url, f"/api/invoices/v1/records/{i}")["outcome"] == "APPROVE"
    page = ui(url, "GET", f"/api/invoices/v1/records/{i}/pages/1").content
    b = ui(url, "POST", "/books/api/bills", files=[("files", ("p.jpg", page, "image/jpeg"))]).json()["ids"][0]
    bill = wait(url, f"/books/api/bills/{b}", ("review", "done", "failed"))
    assert bill["state"] in ("review", "done")
    v, image = bill["values"], ui(url, "GET", f"/books/api/bills/{b}/image").content
    values = {k: v[k] for k in ("supplier_name", "supplier_gstin", "invoice_number", "invoice_date")} | {"grand_total": float(v["grand_total"]), "accepted_on": "2026-12-11",
              "accepted_from": "arrival", "steps": {"trucks": "ok", "invoices": "ok", "books": "ok"}}
    send = lambda **more: ui(url, "POST", "/api/payments/v1/records", files=[("files", ("b.jpg", image, "image/jpeg"))], data={"bill": json.dumps(values), **more})  # noqa: E731
    assert send().status_code == 422  # a payment belongs to a purchase
    if bill["state"] == "review":
        assert ui(url, "POST", f"/books/api/bills/{b}/confirm").status_code == 200
    txn = ui(url, "POST", "/api/transactions/v1/transactions", json={"module": "trucks", "record_id": got["truck_1.pdf"]["id"]}).json()[0]["txn_id"]
    for m, k in (("invoices", i), ("books", b)):
        ui(url, "POST", f"/api/transactions/v1/transactions/{txn}/links", json={"module": m, "record_id": k})
    for m, k in (("trucks", got["truck_1.pdf"]["id"]), ("invoices", i), ("books", b)):
        assert ui(url, "POST", "/api/transactions/v1/status", json={"module": m, "record_id": k, "status": "ok", "summary": "passed"}).status_code == 200
    values["grand_total"] += 1
    for _ in range(120):  # first the invoice is compared with the agreed prices
        r = send(txn=txn)
        if r.status_code != 425:
            break
        time.sleep(0.5)
    assert r.status_code == 409 and "cannot be changed" in r.json()["detail"]  # another amount than in the books
    values["grand_total"] -= 1
    assert "no such purchase" in send(txn="TX-999999").json()["detail"]
    steps, values["steps"] = values["steps"], {"books": "ok"}
    assert "does not name the step Gate" in send(txn=txn).json()["detail"]  # a page cannot leave a step out
    values["steps"] = steps
    p = send(txn=txn).json()
    assert "id" in p, p
    p = wait(url, f"/api/payments/v1/records/{p['id']}")
    assert p["result"]["outcome"] == "READY" and p["result"]["due"] == "2026-12-26" and p["result"]["note"]["by"] == "patram" and "3,12,807.62" in p["result"]["note"]["text"]
    assert p["result"]["not_automatic"] == ["Automatic payment is switched off."]
    approve = lambda: ui(url, "POST", f"/api/payments/v1/records/{p['id']}/approve", json={"pay": True, "note": "seen by me"})  # noqa: E731
    assert "already" in send(txn=txn).json()["detail"]  # one purchase, one payment for its goods
    assert "no purchase" in approve().json()["detail"]
    ui(url, "POST", f"/api/transactions/v1/transactions/{txn}/links", json={"module": "payments", "record_id": p["id"]})
    r = approve()
    assert r.status_code == 200, r.text
    paid = wait(url, f"/api/payments/v1/records/{p['id']}", ("paid", "returned"))
    assert paid["state"] == "paid" and paid["reference"].startswith("SANDBOX")
    ui(url, "POST", f"/api/trucks/v1/records/{got['truck_1.pdf']['id']}/decision", json={"decision": "HOLD", "note": "looked again"})
    r = approve()
    assert r.status_code == 409 and "Gate has not passed" in r.json()["detail"]  # the gate is asked again at the release, not only when the payment is prepared
    d = ui(url, "POST", f"/api/trucks/v1/records/{got['truck_3.pdf']['id']}/decision", json={"decision": "HOLD", "note": "covered value"}).json()
    assert d["decision"] == "HOLD" and d["outcome"] == "PERSON"  # the module's own result stays


def test_a_truck_gets_a_note_with_the_repair(app):
    """Patram reads, the rules and the repair engine work, Patram writes the note (its saved answers for a sample truck)."""
    url, _ = app
    got = []
    for s in [s for s in json.loads((ROOT / "suite" / "samples" / "index.json").read_text(encoding="utf-8")) if s["module"] == "trucks"]:
        f = ROOT / "suite" / "samples" / s["file"]
        not_used(url)
        r = ui(url, "POST", "/api/trucks/v1/records", files={"files": (f.name, f.read_bytes())}, data={"arrived": s["arrived"]})
        r = wait(url, f"/api/trucks/v1/records/{r.json()['id']}")
        got.append((r["outcome"], r["result"]["note"]))
    assert all(n["by"] == "patram" and n["text"] and n["facts"] for _, n in got)
    held = [n for o, n in got if o == "HOLD"]
    assert held and all("HOLD" in n["text"] for n in held) and sum(bool(n["repairs"]) for n in held) >= 2


def test_the_day_of_arrival_counts(app):
    """The same papers: in order on the last valid day, on hold a day later. Corrected papers keep their day."""
    url, _ = app
    pdf = (ROOT / "suite" / "samples" / "truck_1.pdf").read_bytes()
    not_used(url)
    send = lambda day: ui(url, "POST", "/api/trucks/v1/records", files={"files": ("t.pdf", pdf)}, data={"arrived": day})  # noqa: E731
    got = {}
    for day in ("2026-12-11", "2026-12-12", "2026-12-14", "2026-12-09"):
        r = wait(url, f"/api/trucks/v1/records/{send(day).json()['id']}")
        assert r["arrived"] == day
        got[day] = (r["outcome"], " ".join(r["result"]["note"]["facts"]))
    assert [o for o, _ in got.values()] == ["GO", "HOLD", "HOLD", "PERSON"]
    assert "extend the validity" in got["2026-12-12"][1] and "new e-way bill" in got["2026-12-14"][1]
    assert "10 December 2026" in got["2026-12-09"][1]
    assert send("2030-01-01").status_code == 422 and send("soon").status_code == 422
    assert ui(url, "GET", "/api/health").json()["today"] == "2026-12-18"


def test_arrival_adds_to_the_faults_of_the_papers():
    import copy
    from datetime import date

    from suite import arrival
    from suite.modules import trucks

    v = {"e1.invoice_number": "A/1", "e1.invoice_date": date(2026, 12, 7), "e1.seller_gstin": "27ZZZFX4208G6ZD", "e1.buyer_gstin": "24ZZZFJ9904E4ZQ", "e1.packages": 80.0,
         "e1.grand_total": 100.0, "e2.bill_number": "305627632689", "e2.generated_date": date(2026, 12, 9), "e2.valid_until": date(2026, 12, 11), "e2.distance_km": 380.0,
         "e2.invoice_number": "A/1", "e2.invoice_date": date(2026, 12, 7), "e2.seller_gstin": "27ZZZFX4208G6ZD", "e2.buyer_gstin": "24ZZZFJ9904E4ZQ", "e2.invoice_value": 100.0,
         "e2.vehicle_number": "MH19DA2278", "e3.dispatch_date": date(2026, 12, 10), "e3.vehicle_number": "MH19DA2279", "e3.invoice_number": "A/1", "e3.bill_number": "305627632689", "e3.packages": 80.0}
    second = {"e1": "e4", "e2": "e5", "e3": "e6"}
    v |= {f"{second[k[:2]]}.{k[3:]}": x for k, x in v.items()}
    base = {"failed": ["Same vehicle on e-way bill and lorry receipt"], "flagged": [], "outcome": "HOLD"}
    before = copy.deepcopy(base)
    res = arrival.check(v, base, date(2026, 12, 12))
    f, _, fixes, ended = arrival.facts(v, res, date(2026, 12, 12))
    assert base == before and res["outcome"] == "HOLD" and ended and fixes  # both faults and both repairs are named
    assert "valid only until 11 December 2026" in " ".join(f) and "MH19DA2279" in " ".join(f)
    # a doubtful date never decides: the two looks read different days
    clean = {"failed": [], "flagged": ["Two looks agree: valid until on the e-way bill"], "outcome": "PERSON"}
    assert arrival.check(v | {"e5.valid_until": date(2026, 12, 17)}, clean, date(2026, 12, 14))["outcome"] == "PERSON"
    # a sure late arrival with another value in doubt: on hold, and the doubt is still said
    res = arrival.check(v, {"failed": [], "flagged": ["Two looks agree: packages on the lorry receipt"], "outcome": "PERSON"}, date(2026, 12, 12))
    f = arrival.facts(v, res, date(2026, 12, 12))[0]
    assert res["outcome"] == "HOLD" and len(f) == 4 and "packages" in f[3]
    assert trucks.PAPERS["2"] == "E-way bill"


def test_an_invoice_gets_a_checked_answer(app):
    """Every module ends the same way: the words are Patram's, the numbers come from the checks."""
    url, _ = app
    got = {}
    for f in sorted((ROOT / "suite" / "samples").glob("invoice_*.jpg")):
        r = ui(url, "POST", "/api/invoices/v1/records", files={"files": (f.name, f.read_bytes())})
        r = wait(url, f"/api/invoices/v1/records/{r.json()['id']}")
        got[r["outcome"]] = r["result"]["note"]
    assert set(got) == {"APPROVE", "FLAG", "REVIEW"} and all(n["by"] == "patram" for n in got.values())
    assert "3.16" in got["FLAG"]["text"] and "supplier GSTIN" in got["REVIEW"]["text"]


def test_corrected_papers_stay_in_the_same_transaction(app):
    url, _ = app
    txn = ui(url, "POST", "/api/transactions/v1/transactions", json={"module": "trucks", "record_id": 911}).json()[0]["txn_id"]
    rows = ui(url, "POST", f"/api/transactions/v1/transactions/{txn}/links", json={"module": "trucks", "record_id": 912, "title": "corrected"}).json()
    assert [r["record_id"] for r in rows] == [911, 912]


def test_the_page_has_its_files(app):
    url, _ = app
    html = ui(url, "GET", "/").text
    for f in ("app.js", "steps.js", "scene.js", "front.js", "home.js", "settings.js", "style.css", "desk.css", "first.css"):
        assert f"/static/{f}" in html and ui(url, "GET", f"/static/{f}").status_code == 200
    assert ui(url, "GET", "/static/fonts/barlow-condensed-700.woff2").content[:4] == b"wOF2"
    assert "en" in ui(url, "GET", "/books/static/text.json").json()  # the page uses the words of the books module


def test_the_books_answer_a_question(app):
    url, _ = app
    assert ui(url, "POST", "/books/api/demo").status_code == 200
    for _ in range(120):
        bills = ui(url, "GET", "/books/api/state").json()["bills"]
        if bills and all(b["state"] not in ("queued", "reading") for b in bills):
            break
        time.sleep(0.25)
    held = [b["id"] for b in bills if b.get("itc") == "blocked" and not b["doubt"]]
    n = ui(url, "POST", f"/books/api/bills/{held[0]}/note").json()
    assert n["by"] == "patram" and n["to"] in ("supplier", "owner")
    for i in held:
        ui(url, "POST", f"/books/api/bills/{i}/done")
    q = ui(url, "GET", "/books/api/examples").json()[0]
    r = ui(url, "POST", "/books/api/ask", json={"question": q}).json()
    assert r["found"] and r["steps"]
    assert ui(url, "POST", "/books/api/ask", json={"question": "Which bill has the lowest SGST of all?"}).status_code == 404  # demo: no saved answer


def test_a_letter_becomes_a_purchase(app):
    """The sample mailbox: Patram names the pages, the rules sort, the UI server starts what a known sender sent."""
    url, _ = app
    not_used(url)
    s = ui(url, "GET", "/api/inbox/v1/sources").json()["sources"]
    assert [x["kind"] for x in s] == ["sample"] and ui(url, "POST", f"/api/inbox/v1/sources/{s[0]['id']}/check").json()["new"] == 4
    ui(url, "POST", "/api/inbox/v1/rule", json={"start": True, "known": ["@konkan-supplies.example"]})

    def until(states):
        for _ in range(200):
            items = {x["id"]: x for x in ui(url, "GET", "/api/inbox/v1/items").json()}
            if len(items) == 4 and sorted(x["state"] for x in items.values()) == states and items[1]["vehicles"]:
                break
            time.sleep(0.25)
        return items
    items = until(["ready", "ready", "started", "unclear"])
    assert items[1]["state"] == "ready" and items[1]["vehicles"] == ["MH19DA2278"]  # these papers wait for their truck
    assert ui(url, "POST", "/api/camera/v1/sample").status_code == 202
    items = until(["ready", "started", "started", "unclear"])
    assert ui(url, "GET", "/api/camera/v1/sightings").json()[0]["txn"] == items[1]["txn"]
    assert [(x["module"], x["state"]) for _, x in sorted(items.items())] == [("trucks", "started"), ("invoices", "started"), ("invoices", "ready"), (None, "unclear")]
    link = ui(url, "GET", f"/api/transactions/v1/transactions/{items[1]['txn']}").json()[0]
    assert wait(url, f"/api/trucks/v1/records/{link['record_id']}")["outcome"] == "GO" and "Konkan" in link["title"]
    assert ui(url, "POST", "/api/start/1", json={}).status_code == 409  # not twice
    txn = ui(url, "POST", "/api/start/3", json={}).json()["txn_id"]
    link = ui(url, "GET", f"/api/transactions/v1/transactions/{txn}").json()[0]
    assert wait(url, f"/api/invoices/v1/records/{link['record_id']}")["outcome"] == "FLAG"


def test_one_trip_from_the_papers_to_the_payment(app):
    """The demo trip: a phone sends the papers, the go-ahead is mailed, the truck comes, and one ID leads to the payment."""
    from suite.make_trip import DAY, STRANGER, TRUCK, walk
    url, _ = app
    out = walk(url["ui"])
    assert out["kinds"] == ["Tax invoice", "E-way bill", "Lorry receipt"] and out["vehicles"] == [TRUCK]
    assert out["before"][:2] == ("GO", "ahead") and out["before"][2]["by"] == "patram"
    text, by, mails = out["mail"]
    assert by == "patram" and TRUCK in text and "19 December 2026" in text and mails == ["kept"] * 4
    assert out["after"][:3] == ("GO", DAY, TRUCK)
    assert [(at, p, s) for at, p, s, _ in out["log"]] == [(f"{DAY}T10:40:05", STRANGER, "nopapers"), (f"{DAY}T09:12:33", TRUCK, "go")] and out["log"][1][3] == [out["txn"]]
    assert out["report"]["by"] == "patram" and STRANGER in out["report"]["text"]
    assert out["invoice"] == "APPROVE" and out["books"][0] in ("done", "review") and out["payment"][:2] == ("ready", "READY")
    kinds = [k for k, _ in out["diary"]]
    assert "archive" in kinds
    assert [k for k in dict.fromkeys(kinds) if k not in ("trucks", "archive")] == ["papers", "mail", "arrival", "invoices", "books", "payments"]
    csv = ui(url, "GET", f"/api/arrivals.csv?since={DAY}&until={DAY}").text
    assert csv.count(STRANGER) == 1 and out["txn"] in csv and "09:12:33" in csv
    assert ui(url, "GET", "/api/arrivals?since=x").status_code == 422
    x = ui(url, "GET", "/api/arrivals").json()  # no choice: the days on which trucks came
    assert (x["since"], x["until"]) == (x["rows"][-1]["at"][:10], x["rows"][0]["at"][:10])


def test_a_price_that_was_not_agreed_holds_the_payment(app):
    """Track 1 files the papers, the price memo of the sample archive says less than the invoice: no payment until a person accepts it."""
    url, _ = app
    assert ui(url, "POST", "/api/library/v1/documents/samples", json={}).json()["new"] == 6
    f = ROOT / "suite" / "samples" / "invoice_4.jpg"
    i = ui(url, "POST", "/api/invoices/v1/records", files=[("files", (f.name, f.read_bytes(), "image/jpeg"))]).json()["id"]
    txn = ui(url, "POST", "/api/transactions/v1/transactions", json={"module": "invoices", "record_id": i}).json()[0]["txn_id"]
    send = lambda: ui(url, "POST", "/api/payments/v1/records", files=[("files", ("b.jpg", picture(), "image/jpeg"))], data={"bill": "{}", "txn": txn})  # noqa: E731
    assert send().status_code == 425  # not compared yet
    wait(url, f"/api/invoices/v1/records/{i}")
    for _ in range(240):
        x = ui(url, "GET", f"/api/library/v1/matches?txn={txn}&record={i}").json()
        if x["ready"] and all("name" in m["invoice"] for m in x["found"]):
            break
        time.sleep(0.25)
    assert [(m["state"], m["rate"], m["price"]) for m in x["found"] if m["state"] != "TWICE"] == [("HIGHER", 2512.35, 2450.0)]  # other tests use the same invoice
    assert (r := send()).status_code == 409 and "archive" in r.json()["detail"] and x["found"][-1]["invoice"]["name"].endswith("/Tax invoice.jpg")
    for m in x["found"]:
        ui(url, "POST", "/api/library/v1/matches/accept", json={"key": m["key"], "note": "agreed by phone"})
    assert (r := send()).status_code == 409 and "not in the books" in r.json()["detail"]  # the price is accepted; now only the books are missing
    for _ in range(40):
        if any(e["kind"] == "archive" for e in ui(url, "GET", f"/api/transactions/v1/transactions/{txn}/events").json()):
            break
        time.sleep(0.25)
    else:
        raise AssertionError("the diary does not name it")


def test_a_bill_from_the_phone_of_a_shop_reaches_the_statements(app):
    """Photo on the phone -> purchase books -> archive -> the one table -> GSTR-3B, under one ID."""
    url, _ = app
    code = ui(url, "POST", "/api/phones/code", json={"role": "shop"}).json()["code"]
    key = {"Authorization": "Bearer " + httpx.post(url["ui"] + "/api/phone/join", json={"code": code, "name": "Shop"}).json()["key"]}
    f = sorted((ROOT / "track4" / "demo" / "bills").glob("*"))[0]
    txn = httpx.post(url["ui"] + "/api/phone/bills", headers=key, files=[("files", (f.name, f.read_bytes()))], data={"key": "1"}, timeout=30).json()["ids"][0]
    bill = ui(url, "GET", f"/api/transactions/v1/transactions/{txn}").json()[0]["record_id"]
    b = wait(url, f"/books/api/bills/{bill}", ("done", "review", "failed"))
    if b["duplicate"]:  # another test has sent the same sample
        ui(url, "POST", f"/books/api/bills/{bill}/duplicate", json={"keep": True})
    for n in b["doubt"]:
        ui(url, "POST", f"/books/api/bills/{bill}/field", json={"field": n, "value": str(b["values"][n])})
    if b["state"] != "done":
        ui(url, "POST", f"/books/api/bills/{bill}/done")
    assert wait(url, f"/books/api/bills/{bill}", ("done",))["state"] == "done"
    sale = {"kind": "sale", "date": "2026-12-18", "rate": 18, "cash": 1180, "once": "s1"}
    assert httpx.post(url["ui"] + "/api/phone/entry", headers=key, json=sale).status_code == 201
    for _ in range(80):
        year = ui(url, "GET", f"/api/ledger/v1/reports/table?period={b['values']['invoice_date'][:7]}").json()["parts"][0]["rows"]
        diary = [e["text"] for e in ui(url, "GET", f"/api/transactions/v1/transactions/{txn}/events").json()]
        if any(y["c"][1] == txn for y in year) and any("filed in the archive: Suppliers/" in t for t in diary):
            break
        time.sleep(0.25)
    else:
        raise AssertionError((txn, diary))
    assert ui(url, "GET", "/api/ledger/v1/reports/gstr3b?period=2026-12").json()["parts"][0]["rows"][0]["c"][1] >= 1000
    assert "Sold today: 1,180" in httpx.get(url["ui"] + "/api/phone/shop", headers=key, timeout=30).json()["say"]
    assert ui(url, "GET", "/api/ledger/v1/reports/all/xlsx?period=2026-27").content[:2] == b"PK"


def test_one_module_down_leaves_the_rest_working(app):
    """Runs last: it stops a module."""
    url, ps = app
    for n in ("trucks", "library"):
        ps[n].terminate()
        ps[n].wait(10)
    assert ui(url, "GET", "/api/trucks/v1/records").status_code == 503
    assert ui(url, "GET", "/api/invoices/v1/records").status_code == 200
    h = ui(url, "GET", "/api/health").json()["modules"]
    assert not h["trucks"]["ok"] and not h["library"]["ok"] and h["books"]["ok"] and h["transactions"]["ok"]
    txn = ui(url, "POST", "/api/transactions/v1/transactions", json={"module": "invoices", "record_id": 991}).json()[0]["txn_id"]
    assert ui(url, "POST", "/api/payments/v1/records", files=[("files", ("b.jpg", picture(), "image/jpeg"))], data={"bill": "{}", "txn": txn}).status_code == 503  # nobody can say now whether the price was agreed

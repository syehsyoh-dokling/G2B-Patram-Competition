"""python -m pytest -q track4/tests      (no key, no GPU, no network)"""
import csv
import io
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import app as A  # noqa: E402
import bench_gpu as G  # noqa: E402
import bills as B  # noqa: E402
import books  # noqa: E402
import engine as E  # noqa: E402
import readers  # noqa: E402
import run_track4 as R  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

TODAY = date(2026, 12, 23)
SUP, BUY = "27AAPFU0939F1ZV", "27AAACR5055K1Z7"  # format examples with valid check digits
READ = {"title": "TAX INVOICE", "supplier_name": "Om Traders", "supplier_gstin": SUP, "buyer_gstin": BUY, "invoice_number": "A/12",
        "invoice_date": "05/11/2026", "place_of_supply_code": "27", "items": [[100, 5], [200, 18]], "taxable_value": 300, "cgst": 20.5,
        "sgst": 20.5, "igst": 0, "round_off": 0, "grand_total": 341, "unclear": []}
HEAD = {k: READ[k] for k in ("supplier_name", "buyer_gstin", "invoice_number", "invoice_date", "place_of_supply_code")}
TOTALS = [{"label": "Taxable Value", "amount": "300.00"}, {"label": "CGST", "amount": "20.50"}, {"label": "SGST", "amount": "20.50"},
          {"label": "Grand Total", "amount": "341.00"}]


def read(first=None, head=None, **more):
    asked = []
    answers = {"read": json.dumps({**READ, **(first or {})}), "head": json.dumps({**HEAD, **(head or {})}),
               "totals": json.dumps({"totals": TOTALS}), "items": json.dumps({"items": READ["items"]}), "gstin": "{}", **more}

    def ask(k, prompt, box=None):
        asked.append(k)
        return answers[k.split("_")[0]]

    got = B.read_bill(ask, TODAY)
    return got, {n: f["status"] for n, f in got["fields"].items()}, asked


def test_example_gstins_are_valid():
    assert E.gstin_ok(SUP) and E.gstin_ok(BUY)


def test_clean_bill_needs_two_questions_and_no_person():
    got, st, asked = read()
    assert set(st.values()) == {"ok"} and asked == ["read", "head"]
    assert got["fields"]["invoice_date"]["value"] == "2026-11-05"


def test_wrong_tax_is_found_and_read_again():
    got, st, asked = read({"cgst": 25.0})
    assert asked == ["read", "head", "totals"]
    assert got["fields"]["cgst"]["value"] == 20.5 and st["cgst"] == "ok"


def test_error_on_the_bill_itself_is_not_repaired():
    totals = json.dumps({"totals": [*TOTALS[:3], {"label": "Grand Total", "amount": "351.00"}]})
    got, st, _ = read({"grand_total": 351}, totals=totals)
    assert got["fields"]["grand_total"] == {"value": 351.0, "status": "check", "why": "total_sum", "other": None}
    assert st["cgst"] == "ok"


def test_new_grand_total_needs_two_more_looks():
    def ask(large):
        def f(k, prompt, box=None):
            return {"read": json.dumps({**READ, "grand_total": 314}), "head": json.dumps(HEAD), "totals": json.dumps({"totals": TOTALS}), "totals_3": large,
                    "items_3": json.dumps({"items": READ["items"]})}[k]
        return f

    f = B.read_bill(ask("not readable"), TODAY)["fields"]["grand_total"]  # one look alone never replaces the total
    assert (f["value"], f["status"], f["other"]) == (314, "check", 341)
    f = B.read_bill(ask(json.dumps({"totals": TOTALS})), TODAY)["fields"]["grand_total"]  # two looks, and every sum fits
    assert (f["value"], f["status"]) == (341, "ok")


def test_two_looks_differ():
    def ask(third):
        answers = {"read": READ, "head": {**HEAD, "invoice_number": "A/72"}, "head_3": {**HEAD, "invoice_number": third}}
        return lambda k, *_: json.dumps(answers[k])

    f = B.read_bill(ask("A/77"), TODAY)["fields"]["invoice_number"]  # three looks, three numbers: a person
    assert (f["status"], f["other"]) == ("check", "A/72")
    f = B.read_bill(ask("A/72"), TODAY)["fields"]["invoice_number"]  # two of three
    assert (f["status"], f["value"]) == ("ok", "A/72")


def test_the_gstin_of_the_shop_is_the_buyer():
    swapped = {"read": {**READ, "supplier_gstin": BUY, "buyer_gstin": SUP}, "head": {**HEAD, "buyer_gstin": SUP}}
    f = B.read_bill(lambda k, *_: json.dumps(swapped[k]), TODAY, own=BUY)["fields"]
    assert (f["supplier_gstin"]["value"], f["buyer_gstin"]["value"]) == (SUP, BUY)
    other = B.read_bill(lambda k, *_: json.dumps({"read": READ, "head": HEAD}[k]), TODAY, own="29AAGCB7383J1Z4")["fields"]
    assert other["buyer_gstin"]["value"] == BUY  # a bill for somebody else stays one; books.itc() puts it on hold


def test_a_gstin_is_no_bill_number():
    f = B.read_bill(lambda k, *_: json.dumps({"read": READ, "head": {**HEAD, "invoice_number": SUP}, "head_3": HEAD}[k]), TODAY)["fields"]["invoice_number"]
    assert (f["value"], f["status"]) == ("A/12", "ok")


def test_wrong_gstin_is_read_from_parts_only_with_a_valid_digit():
    bad = SUP[:-1] + "W"
    got, st, asked = read({"supplier_gstin": bad}, gstin=json.dumps({"gstins": [SUP, BUY]}))
    assert got["fields"]["supplier_gstin"]["value"] == SUP and st["supplier_gstin"] == "ok" and "gstin_top" in asked
    got, st, _ = read({"supplier_gstin": bad})
    assert st["supplier_gstin"] == "check"


def test_missing_values_are_not_guessed():
    got, st, _ = read({"taxable_value": 0, "cgst": 0, "sgst": 0, "grand_total": 0}, totals="{}")
    assert st["grand_total"] == "unread" and st["taxable_value"] == "unread" and st["cgst"] == "unread"


def test_unusable_answers_accept_nothing():
    got = B.read_bill(lambda *a: "I cannot help", TODAY)
    assert not got["readable"] and {f["status"] for f in got["fields"].values()} == {"unread"}


def test_patrams_illegible_mark_is_not_a_value():
    mark = "<ILLEGIBLE_COMPLETE></ILLEGIBLE_COMPLETE>"
    _, st, _ = read({"supplier_gstin": mark, "invoice_number": mark}, head={"invoice_number": mark})
    assert st["supplier_gstin"] == st["invoice_number"] == "unread"


def test_odd_types_do_not_crash():
    for v in ([], {}, "x", 5, True, [[None]], [["a", "b", "c"]]):
        B.read_bill(lambda k, *a: json.dumps({x: v for x in READ}), TODAY)


def test_tidy_drops_only_repeated_totals():
    v = {"taxable_value": 300.0, "cgst": 20.5, "sgst": 20.5, "igst": 0.0, "round_off": 0.0, "grand_total": 341.0}
    assert B.tidy([[100.0, 5.0], [200.0, 18.0], [300.0, None], [20.5, None]], v) == [[100.0, 5.0], [200.0, 18.0]]
    assert len(B.tidy([[100.0, 5.0], [200.0, 18.0], [50.0, 5.0]], v)) == 3


def test_split_by_rate():
    v = B.values(read()[0])
    split, problem = B.rate_split(v, [[100.0, 5.0], [200.0, 18.0]])
    assert problem is None and split == [{"rate": 5.0, "taxable": 100.0, "tax": 5.0}, {"rate": 18.0, "taxable": 200.0, "tax": 36.0}]
    assert B.rate_split({**v, "cgst": 27.0, "sgst": 27.0}, [[300.0, None]])[0] == [{"rate": 18.0, "taxable": 300.0, "tax": 54.0}]
    assert B.rate_split({**v, "cgst": 21.0, "sgst": 21.0}, [[300.0, None]])[1] == "rate_illegal"


def bill(i=1, **v):
    got = read()[0]
    return {"id": i, "values": {**B.values(got), **v}, "items": got["items"], "itc": "claim", "itc_why": []}


def why(title="TAX INVOICE", own="", dup=False, today=TODAY, **v):
    b = bill(**v)
    return books.itc(b["values"], b["items"], title, today, own, dup)


def test_input_tax_credit():
    assert why() == ("claim", [])
    assert why(supplier_gstin=SUP[:-1] + "W") == ("blocked", ["supplier_gstin"])
    assert why(cgst=0.0, sgst=0.0, igst=41.0) == ("blocked", ["tax_type"])
    assert why(buyer_gstin=None) == ("blocked", ["no_buyer_gstin"])
    assert why(own=SUP) == ("blocked", ["not_your_gstin"])
    assert why(title="BILL OF SUPPLY") == ("blocked", ["not_tax_invoice"])
    assert why(dup=True) == ("blocked", ["duplicate"])
    assert why(today=date(2027, 11, 30)) == ("claim", []) and why(today=date(2027, 12, 1)) == ("blocked", ["too_late"])


def test_duplicates():
    v = bill()["values"]
    other = [{"id": 7, "digest": "x", "values": {**v, "invoice_number": "a 12"}}]
    assert books.duplicate_of(v, "y", other) == (7, "duplicate")
    assert books.duplicate_of({**v, "invoice_number": "B9"}, "y", other) == (7, "maybe")
    assert books.duplicate_of({**v, "invoice_number": "B9", "grand_total": 5.0}, "y", other) == (None, None)
    assert books.duplicate_of({**v, "supplier_gstin": BUY}, "x", other) == (7, "duplicate")
    shop = {**v, "supplier_gstin": None, "supplier_name": "Ram Kirana Store"}  # no GSTIN: the name with the number, or with the day and the total, is a hint
    mine = [{"id": 8, "digest": "x", "values": {**shop, "supplier_name": "RAM KIRANA STORE", "invoice_number": "a 12"}}]
    assert books.duplicate_of(shop, "y", mine) == books.duplicate_of({**shop, "invoice_number": "B9"}, "y", mine) == books.duplicate_of({**shop, "supplier_gstin": BUY}, "y", mine) == (8, "maybe")
    assert books.duplicate_of({**shop, "supplier_name": "Another shop"}, "y", mine) == books.duplicate_of({**shop, "supplier_name": None}, "y", mine) == books.duplicate_of({**shop, "invoice_number": "B9", "grand_total": 5.0}, "y", mine) == (None, None)


def test_register_and_csv():
    reg = books.register([bill(1), {**bill(2, supplier_name="=HYPERLINK(1)"), "itc": "blocked", "itc_why": ["tax_type"]}])
    assert [(g["month"], g["rate"], g["taxable"], g["claim"], g["hold"]) for g in reg["groups"]] == [
        ("2026-11", 5.0, 200, 5.0, 5.0), ("2026-11", 18.0, 400, 36.0, 36.0)]
    rows = list(csv.DictReader(io.StringIO(books.to_csv(reg, {}))))
    assert len(rows) == 4 and rows[2]["Supplier"].startswith("'=")


@pytest.mark.parametrize("extra", [{}, {"round_off": 0.4, "grand_total": 341.4}, {"grand_total": 350.0}])
def test_tally_vouchers_balance(extra):
    for state in ("claim", "blocked"):
        b = {**bill(1, supplier_name="A & B <Traders>", **extra), "itc": state}
        root = ET.fromstring(books.tally_vouchers([b]))
        amounts = [float(e.findtext("AMOUNT")) for e in root.iter("LEDGERENTRIES.LIST")]
        assert abs(sum(amounts)) < 0.005 and amounts[0] > 0
        assert all((e.findtext("ISDEEMEDPOSITIVE") == "Yes") == (float(e.findtext("AMOUNT")) < 0) for e in root.iter("LEDGERENTRIES.LIST"))
        used = {e.findtext("LEDGERNAME") for e in root.iter("LEDGERENTRIES.LIST")}
        made = {e.get("NAME") for e in ET.fromstring(books.tally_masters([b])).iter("LEDGER")}
        assert used <= made and (books.HOLD in used) == (state == "blocked")


# ---- app ----
H = {"X-Bills": "1"}


@pytest.fixture
def client(tmp_path):
    app = A.create_app(tmp_path, A.make_reader("demo", ""), today=lambda: A.DEMO_DAY)
    with TestClient(app, headers=H) as c:
        yield c


def ready(c):
    for _ in range(200):
        s = c.get("/api/state").json()
        if not any(b["state"] in ("queued", "reading") for b in s["bills"]):
            return s["bills"]
        time.sleep(0.05)
    raise AssertionError("bills were not read in time")


def test_demo_from_photo_to_books(client):
    assert client.post("/api/demo").status_code == 200
    bills = ready(client)
    assert len(bills) == len(list((HERE / "demo" / "bills").iterdir())) and all(b["state"] in ("done", "review") for b in bills)
    before = client.get("/api/register").json()
    assert before["rows"] and before["waiting"] == sum(b["state"] == "review" for b in bills)
    twice = next(b for b in bills if b["duplicate"])
    assert twice["state"] == "review" and "duplicate" in twice["itc_why"]
    client.post(f"/api/bills/{twice['id']}/duplicate", json={"keep": False})
    typed = {"supplier_gstin": SUP, "buyer_gstin": BUY, "taxable_value": "100", "cgst": "9", "sgst": "9", "igst": "0", "round_off": "0", "grand_total": "118"}
    for b in ready(client):
        for _ in range(3):  # a changed value may be asked once more
            b = client.get(f"/api/bills/{b['id']}").json()
            for f in b["doubt"]:
                v = b["values"][f]
                assert client.post(f"/api/bills/{b['id']}/field", json={"field": f, "value": typed[f] if v is None else str(v)}).status_code == 200
        b = client.get(f"/api/bills/{b['id']}").json()
        if b["state"] == "review":
            assert client.post(f"/api/bills/{b['id']}/done").json()["state"] == "done"
    after = client.get("/api/register").json()
    assert after["waiting"] == 0 and len(after["rows"]) > len(before["rows"])
    assert any(r["itc"] == "blocked" for r in after["rows"])
    log = client.get("/api/corrections").json()
    assert {x["action"] for x in log} >= {"confirm", "correct", "remove"}
    assert client.get("/export/register.csv").text.count("\n") == len(after["rows"]) + 1
    for f in ("tally-ledgers.xml", "tally-vouchers.xml"):
        ET.fromstring(client.get("/export/" + f).content)


def test_typing_slip_is_asked_again(client):
    client.post("/api/demo")
    b = next(x for x in ready(client) if x["state"] == "done" and x["values"]["cgst"])
    r = client.post(f"/api/bills/{b['id']}/field", json={"field": "grand_total", "value": "12"}).json()
    assert r["fields"]["grand_total"]["status"] == "check" and r["state"] == "review"
    r = client.post(f"/api/bills/{b['id']}/field", json={"field": "grand_total", "value": str(b["values"]["grand_total"])}).json()
    assert r["state"] == "done"
    assert client.post(f"/api/bills/{b['id']}/field", json={"field": "grand_total", "value": "abc"}).status_code == 422


def test_unknown_picture_in_demo_mode_and_bad_files(client):
    buf = io.BytesIO()
    Image.new("RGB", (60, 90), "white").save(buf, "PNG")
    r = client.post("/api/bills", files=[("files", ("a.png", buf.getvalue())), ("files", ("b.png", b"not a picture"))]).json()
    assert len(r["ids"]) == 1 and r["bad"][0]["error"] == "not_an_image"
    assert ready(client)[0]["error"] == "demo_only"


def test_camera_position_is_removed():
    img, ex, buf = Image.new("RGB", (60, 90), "white"), Image.Exif(), io.BytesIO()
    ex[0x0112], ex[0x010F] = 6, "Phone"
    img.save(buf, "JPEG", exif=ex)
    data, _ = A.clean_image(buf.getvalue())
    out = Image.open(io.BytesIO(data))
    assert out.size == (90, 60) and not out.getexif()


def test_other_web_pages_cannot_use_the_app(client):
    assert client.post("/api/demo", headers={"X-Bills": ""}).status_code == 403
    assert client.get("/api/state", headers={"Host": "evil.example"}).status_code == 403


def test_page_also_works_under_another_path(tmp_path):
    from fastapi import FastAPI

    app = A.create_app(tmp_path, A.make_reader("demo", ""), today=lambda: A.DEMO_DAY)
    outer = FastAPI()
    outer.mount("/books", app)
    with TestClient(outer, headers=H) as c:
        r = c.get("/books/")
        assert r.status_code == 200 and "frame-ancestors 'self'" in r.headers["Content-Security-Policy"]
        for x in ("static/style.css", "static/app.js", "static/text.json", "api/state", "export/register.csv"):
            assert c.get("/books/" + x).status_code == 200
    for f in ("index.html", "app.js"):  # an address with a leading slash would miss /books/
        assert not re.search(r"""["'`(]/(static|api|export)""", (HERE / "static" / f).read_text(encoding="utf-8"))


def test_texts_are_complete():
    t = json.loads((HERE / "static" / "text.json").read_text(encoding="utf-8"))
    for part in t["en"]:
        assert t["en"][part].keys() == t["hi"][part].keys()
    assert set(B.FIELDS) == set(t["en"]["field"])


def test_reader_failure_is_shown_and_can_be_retried(tmp_path):
    class Broken:
        def page(self, path):
            raise ConnectionError("secret address")

    with TestClient(A.create_app(tmp_path, Broken(), today=lambda: TODAY), headers=H) as c:
        c.post("/api/demo")
        b = ready(c)[0]
        assert b["state"] == "failed" and b["error"] == "reader_error"
        assert c.post(f"/api/bills/{b['id']}/retry").status_code == 200


# ---- evaluation and GPU benchmark ----
def test_score_counts_silent_errors_and_guesses():
    gold = {"grand_total": None, "igst": 5.0, "buyer_gstin": None}
    rows = R.score_page(gold, {"grand_total": {"value": 9.0, "status": "ok"}, "igst": {"value": 6.0, "status": "check"}, "buyer_gstin": {"value": None, "status": "ok"}})
    assert [(r["right"], r["ok"]) for r in rows] == [(False, True), (False, False), (True, True)]


def test_large_photo_is_made_smaller_before_reading(tmp_path):
    Image.new("RGB", (3000, 4000), "white").save(tmp_path / "a.jpg")
    for box in (None, E.HEADER_BOX):
        w, h = Image.open(readers.prepared(tmp_path / "a.jpg", box, str(tmp_path))).size
        assert w * h <= readers.MAX_PIXELS


def test_only_the_language_model_is_quantised():
    names = ["model.vision_tower.layers.0.q_proj.weight", "model.connector.proj.weight", "model.language_model.layers.0.self_attn.q_proj.weight", "lm_head.weight"]
    assert G.modules_to_keep(names) == ["connector", "lm_head", "vision_tower"]


def test_cost_per_1000_pages():
    c = G.cost(36.0, 2, "T4")[0]
    assert c["per_1000_pages_busy_100"] == 600.0 and c["per_1000_pages_busy_25"] == 2400.0  # 36 s x 2 GPUs x 30 INR/h
    assert G.gpu_key("Tesla T4") == "T4" and G.gpu_key("NVIDIA A10G") == "A10G" and G.gpu_key("NVIDIA L40S") is None and G.cost(1, 1, None) == []


def bench(tmp_path, *args):
    src = E.ROOT / "track3" / "fresh"
    pages = tmp_path / "fresh"  # the folder name says which saved answers belong to it
    pages.mkdir(exist_ok=True)
    cases = [json.loads(x) for x in (src / "cases.jsonl").read_text(encoding="utf-8").splitlines()[:4]]
    (pages / "cases.jsonl").write_text("".join(json.dumps({**c, "image": str(src / c["image"])}) + "\n" for c in cases), encoding="utf-8")
    return subprocess.run([sys.executable, str(HERE / "bench_gpu.py"), "--fake", "--pages", str(pages), "--n", "4", "--out", str(tmp_path), *args],
                          capture_output=True, text=True, encoding="utf-8", timeout=300)


def test_bench_with_a_fake_model(tmp_path):
    r = bench(tmp_path, "--batch", "2")
    assert "FAKE MODEL" in r.stdout and r.returncode == 0, r.stderr
    doc = json.loads((tmp_path / "bench_FAKE.json").read_text(encoding="utf-8"))["runs"]
    assert set(doc) == {f"{p}/{m}" for p in G.PRECISIONS for m in ("single", "batch2")}
    s = doc["int8/single"]
    assert s["pages"] == 4 and s["p95"] >= s["p50"] > 0 and s["cost"][0]["currency"] == "INR" and s["right_minus_fp16"] == 0
    lines = (tmp_path / "bench_pages_fp16.jsonl").read_text(encoding="utf-8").count('"mode": "single"')
    bench(tmp_path, "--batch", "2")  # a second start reads nothing twice
    assert (tmp_path / "bench_pages_fp16.jsonl").read_text(encoding="utf-8").count('"mode": "single"') == lines == 4


def test_bench_stops_if_answers_do_not_end(tmp_path):
    r = bench(tmp_path, "--precisions", "fp16", "--fake-never-stops")
    assert "does not stop" in r.stdout + r.stderr and '"case_id"' not in (tmp_path / "bench_pages_fp16.jsonl").read_text(encoding="utf-8")


def test_bench_time_limit(tmp_path):
    r = bench(tmp_path, "--max-hours", "0")
    assert r.returncode != 0 and "nothing was measured" in r.stderr




def test_quantity_times_price_needs_two_looks():
    def bill():
        return {"fields": {"taxable_value": {"value": 300.0, "status": "ok", "why": None, "other": None}}}

    def ask(*texts):
        said = iter(texts)
        return lambda *_: next(said)

    right, wrong = '{"rows": [[2, 100, 0, 200], [1, 100, 0, 100]]}', '{"rows": [[2, 100, 0, 300], [1, 100, 0, 100]]}'
    assert B.check_lines(ask(right), bill())["line_errors"] == []
    assert B.check_lines(ask(wrong, right), bill())["fields"]["taxable_value"]["status"] == "ok"  # one look that fits clears the row
    assert B.check_lines(ask(wrong, wrong, right), bill())["line_errors"] == []
    b = B.check_lines(ask(wrong, wrong, wrong), bill())
    assert b["line_errors"] == [[1, 2.0, 100.0, 0.0, 300.0]] and b["fields"]["taxable_value"]["why"] == "line_math"
    assert B.check_lines(ask('{"rows": [[10, 50, 10, 450], [10, 50, 100, 400]]}'), bill())["line_errors"] == []  # discount in % or in rupees
    assert B.check_lines(ask("no table"), bill())["line_errors"] == []


def test_look_alike_bill_numbers():
    assert all(B.look_alike(x) for x in ("T1-1931", "2O24/17", "A0-55"))
    assert not any(B.look_alike(x) for x in ("TI-1931", "TI1931", "GST-1401", "SYN/26-27/738", "202526/01022", "INV10023", None))

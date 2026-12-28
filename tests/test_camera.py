"""The gate camera: what the engine photographs, what Patram's answer does with it, and a live camera. No network and no key."""
import importlib
import io
import json
import socketserver
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

import cv2
import httpx
import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient  # noqa: E402

from suite import cctv, mail_in  # noqa: E402

LINES = '{"upper_line": "MH19DA", "lower_line": "2278"}'


def yard(x=None, size=(300, 260), level=110):
    """An empty yard, or something standing at x."""
    f = np.full((360, 640, 3), level, np.uint8)
    f[::12] = level - 25
    if x is not None:
        f[80:80 + size[0], max(0, x):max(0, x + size[1])] = (30, 90, 200)
        f[100:120, max(0, x + 20):max(0, x + size[1] - 20)] = 255
    return f


def shots(frames):
    w = cctv.Watch()
    return [(k, got) for k, f in enumerate(frames) if (got := w.feed(f, k * cctv.LOOK))]


def come(size=(300, 260), stand=20, level=110):
    return [yard(x, size, level) for x in range(-250, 180, 40)] + [yard(180, size, level)] * stand + [yard(x, size, level) for x in range(180, 700, 60)] + [yard(level=level)] * 10


def test_one_picture_for_each_visit():
    got = shots([yard()] * 8 + come() + come())
    assert len(got) == 2 and all(s.why == "stopped" for _, s in got)
    x0, y0, x1, y1 = got[0][1].box
    assert abs(x0 - 180) < 40 and abs(x1 - 440) < 40 and y0 < 90


def test_a_person_an_empty_yard_or_a_lamp_takes_no_picture():
    assert not shots([yard()] * 40)
    assert not shots([yard()] * 8 + come((120, 40)))
    assert not shots([yard()] * 20 + [yard(level=25)] * 20)


def test_a_vehicle_that_only_drives_through_is_taken_too():
    got = shots([yard()] * 8 + [yard(x) for x in range(-250, 700, 60)] + [yard()] * 10)
    assert [s.why for _, s in got] == ["passed"]


def test_a_vehicle_that_fills_the_picture_is_not_a_lamp():
    near = [yard()] * 8
    for k in range(1, 13):  # it comes nearer until nothing else can be seen, and drives on
        f, h, w = yard(), 30 * k, 54 * k
        f[max(0, 180 - h // 2):180 + h // 2, max(0, 320 - w // 2):320 + w // 2] = (30, 90, 200)
        near.append(f)
    assert [s.why for _, s in shots(near + [yard()] * 10)] == ["passed"]


def test_the_yard_is_learned_again_when_the_lamp_changes_behind_a_truck():
    dark = [yard(180, level=40)] * 5 + [yard(level=40)] * 180
    assert len(shots([yard()] * 8 + come(stand=20)[:27] + dark + come(level=40))) <= 3
    w = cctv.Watch()
    for k, f in enumerate([yard()] * 8 + come(stand=20)[:27] + dark):
        w.feed(f, k * cctv.LOOK)
    n = k + 1
    assert [g.why for k, f in enumerate(come(level=40)) if (g := w.feed(f, (n + k) * cctv.LOOK))] == ["stopped"]


def test_the_words_of_patram():
    assert cctv.kind_of(" truck.") == "TRUCK" and cctv.kind_of("NONE") == "NONE" and cctv.kind_of("TRUCK or VEHICLE") is None and cctv.kind_of("") is None


@pytest.fixture
def camera(monkeypatch, tmp_path):
    for k, v in {"SUITE_DATA": str(tmp_path), "SUITE_TOKEN": "", "SUITE_TODAY": "2026-12-18"}.items():
        monkeypatch.setenv(k, v)
    m = importlib.reload(sys.modules["suite.modules.camera"]) if "suite.modules.camera" in sys.modules else importlib.import_module("suite.modules.camera")
    with TestClient(m.app) as c:
        yield c, m


def until(c, path, ok):
    for _ in range(300):
        got = c.get(path).json()
        if ok(got):
            return got
        time.sleep(0.1)
    raise AssertionError(got)


def test_from_the_recording_to_the_number(camera):
    c, m = camera
    m._generate = lambda page, question, n: "TRUCK" if question == cctv.QUESTION else LINES if "upper_line" in question else "M H 1 9 D A 2 2 7 8"
    assert c.post("/v1/sample").status_code == 202
    x = until(c, "/v1/sightings", lambda r: r and r[0]["state"] == "truck")
    assert len(x) == 1 and x[0]["plate"]["value"] == "MH19DA2278" and x[0]["at"].startswith("2026-12-11T08:51:5") and x[0]["why"] == "stopped"
    png = c.get("/v1/sightings/1/truck.png")
    assert Image.open(io.BytesIO(png.content)).height > 400 and c.get("/v1/sightings/1/secret").status_code == 404
    assert c.post("/v1/sightings/1/used", json={"txn": "TX-1"}).json()["txns"] == ["TX-1"] and c.post("/v1/sightings/1/used", json={"txn": "TX-2"}).json()["txns"] == ["TX-1", "TX-2"]  # one truck, two purchases
    assert c.post("/v1/sightings/1/aside").status_code == 409


def test_what_is_not_a_truck_has_no_number(camera):
    c, m = camera
    m._generate = lambda page, question, n: "VEHICLE" if question == cctv.QUESTION else pytest.fail("no other question")
    c.post("/v1/sample")
    assert until(c, "/v1/sightings", lambda r: r and r[0]["state"] == "vehicle")[0]["plate"] is None


def test_wrong_files_and_addresses(camera):
    c, _ = camera
    assert c.post("/v1/films", files={"file": ("a.exe", b"MZ")}).status_code == 415
    assert c.post("/v1/films", files={"file": ("a.mp4", b"x")}, data={"began": "2026-12-19T08:00"}).status_code == 422
    c.post("/v1/films", files={"file": ("a.mp4", b"not a film")}, data={"began": "2026-12-11T08:00"})
    assert until(c, "/v1/films", lambda r: r[0]["state"] in ("done", "failed"))[0]["state"] == "failed"
    for bad in ("http://192.168.1.20/x", "file:///c:/x", "rtsp://", "rtsp://user:pass@camera/x"):
        assert c.post("/v1/cameras", json={"name": "Gate", "address": bad}).status_code == 422, bad


def test_the_password_of_a_camera_is_never_shown(camera, monkeypatch):
    c, m = camera
    asked = []
    monkeypatch.setattr(cctv, "try_live", lambda url: asked.append(url) or True)
    monkeypatch.setattr(cctv, "live", lambda url, stop, say: iter(()))
    r = c.post("/v1/cameras", json={"name": "Gate 1", "address": "rtsp://10.0.0.5:554/cam/realmonitor?channel=1&subtype=0", "user": "admin", "password": "p@ss/word"})
    assert r.status_code == 201 and r.json()["password_set"] and "p@ss" not in r.text + c.get("/v1/cameras").text
    assert asked == ["rtsp://admin:p%40ss%2Fword@10.0.0.5:554/cam/realmonitor?channel=1&subtype=0"]


def test_a_live_stream_is_watched():
    """The same code as for a camera, fed over the network by a small server on this computer."""
    frames = [yard()] * 12 + come(stand=30) + [yard()] * 40

    class Stream(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=f")
            self.end_headers()
            try:
                for f in frames:
                    jpg = cv2.imencode(".jpg", f)[1].tobytes()
                    self.wfile.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpg) + jpg + b"\r\n")
                    time.sleep(0.1)
            except OSError:
                pass

        def log_message(self, *_):
            pass
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Stream)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    stop, said = threading.Event(), []
    threading.Timer(25, stop.set).start()
    got = next(cctv.live(f"http://127.0.0.1:{server.server_address[1]}/", stop, said.append), None)
    stop.set()
    server.shutdown()
    assert got and got.why == "stopped" and "Watching" in said


# ---------------------------------------------------------------- the mailbox of Outlook renews its sign-in
def test_outlook_renews_its_sign_in():
    asked = []

    def answer(r):
        asked.append((r.url.host, r.content.decode()))
        return httpx.Response(200, json={"access_token": "short", "expires_in": 3600})
    make = lambda: httpx.Client(transport=httpx.MockTransport(answer))  # noqa: E731
    app = {"client_id": "id-1", "client_secret": "s"}
    assert mail_in.access("refresh-1", app, make()) == "short" and mail_in.access("refresh-1", app, make()) == "short" and len(asked) == 1
    assert asked[0][0] == "login.microsoftonline.com" and "grant_type=refresh_token" in asked[0][1]
    assert mail_in.access("token", None) == "token"
    with pytest.raises(mail_in.MailError) as e:
        mail_in.access("refresh-2", app, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(400, json={"error": "invalid_grant"}))))
    assert "refresh-2" not in str(e.value)


def test_drawings_of_a_newsletter_are_no_papers():
    from email.message import EmailMessage
    m = EmailMessage()
    m["From"], m["Subject"] = "News <a@b.example>", "Welcome"
    m.set_content("x")
    m.add_alternative('<img src="cid:logo1"><img src="cid:photo1">', subtype="html")
    big = b"\x89PNG" + bytes(30_000)
    m.get_payload()[1].add_related(big, maintype="image", subtype="png", cid="<logo1>")
    m.get_payload()[1].add_related(b"\xff\xd8" + bytes(30_000), maintype="image", subtype="jpeg", cid="<photo1>", filename="photo.jpg")
    m.add_attachment(big, maintype="image", subtype="png", filename="bill.png")
    assert [f[0] for f in mail_in.read_email(m.as_bytes()).files] == ["photo.jpg", "bill.png"]


def test_saved_measurement():
    rows = [json.loads(x) for x in (ROOT / "suite" / "cctv_results.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 28 and sum(len(r["plates"]) for r in rows) == 18

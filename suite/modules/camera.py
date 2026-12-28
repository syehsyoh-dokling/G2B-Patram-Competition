"""Module "camera": the camera at the gate. A vehicle drives in -> the engine takes a picture by itself -> Patram says whether it is a truck and reads its plate.

Four ways in: pictures that somebody took when the gate opened (a folder that a phone or a cloud drive fills), a web address where a camera or its cloud puts pictures, a recording (for example exported from
the app of the camera), and a live camera (rtsp). Every picture is kept with its time. Only a truck
goes on: the page puts its picture beside the papers, and the module "trucks" compares them. This module decides nothing about goods or money.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated
from urllib.parse import quote, urlparse

import cv2
import numpy as np
from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from suite import cctv, folders, weblist
from suite import plate as gate
from suite.common import MAX_BYTES, ROOT, NotInDemo, data_folder, guard, masked, most, now, patram, to_images, today

FOLDER = data_folder("camera")
FILM = 40_000_000
SAMPLE, SAMPLE_BEGAN = ROOT / "suite" / "samples" / "gate_camera.webm", "2026-12-11T08:51:40"
AGAIN = 600  # seconds: the same number at the same camera is the same visit
lock, wake, stop = threading.RLock(), threading.Event(), threading.Event()
watching: dict[int, threading.Event] = {}
db = sqlite3.connect(FOLDER / "camera.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS cameras (id INTEGER PRIMARY KEY, name TEXT, address TEXT, user TEXT, password TEXT, said TEXT, since TEXT);
CREATE TABLE IF NOT EXISTS films (id INTEGER PRIMARY KEY, name TEXT, ending TEXT, began TEXT, state TEXT, said TEXT);
CREATE TABLE IF NOT EXISTS sightings (id INTEGER PRIMARY KEY, camera INTEGER, film INTEGER, source TEXT, at TEXT, second REAL, why TEXT, state TEXT, plate TEXT, txn TEXT);
CREATE TABLE IF NOT EXISTS folders (id INTEGER PRIMARY KEY, path TEXT, said TEXT, since TEXT);
CREATE TABLE IF NOT EXISTS links (id INTEGER PRIMARY KEY, name TEXT, address TEXT, said TEXT, since TEXT, looked TEXT);
CREATE TABLE IF NOT EXISTS seen (folder INTEGER, key TEXT, PRIMARY KEY (folder, key));
UPDATE films SET state='queued' WHERE state='running';
UPDATE sightings SET state='asking' WHERE state='reading';
""")
if "clock" not in {r["name"] for r in db.execute("PRAGMA table_info(sightings)")}:  # since pictures come from folders: how the time is known
    db.execute("ALTER TABLE sightings ADD COLUMN clock TEXT")
    db.commit()
_generate = None


class Folder(BaseModel):
    path: str = Field(min_length=2, max_length=300)


class Link(BaseModel):
    name: str = Field("Gate pictures", min_length=1, max_length=60)
    address: str = Field(min_length=8, max_length=300, description="https://camera.example.org/pictures.json, or a folder of a web server that lists its pictures")


class Camera(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    address: str = Field(max_length=300, description="rtsp://192.168.1.20:554/cam/realmonitor?channel=1&subtype=0")
    user: str = Field("", max_length=100)
    password: str = Field("", max_length=200, description="written, never shown")


class Txn(BaseModel):
    txn: str = Field(pattern=r"^TX-\d+$")


def run(sql: str, args=()) -> sqlite3.Cursor:
    with lock, db:
        return db.execute(sql, args)


def rows(sql: str, args=()) -> list[dict]:
    with lock:
        return [dict(r) for r in db.execute(sql, args)]


def one(table: str, i: int) -> dict:
    r = rows(f"SELECT * FROM {table} WHERE id=?", (i,))
    if not r:
        raise HTTPException(404, "not found")
    return r[0]


def shown(r: dict) -> dict:
    txns = (r["txn"] or "").split()  # one truck may bring the goods of several purchases
    return {**r, "plate": json.loads(r["plate"]) if r["plate"] else None, "txn": txns[0] if txns else None, "txns": txns}


def picture(i: int, what: str) -> Path:
    return FOLDER / f"{i:06d}_{what}"


def film_file(r: dict) -> Path:
    return FOLDER / f"film_{r['id']:06d}{r['ending']}"


# ---------------------------------------------------------------- the engine takes a picture, Patram looks at it
def keep(shot: cctv.Shot, source: str, at: datetime, camera: int | None = None, film: int | None = None, clock: str = "") -> int:
    i = run("INSERT INTO sightings (camera, film, source, at, second, why, state, clock) VALUES (?,?,?,?,?,?,'saving',?)", (camera, film, source, at.isoformat(timespec="seconds"), round(shot.at, 1), shot.why, clock)).lastrowid
    x0, y0, x1, y1 = shot.box
    marked = shot.frame.copy()
    if shot.why not in ("end", "photo"):
        cv2.rectangle(marked, (x0, y0), (x1 - 1, y1 - 1), (40, 200, 90), 4)
    cv2.imencode(".jpg", marked, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(picture(i, "camera.jpg"))
    cv2.imencode(".png", shot.frame[y0:y1, x0:x1])[1].tofile(picture(i, "truck.png"))  # without loss: the module of the truck papers sees the same pixels
    run("UPDATE sightings SET state='asking' WHERE id=?", (i,))
    wake.set()
    return i


def look(r: dict) -> None:
    global _generate
    i, plate = r["id"], None
    try:
        _generate = _generate or patram()
        kind = cctv.kind_of(_generate(picture(i, "truck.png"), cctv.QUESTION, 12))
        state = {"TRUCK": "truck", "VEHICLE": "vehicle", "NONE": "none"}.get(kind, "unclear")
        if state == "truck":
            with tempfile.TemporaryDirectory() as folder:
                plate = gate.read(_generate, picture(i, "truck.png"), Path(folder))
            if plate["state"] == "sure":
                start, end = ((datetime.fromisoformat(r["at"]) + timedelta(seconds=s)).isoformat() for s in (-AGAIN, AGAIN))  # pictures of a folder may come in any order
                if any(shown(x)["plate"]["value"] == plate["value"] for x in rows("SELECT * FROM sightings WHERE camera IS ? AND film IS ? AND id<? AND at>=? AND at<=? AND state IN ('truck','aside')", (r["camera"], r["film"], i, start, end))):
                    state = "again"
    except NotInDemo:
        state = "demo"
    except Exception as exc:  # the text of an error may hold an address
        print("camera failed:", type(exc).__name__, flush=True)
        state = "failed"
    run("UPDATE sightings SET state=?, plate=? WHERE id=?", (state, json.dumps(plate) if plate else None, i))


def view(r: dict) -> None:
    try:
        shots = cctv.look_through(str(film_file(r)))
        for s in shots:
            keep(s, r["name"], datetime.fromisoformat(r["began"]) + timedelta(seconds=s.at), film=r["id"])
        n = sum(s.why != "end" for s in shots)
        state, said = "done", f"{n} vehicle{'' if n == 1 else 's'} drove in" if n else "Nothing large drove in; the last picture was taken"
    except cctv.CameraError as exc:
        state, said = "failed", str(exc)
    except Exception as exc:
        print("film failed:", type(exc).__name__, flush=True)
        state, said = "failed", "This recording could not be read to its end"
    run("UPDATE films SET state=?, said=? WHERE id=?", (state, said, r["id"]))


def photo(name: str, data: bytes, changed: float, source: str) -> int:
    """One picture of the gate. The whole picture is shown to Patram; only a film needs the engine to find the moment."""
    at, clock = folders.taken_at(name, data, changed)
    if at.date() > today():  # the demo has a day of its own
        at = datetime.combine(today(), at.time())
    frame = cv2.cvtColor(np.asarray(to_images([(name, data)])[0]), cv2.COLOR_RGB2BGR)
    return keep(cctv.Shot(0.0, frame, (0, 0, frame.shape[1], frame.shape[0]), "photo"), source, at, clock=clock)


def look_into(f: dict) -> None:
    """New pictures and recordings of a folder. Files are only read."""
    new = bad = 0
    try:
        folder = folders.opened(f["path"])
        paths = [p for d in (folder, *(d for d in folder.iterdir() if d.is_dir() and not d.name.startswith("."))) for p in folders.files(d, folders.PICTURES | folders.FILMS)]  # and one level inside, for example one folder a day
        for p in paths:
            key = f"{p.parent.name if p.parent != folder else ''}/{folders.mark([p])}"
            if rows("SELECT 1 FROM seen WHERE folder=? AND key=?", (f["id"], key)) or not folders.complete([p]):
                continue
            try:
                film = p.suffix.lower() in folders.FILMS
                if p.stat().st_size > (FILM if film else MAX_BYTES):
                    raise ValueError("too large")
                data = p.read_bytes()
                if film:
                    add_film(p.name, p.suffix.lower(), data, folders.taken_at(p.name, b"", p.stat().st_mtime)[0].isoformat(timespec="seconds"))
                else:
                    photo(p.name, data, p.stat().st_mtime, folder.name)
                new += 1
            except (HTTPException, ValueError):
                bad += 1
            run("INSERT OR IGNORE INTO seen VALUES (?,?)", (f["id"], key))
        said = f"{new} new" + (f", {bad} could not be read" if bad else "") if new or bad else "" if f["said"] and "new" in f["said"] else "Connected" if paths else "Connected, no picture yet"
    except (folders.FolderError, OSError) as exc:
        said = str(exc) if isinstance(exc, folders.FolderError) else "The folder cannot be read"
    if said and said != f["said"]:
        run("UPDATE folders SET said=?, since=? WHERE id=?", (said, now(), f["id"]))


tries: dict[tuple, int] = {}


def look_at(f: dict) -> None:
    """New pictures of a web address. The address is only read."""
    new = bad = 0
    try:
        found = weblist.pictures(f["address"])
        have = {r["key"] for r in rows("SELECT key FROM seen WHERE folder=?", (-f["id"],))}
        if not have:  # just connected: only the newest ones are read
            for p in found[:-20]:
                run("INSERT OR IGNORE INTO seen VALUES (?,?)", (-f["id"], f"link:{p.key}"))
            found = found[-20:]
        for p in [p for p in found if f"link:{p.key}" not in have][:20]:
            key = f"link:{p.key}"
            try:
                at = datetime.fromisoformat(p.at).timestamp() if p.at else time.time()
                photo(p.name, weblist.fetch(p.address, MAX_BYTES), at, f["name"])
                new += 1
            except weblist.WebError:  # one missing picture must not hold up the others; it is tried three times
                tries[f["id"], key] = tries.get((f["id"], key), 0) + 1
                if tries[f["id"], key] < 3:
                    continue
                bad += 1
            except (HTTPException, ValueError, OSError):
                bad += 1
            tries.pop((f["id"], key), None)
            run("INSERT OR IGNORE INTO seen VALUES (?,?)", (-f["id"], key))
        said = f"{new} new" + (f", {bad} could not be read" if bad else "") if new or bad else f["said"] if f["said"] and "new" in f["said"] else "Connected"
    except weblist.WebError as exc:
        said = str(exc)
    run("UPDATE links SET said=?, since=CASE WHEN said IS ? AND ?=0 THEN since ELSE ? END, looked=? WHERE id=?", (said, said, new, now(), now(), f["id"]))


def links_loop() -> None:  # its own thread: a slow address must not hold up the pictures of the others
    while not stop.wait(4):
        for f in rows("SELECT * FROM links"):
            try:
                look_at(f)
            except Exception as exc:
                print("address of pictures:", type(exc).__name__, flush=True)


def loop() -> None:
    looked = 0.0
    while not stop.is_set():
        if time.monotonic() - looked > 5:
            for f in rows("SELECT * FROM folders"):
                look_into(f)
            looked = time.monotonic()
        for r in rows("SELECT * FROM films WHERE state='queued' ORDER BY id"):
            run("UPDATE films SET state='running' WHERE id=?", (r["id"],))
            view(r)
        for r in rows("SELECT * FROM sightings WHERE state='asking' ORDER BY id"):
            run("UPDATE sightings SET state='reading' WHERE id=?", (r["id"],))
            look(r)
        wake.wait(1)
        wake.clear()


def address(c: dict) -> str:
    u = urlparse(c["address"])
    who = f"{quote(c['user'], safe='')}:{quote(c['password'], safe='')}@" if c["user"] else ""
    return u._replace(netloc=who + u.netloc).geturl()


def watch(c: dict) -> None:
    end = watching[c["id"]] = threading.Event()

    def go():
        for s in cctv.live(address(c), end, lambda text: run("UPDATE cameras SET said=?, since=? WHERE id=?", (text, now(), c["id"]))):
            keep(s, c["name"], datetime.now(), camera=c["id"])
    threading.Thread(target=go, daemon=True).start()


def first_folder() -> None:
    """From the first start one folder is connected, even if it is empty. A person may remove it."""
    if os.environ.get("SUITE_GATE_FOLDER") and not rows("SELECT 1 FROM seen WHERE folder=0 AND key='first'"):
        path = Path(os.environ["SUITE_GATE_FOLDER"])
        path.mkdir(parents=True, exist_ok=True)
        run("INSERT INTO folders (path, said, since) VALUES (?,'Connected, no picture yet',?)", (str(path), now()))
        run("INSERT INTO seen VALUES (0,'first')")


@asynccontextmanager
async def life(_):
    first_folder()
    threading.Thread(target=loop, daemon=True).start()
    threading.Thread(target=links_loop, daemon=True).start()
    for c in rows("SELECT * FROM cameras"):
        watch(c)
    yield
    stop.set()
    wake.set()
    for e in watching.values():
        e.set()


app = guard(FastAPI(title="The camera at the gate", lifespan=life, docs_url=None, redoc_url=None))


@app.get("/health")
def health():
    return {"module": "camera", "ok": True}


# ---------------------------------------------------------------- recordings
def add_film(name: str, ending: str, data: bytes, began: str) -> dict:
    i = run("INSERT INTO films (name, ending, began, state) VALUES (?,?,?,'saving')", (name[:80], ending, began)).lastrowid
    film_file(one("films", i)).write_bytes(data)
    run("UPDATE films SET state='queued' WHERE id=?", (i,))
    wake.set()
    return one("films", i)


@app.post("/v1/films", status_code=202)
def film(file: UploadFile, began: Annotated[str, Form()] = ""):
    """A recording of the gate camera. began: when it starts, YYYY-MM-DDTHH:MM; the times of the pictures are counted from there."""
    try:
        at = datetime.fromisoformat(began) if began else datetime.combine(today(), datetime.now().time())
    except ValueError as exc:
        raise HTTPException(422, "the start of the recording must be a date and a time") from exc
    if at.date() > today():
        raise HTTPException(422, "the recording starts in the future")
    data, name = file.file.read(FILM + 1), Path(file.filename or "recording").name
    if len(data) > FILM:
        raise HTTPException(413, "the recording is larger than 40 MB: cut it, or connect the camera")
    ending = Path(name).suffix.lower()
    if ending not in (".mp4", ".webm", ".avi", ".mkv", ".mov", ".dav", ".ts"):
        raise HTTPException(415, "not a recording: mp4, webm, avi, mkv, mov, ts or dav")
    return add_film(name, ending, data, at.replace(tzinfo=None).isoformat(timespec="seconds"))


@app.post("/v1/sample", status_code=202)
def sample():
    return add_film("Sample recording", SAMPLE.suffix, SAMPLE.read_bytes(), SAMPLE_BEGAN)


@app.get("/v1/films")
def films():
    return rows("SELECT * FROM films ORDER BY id DESC LIMIT 50")


@app.get("/v1/films/{i}/file")
def film_out(i: int):
    r = one("films", i)
    return FileResponse(film_file(r), media_type={".webm": "video/webm", ".mp4": "video/mp4"}.get(r["ending"], "application/octet-stream"))


# ---------------------------------------------------------------- pictures taken at the gate
@app.get("/v1/folders")
def folder_list():
    return rows("SELECT id, path, said, since FROM folders ORDER BY id")


@app.post("/v1/folders", status_code=201)
def add_folder(f: Folder):
    try:
        path = str(folders.opened(f.path))
    except folders.FolderError as exc:
        raise HTTPException(422, str(exc)) from exc
    if rows("SELECT 1 FROM folders WHERE path=?", (path,)):
        raise HTTPException(409, "this folder is connected already")
    i = run("INSERT INTO folders (path, said, since) VALUES (?,'Connected',?)", (path, now())).lastrowid
    wake.set()
    return one("folders", i)


@app.post("/v1/folders/{i}/remove")
def remove_folder(i: int):
    """The folder itself and the pictures that were read stay."""
    one("folders", i)
    run("DELETE FROM folders WHERE id=?", (i,))
    run("DELETE FROM seen WHERE folder=?", (i,))
    return {"ok": True}


@app.get("/v1/links")
def link_list():
    return rows("SELECT id, name, address, said, since, looked FROM links ORDER BY id")


@app.post("/v1/links", status_code=201)
def add_link(x: Link):
    """A web address where the camera, or its cloud, puts its pictures. It is looked at every four seconds."""
    try:
        weblist.pictures(x.address.strip())  # an address that does not answer is not kept
    except weblist.WebError as exc:
        raise HTTPException(422, str(exc)) from exc
    if rows("SELECT 1 FROM links WHERE address=?", (x.address.strip(),)):
        raise HTTPException(409, "this address is connected already")
    i = run("INSERT INTO links (name, address, said, since) VALUES (?,?,'Connected',?)", (x.name.strip(), x.address.strip(), now())).lastrowid
    return one("links", i)


@app.post("/v1/links/{i}/remove")
def remove_link(i: int):
    """The pictures that were read stay."""
    one("links", i)
    run("DELETE FROM links WHERE id=?", (i,))
    run("DELETE FROM seen WHERE folder=?", (-i,))
    return {"ok": True}


@app.post("/v1/photos", status_code=201)
def photos(files: list[UploadFile], source: Annotated[str, Form(max_length=80)] = "Uploaded picture", key: Annotated[str, Form(max_length=80)] = ""):
    """Pictures taken when the gate was opened, from the page or from a phone. Each is also kept as it came."""
    got = [(Path(f.filename or "photo.jpg").name, f.file.read(MAX_BYTES + 1)) for f in files[:21]]
    if len(got) > 20 or any(len(d) > MAX_BYTES for _, d in got):
        raise HTTPException(413, "at most 20 pictures, each up to 20 MB")
    if key and rows("SELECT 1 FROM seen WHERE folder=0 AND key=?", (key,)):
        return {"ok": True, "ids": []}
    for x in got:
        to_images([x])  # all or none
    box, ids = FOLDER / "photos", []
    box.mkdir(exist_ok=True)
    for name, data in got:
        ids.append(i := photo(name, data, time.time(), source or "Uploaded picture"))
        (box / f"{one('sightings', i)['at'].replace(':', '').replace('T', ' ')} {i:06d}{Path(name).suffix.lower() if Path(name).suffix.lower() in folders.PICTURES else '.jpg'}").write_bytes(data)
    if key:
        run("INSERT OR IGNORE INTO seen VALUES (0,?)", (key,))
    return {"ok": True, "ids": ids}


# ---------------------------------------------------------------- live cameras
def camera_shown(c: dict) -> dict:
    return {k: c[k] for k in ("id", "name", "address", "user", "said", "since")} | {"password_set": bool(c["password"]), "secret_end": masked(c["password"])}


@app.get("/v1/cameras")
def cameras():
    return [camera_shown(c) for c in rows("SELECT * FROM cameras ORDER BY id")]


@app.post("/v1/cameras", status_code=201)
def add_camera(c: Camera):
    u = urlparse(c.address.strip())
    if u.scheme not in ("rtsp", "rtsps") or not u.hostname or not re.fullmatch(r"[!-~]+", c.address.strip()):
        raise HTTPException(422, "the address must look like rtsp://192.168.1.20:554/cam/realmonitor?channel=1&subtype=0")
    if u.username or u.password:
        raise HTTPException(422, "write the user and the password in their own fields, not in the address")
    r = {**c.model_dump(), "address": c.address.strip()}
    if not cctv.try_live(address(r)):  # a camera that does not answer is not kept
        raise HTTPException(422, "The camera does not answer. Check the address, the password, and that RTSP is switched on")
    i = run("INSERT INTO cameras (name, address, user, password, said) VALUES (?,?,?,?,'Connecting')", (r["name"], r["address"], r["user"], r["password"])).lastrowid
    watch(one("cameras", i))
    return camera_shown(one("cameras", i))


@app.post("/v1/cameras/{i}/remove")
def remove(i: int):
    """The password goes too. Pictures that were taken stay."""
    one("cameras", i)
    if i in watching:
        watching.pop(i).set()
    run("DELETE FROM cameras WHERE id=?", (i,))
    return {"ok": True}


# ---------------------------------------------------------------- what was seen
@app.get("/v1/sightings")
def sightings(limit: int = 60):
    return [shown(r) for r in rows("SELECT * FROM sightings WHERE state<>'saving' ORDER BY id DESC LIMIT ?", (most(limit),))]


@app.get("/v1/sightings/{i}")
def sighting(i: int):
    return shown(one("sightings", i))


@app.get("/v1/sightings/{i}/{what}")
def seen(i: int, what: str):
    one("sightings", i)
    if what not in ("camera.jpg", "truck.png"):
        raise HTTPException(404, "no such picture")
    return FileResponse(picture(i, what), media_type="image/jpeg" if what.endswith("jpg") else "image/png")


@app.post("/v1/sightings/{i}/used")
def used(i: int, t: Txn):
    """The purchase this truck belongs to. A truck may bring the goods of several purchases, so there can be more than one."""
    with lock:
        if t.txn not in shown(one("sightings", i))["txns"]:
            run("UPDATE sightings SET txn=TRIM(COALESCE(txn,'') || ' ' || ?) WHERE id=?", (t.txn, i))
    return shown(one("sightings", i))


@app.post("/v1/sightings/{i}/aside")
def aside(i: int):
    """A truck that needs no papers, for example one that came to fetch something."""
    if not run("UPDATE sightings SET state='aside' WHERE id=? AND state='truck' AND txn IS NULL", (i,)).rowcount:
        raise HTTPException(409, "only a truck without a purchase can be set aside")
    return shown(one("sightings", i))


@app.post("/v1/sightings/{i}/retry")
def retry(i: int):
    if not run("UPDATE sightings SET state='asking' WHERE id=? AND state='failed'", (i,)).rowcount:
        raise HTTPException(409, "only a picture without an answer can be asked again")
    wake.set()
    return shown(one("sightings", i))


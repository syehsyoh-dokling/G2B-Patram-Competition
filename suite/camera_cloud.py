"""An example of the cloud where a gate camera puts its pictures. It is another program: it knows nothing of G2B, and G2B only reads it, like any web address.

  python suite/camera_cloud.py --port 8192                                       then connect http://127.0.0.1:8192/pictures.json in G2B, Camera Setup
  python suite/camera_cloud.py --port 8192 --host camera-g2b.example.org         behind a tunnel, for https

  GET  /                  the pictures, newest first, and the button "A truck comes to the gate"
  GET  /pictures.json     {"pictures": [{"name", "url", "at"}]}
  POST /arrive            the camera takes the next picture. Nobody can upload anything: it is always one of the drawn trucks of suite/samples/cloud

The trucks are drawings (suite/truck_photo.py) and their numbers are invented.
"""
from __future__ import annotations

import argparse
import html
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

STOCK = sorted((Path(__file__).resolve().parent / "samples" / "cloud").glob("*.jpg"))
KEEP, PAUSE, MOST = 12, 8, 150  # pictures on the page; seconds between two trucks; trucks a day
PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Camera cloud, Gate 1</title>
<style>body{font:17px/1.5 system-ui,sans-serif;margin:0;background:#101820;color:#e8eef2}main{max-width:1080px;margin:0 auto;padding:32px 20px}h1{margin:0 0 6px;font-size:30px}p{max-width:70ch;color:#b7c5cf}a{color:#8fd0ff}
button{font:inherit;font-weight:600;padding:11px 20px;border:0;border-radius:6px;background:#ffc93c;color:#101820;cursor:pointer}button:disabled{opacity:.5}ul{list-style:none;padding:0;display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}
li{background:#1a2530;border-radius:6px;overflow:hidden}img{display:block;width:100%}time{display:block;padding:8px 12px;font-variant-numeric:tabular-nums}</style>
<main><h1>Camera cloud, Gate 1</h1><p>An example of the disk or cloud where the camera of a gate puts its pictures. It is not a part of G2B. G2B is connected to <a href="/pictures.json">the list of pictures</a> and reads each new one within seconds.</p>
<p><button id="come">A truck comes to the gate</button> <span id="say" role="status"></span></p><p>Then look at <b>Truck Tracking, Gate Camera</b> in the open demo of G2B. The trucks are drawings and their numbers are invented.</p><ul>ROWS</ul></main><script src="/app.js"></script></html>"""
SCRIPT = """const b = document.getElementById("come"), say = document.getElementById("say");
b.addEventListener("click", async () => { b.disabled = true; const r = await fetch("/arrive", {method: "POST"}).catch(() => null), x = r ? await r.json() : {detail: "No answer"}; if (r && r.ok) location.reload(); else { say.textContent = x.detail; setTimeout(() => { b.disabled = false; say.textContent = ""; }, 4000); } });"""


def make(hosts: set[str]) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    lock, shots, state = threading.Lock(), {}, {"next": 0, "last": 0.0, "day": None, "today": 0}  # name -> (file, time)

    def shoot(at: datetime) -> str:
        n = state["next"]
        state["next"] += 1
        name = f"gate1_{at:%Y%m%d_%H%M%S}_{n}.jpg"
        shots[name] = (STOCK[n % len(STOCK)], at)
        for old in list(shots)[:-KEEP]:
            del shots[old]
        return name

    for k in (2, 1):  # the camera was there before anybody looked
        shoot(datetime.now() - timedelta(minutes=35 * k))

    @app.middleware("http")
    async def rules(request, call_next):
        if request.url.hostname not in hosts:
            return JSONResponse({"detail": "wrong host"}, 403)
        r = await call_next(request)
        r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'"
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Cache-Control"] = "no-store"
        return r

    @app.get("/", response_class=HTMLResponse)
    def page():
        with lock:
            return PAGE.replace("ROWS", "".join(f'<li><img src="/pictures/{html.escape(n)}" alt="Truck at the gate"><time>{at:%d.%m.%Y %H:%M:%S}</time></li>' for n, (_, at) in reversed(shots.items())))

    @app.get("/app.js")
    def script():
        return HTMLResponse(SCRIPT, media_type="text/javascript")

    @app.get("/pictures.json")
    def pictures():
        with lock:
            return {"pictures": [{"name": n, "url": "/pictures/" + n, "at": at.isoformat(timespec="seconds")} for n, (_, at) in shots.items()]}

    @app.get("/pictures/{name}")
    def picture(name: str):
        with lock:
            if name not in shots:
                raise HTTPException(404, "no such picture")
            return FileResponse(shots[name][0], media_type="image/jpeg")

    @app.post("/arrive", status_code=201)
    def arrive():
        with lock:
            if time.monotonic() - state["last"] < PAUSE:
                return JSONResponse({"detail": "The gate is still closing. Try again in a few seconds"}, 429)
            if state["day"] != datetime.now().date():
                state.update(day=datetime.now().date(), today=0)
            if state["today"] >= MOST:
                return JSONResponse({"detail": "Enough trucks for today"}, 429)
            state["today"] += 1
            state["last"] = time.monotonic()
            return {"name": shoot(datetime.now())}

    return app


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8192)
    ap.add_argument("--host", action="append", default=[], help="a name under which this page may be opened, besides this computer")
    a = ap.parse_args()
    uvicorn.run(make({"127.0.0.1", "localhost", *a.host}), host="127.0.0.1", port=a.port, log_level="warning")

"""Another program, to test the key of G2B: it hands over a purchase order and asks what became of it.

  python suite/external_app.py --g2b http://127.0.0.1:8300 --port 8190
  python suite/external_app.py --g2b https://api-g2b.example.org --port 8190 --host external-g2b.example.org

It shares no code, no data and no login with G2B, only the two public calls:
  POST /api/purchase-orders        files, kind = po or contract
  GET  /api/purchase-orders/{id}   state, number, confirmed
Root makes the key in G2B under System Settings, Document Upload. This program does not keep it: it goes from the form to G2B and is forgotten.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, File, Form, Header, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse

SAMPLE = Path(__file__).resolve().parent / "samples" / "purchase_order.pdf"
MOST = 15_000_000
PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>External app: test a G2B key</title>
<style>body{font:17px/1.55 system-ui,sans-serif;max-width:720px;margin:40px auto;padding:0 20px;color:#1b2430;background:#f5f6f8}h1{font-size:30px;margin:0 0 6px}form,section{background:#fff;border:1px solid #d6dae1;border-radius:8px;padding:20px;margin:18px 0}
label{display:block;margin:0 0 14px;font-weight:600}input,select{display:block;width:100%;box-sizing:border-box;margin-top:5px;padding:10px;font:inherit;border:1px solid #9aa3b0;border-radius:6px;background:#fff}
button{font:inherit;font-weight:600;padding:10px 18px;border:0;border-radius:6px;background:#2b4c9b;color:#fff;cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:0}small{color:#5a6472;font-weight:400}</style>
<h1>External app</h1><p>This page stands for the purchasing or accounting software of a company. It is not a part of G2B. It hands a purchase order to G2B with a key, and asks whether G2B has read it.</p>
<form id="f"><label>Key of G2B <small>System Settings, Document Upload, "Make a key". It is not kept here.</small><input id="key" type="password" autocomplete="off" required placeholder="g2b_..."></label>
<label>Kind<select id="kind"><option value="po">Purchase order</option><option value="contract">Contract</option></select></label>
<label>Paper <small>Leave it empty to send our <a href="/sample.pdf">sample purchase order</a>. Test papers only.</small><input id="file" type="file" accept="application/pdf,image/*"></label><button>Send it to G2B</button></form>
<section><pre id="out" role="status">Nothing sent yet.</pre></section>
<script src="/app.js"></script></html>"""
SCRIPT = """const at = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms));
const call = async (path, body) => { const r = await fetch(path, {method: body ? "POST" : "GET", body, headers: {"x-key": at("key").value.trim()}}); return [r.status, await r.json()]; };
let turn = 0;
at("f").addEventListener("submit", async e => { e.preventDefault(); const mine = ++turn, say = t => { if (mine === turn) at("out").textContent = t; };
  try { const d = new FormData(); d.append("kind", at("kind").value); if (at("file").files[0]) d.append("file", at("file").files[0]);
    say("Sending..."); const [s, x] = await call("/send", d); if (s !== 201) return say("G2B refused it (" + s + "): " + (x.detail || "no reason given"));
    for (let k = 0; k < 60 && mine === turn; k++) { const [t, y] = await call("/state/" + x.id); say("G2B has it as number " + x.id + ".\\nAnswer " + t + ": " + JSON.stringify(y, null, 2)); if (t !== 200 || !["queued", "running"].includes(y.state)) return; await wait(3000); }
  } catch { say("G2B does not answer."); } });"""


def make(g2b: str, hosts: set[str]) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def rules(request, call_next):
        if request.url.hostname not in hosts:
            return JSONResponse({"detail": "wrong host"}, 403)
        if request.headers.get("x-forwarded-proto", "https") != "https":  # a key must not travel without encryption
            return RedirectResponse(f"https://{request.url.hostname}/", 308) if request.method == "GET" else JSONResponse({"detail": "Use https"}, 403)
        r = await call_next(request)
        r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'"
        r.headers["Cache-Control"] = "no-store"
        return r

    @app.get("/", response_class=HTMLResponse)
    def page():
        return PAGE

    @app.get("/app.js")
    def script():
        return HTMLResponse(SCRIPT, media_type="text/javascript")

    @app.get("/sample.pdf")
    def sample():
        return FileResponse(SAMPLE)

    def hand_on(way: str, path: str, key: str, **more):
        try:
            r = httpx.request(way, g2b + path, headers={"Authorization": "Bearer " + key}, timeout=60, **more)
            return JSONResponse(r.json(), r.status_code)
        except (httpx.HTTPError, ValueError, UnicodeEncodeError):
            return JSONResponse({"detail": "G2B does not answer"}, 502)

    @app.post("/send")
    def send(x_key: str = Header(max_length=200), kind: str = Form("po", pattern="^(po|contract)$"), file: UploadFile | None = File(None)):
        name, data = (file.filename or "paper", file.file.read(MOST + 1)) if file else (SAMPLE.name, SAMPLE.read_bytes())
        if len(data) > MOST:
            return JSONResponse({"detail": "the file is larger than 15 MB"}, 413)
        return hand_on("POST", "/api/purchase-orders", x_key, data={"kind": kind}, files={"files": (name, data)})

    @app.get("/state/{i}")
    def state(i: int, x_key: str = Header(max_length=200)):
        return hand_on("GET", f"/api/purchase-orders/{i}", x_key)

    return app


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--g2b", default="http://127.0.0.1:8100", help="address of the G2B that is tested")
    ap.add_argument("--port", type=int, default=8190)
    ap.add_argument("--host", action="append", default=[], help="a name under which this page may be opened, besides this computer")
    a = ap.parse_args()
    uvicorn.run(make(a.g2b.rstrip("/"), {"127.0.0.1", "localhost", *a.host}), host="127.0.0.1", port=a.port, log_level="warning")

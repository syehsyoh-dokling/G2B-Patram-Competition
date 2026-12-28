"""The button "Demo only" of a G2B on the internet: anybody may look, and nobody comes near the real company.

A second G2B runs beside the first one, in demo mode: other data (the sample papers), saved answers, no key, no mail that leaves, a bank of its own on this computer.
A visitor gets a cookie of its own, and every request with it goes to that second G2B. The visitor is no root: settings, folders, mailboxes and users can be looked at, and every change to them is refused, here and again in the demo.
"""
from __future__ import annotations

import json
import os
import re
import time

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response

from suite.common import ROOT

AT = os.environ.get("SUITE_DEMO_AT", "").rstrip("/")  # such as http://127.0.0.1:8400, set by run.py --demo-at
COOKIE = "g2b_demo"
OWN = {"/api/demo", "/api/login", "/api/join", "/api/setup"}  # these always belong to the real G2B: a person can log in while a demo is open
ONE, EACH, ALL = 4_000_000, 40_000_000, 200_000_000  # bytes: one request, one visitor in an hour, all of them in an hour, so that nobody fills the disk
CLOSED = re.compile(r"/api/(library/v1/(documents/trucks|news|places)|inbox/v1/(sources|google|rule)|camera/v1/(cameras|folders|links|films)|phones|programs|people|model|password|company)(/|$)")
sent = {"bytes": 0}
client = httpx.AsyncClient(timeout=120)


def wants(request: Request) -> bool:
    path = request.scope["path"]
    return bool(AT and request.cookies.get(COOKIE)) and path not in OWN and not path.startswith(("/static/", "/hooks/", "/api/simulations/", "/api/evidence/"))


async def enter(secure: bool) -> Response:
    try:
        r = await client.post(f"{AT}/api/demo", json={"part": "visitor"}, headers={"x-suite": "1", "host": "127.0.0.1"})
        key = r.cookies.get("g2b_session")
    except httpx.HTTPError:
        key = None
    if not key:
        raise HTTPException(503, "The demo is not running just now")
    out = JSONResponse({"ok": True})
    out.set_cookie(COOKIE, key, max_age=3600 * 2, httponly=True, samesite="strict", secure=secure)
    return out


async def hand_on(request: Request) -> Response | None:
    """-> the answer of the demo; None if this visit has ended, then the first page of the real G2B is shown"""
    path = request.scope["path"]
    if request.method not in ("GET", "HEAD"):
        if CLOSED.match(path):
            return JSONResponse({"detail": "This is closed in the open demo. On your own computer everything can be tried: see the README"}, 403)
        if not (request.headers.get("content-length") or "0").isdigit() or int(request.headers.get("content-length") or 0) > ONE or "chunked" in request.headers.get("transfer-encoding", ""):
            return JSONResponse({"detail": "The open demo takes the sample papers and small files only"}, 413)
        size, me, hour = int(request.headers.get("content-length") or 0), "visitor " + request.cookies[COOKIE], int(time.time() // 3600)
        if sent.setdefault("hour", hour) != hour:  # every hour begins anew
            sent.clear()
            sent["hour"] = hour
        if sent.get(me, 0) + size > EACH or sent.get("bytes", 0) + size > ALL:
            return JSONResponse({"detail": "The open demo has taken enough files for today"}, 429)
    h = {k: request.headers[k] for k in ("content-type", "x-suite", "x-bills", "accept", "if-none-match") if k in request.headers}
    try:
        r = await client.request(request.method, AT + path, params=request.query_params, content=await request.body(), headers={**h, "host": "127.0.0.1", "cookie": f"g2b_session={request.cookies[COOKIE]}"})
    except httpx.HTTPError:
        r = None
    if r is not None and request.method not in ("GET", "HEAD") and r.status_code != 401:  # an invented cookie takes no room from the others
        sent["bytes"], sent[me] = sent.get("bytes", 0) + size, sent.get(me, 0) + size
    if path == "/api/front" and (r is None or not (r.json() or {}).get("who")):
        return None
    if r is None:
        return JSONResponse({"detail": "The demo is not running just now"}, 503)
    body = r.content
    if "json" in r.headers.get("content-type", ""):  # no folder names of this computer
        body = body.replace(json.dumps(str(ROOT), ensure_ascii=False)[1:-1].encode(), b"G2B").replace(json.dumps(str(ROOT))[1:-1].encode(), b"G2B")
    out = Response(body, r.status_code, headers={k: r.headers[k] for k in ("content-type", "content-disposition", "content-security-policy", "x-content-type-options", "cache-control", "etag", "referrer-policy") if k in r.headers})
    if path == "/api/logout":
        out.delete_cookie(COOKIE)
    return out

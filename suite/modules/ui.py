"""The UI server: serves the page and passes its calls to the modules. The only address a browser needs.

  /                      the page
  /api/<module>/...      trucks, invoices, payments, library, transactions
  /books/...             the books module with its own page
  /api/health            state of every module
  /api/samples           sample papers (synthetic)
  /api/front, /api/login the company, the accounts (suite/accounts.py)
  /api/people            the accounts below root: who they are, which parts of the company they see; /api/join is their first login
  /api/model             where Patram runs (suite/placement.py)
  /api/start/{id}        a paper from the inbox becomes a purchase; with the rule of the inbox this happens by itself
  /api/waiting           the waiting room: papers without their truck, trucks without their papers, and who belongs together (suite/pairing.py)
  /api/arrivals          the log of the gate: each truck with day, time, plate, papers and result; as a table, as CSV, and as a short report
  /api/phones            phones with the G2B app; /api/phone/... is what the app itself may do: join with a code, hand over papers and pictures
  /api/phone/...         a phone of the transport side: papers, gate; a phone of the shop: bills, entry, shop (suite/accounts.py)
  /api/documents         another program hands over documents for the library, with a key made in System Settings, Document Upload
  /api/purchase-orders   another program hands over a purchase order or contract, with the same kind of key
  /api/freight-pay/{id}  the second payment of a trip: its transport, with the amount worked out by the module freight
  /api/po/{id}/send      a purchase order goes to its vendor by mail, or a person says that it was sent by hand; refused if it is another vendor than the one on the order
  /api/po/{TX-...}       how a purchase stands to its order (suite/orders.py); without an answer that it keeps to it, there is no payment
  /api/outside/...       a paper found in a mailbox, in Google Drive or in a folder: is it in the archive already, and put it there
  /hooks/google          where Google sends a person back who allowed G2B to read a Drive
"""
from __future__ import annotations

import asyncio
import hmac
import csv
import functools
import hashlib
import html
import io
import json
import mimetypes
import os
import re
from urllib.parse import quote, unquote
from contextlib import asynccontextmanager, suppress
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from suite import accounts, anything, pairing, payable, placement, report, truck_status, visitors
from suite.common import AHEAD, ROOT, masked, today

HERE = ROOT / "suite"
ADDRESS = json.loads(os.environ.get("SUITE_MODULES") or "{}")  # module -> address, set by run.py or compose.yml
TOKEN = os.environ.get("SUITE_TOKEN", "")
HOSTS = set((os.environ.get("SUITE_HOSTS") or "127.0.0.1,localhost,testserver").split(","))
PUBLIC = ("trucks", "invoices", "payments", "library", "transactions", "inbox", "camera", "passes", "ledger", "freight", "billing", "orders")
PHONE = [x for x in os.environ.get("SUITE_PHONE", "").split(",") if x]  # addresses for phones in the same network, set by run.py --phone
OPEN = {"/", "/api/front", "/api/login", "/api/setup", "/api/demo", "/api/join"}  # without an account
SHOWN = ("/api/simulations/", "/api/evidence/")  # the papers of the test results: drawn, and only those of the two lists. GET only
COOKIE = "g2b_session"
API_HOST = os.environ.get("SUITE_API_HOST", "")  # an address of its own for other programs
ONLINE, START = os.environ.get("SUITE_PUBLIC", ""), os.environ.get("SUITE_START_CODE", "")  # on a server: the https address, and the code for the first account or the demo
MAX_BODY = 45_000_000
client = httpx.AsyncClient(timeout=300)


@asynccontextmanager
async def life(_):
    task = asyncio.create_task(start_by_itself())
    yield
    task.cancel()


app = FastAPI(title="G2B", docs_url=None, redoc_url=None, openapi_url=None, lifespan=life)


ODD = re.compile(r"\s*[+\-]?[\d_.]+\s*")


@app.middleware("http")
async def only_this_page(request: Request, call_next):
    path = request.scope["path"]  # as the routes see it
    if ".." in path.split("/") or "\\" in path or "?" in path or "#" in path:  # no way around the rules below
        return JSONResponse({"detail": "wrong address"}, 400)
    if any(ODD.fullmatch(x) and not re.fullmatch(r"[0-9]+", x) for x in path.split("/")):  # "+9" is the record 9 for a module, but not for the rules about rights
        return JSONResponse({"detail": "wrong address"}, 400)
    # Another web page open in the same browser must not be able to read or change anything here.
    if request.url.hostname not in HOSTS:
        return JSONResponse({"detail": "wrong host"}, 403)
    if ONLINE and request.headers.get("x-forwarded-proto", "https") != "https":  # the web server in front says that it came in without encryption
        if request.method == "GET" and request.url.hostname != API_HOST:
            return Response(status_code=308, headers={"Location": f"https://{request.url.hostname}/"})
        return JSONResponse({"detail": "Use https"}, 403)
    if API_HOST and request.url.hostname == API_HOST and not re.fullmatch(r"/api/(documents|purchase-orders)(/.*)?", path):
        return JSONResponse({"detail": "This address is for other programs: /api/purchase-orders and /api/documents, each with a key"}, 404)
    if path == "/hooks/google":  # the way back from Google carries no cookie; its state proves that it was started here
        return await call_next(request)
    mark = "x-bills" if path.startswith("/books/") else "x-suite"
    if path.startswith("/api/phone/"):  # the app on a phone: no cookie, but its own key
        request.state.phone = accounts.phone(request.headers.get("authorization", ""))
        if not request.state.phone and path != "/api/phone/join":
            return JSONResponse({"detail": "This phone is not joined. Make a code in G2B under User Management, Mobile Devices"}, 401)
        return await call_next(request)
    if re.fullmatch(r"/api/(documents|purchase-orders)(/.*)?", path):  # another program: no cookie, but its own key
        request.state.program = accounts.program(request.headers.get("authorization", ""))
        if not request.state.program:
            return JSONResponse({"detail": "This key is not known. Root makes one in G2B: System Settings, Document Upload"}, 401)
        return await call_next(request)
    if request.method != "GET" and request.headers.get(mark) != "1":
        return JSONResponse({"detail": "wrong page"}, 403)
    if visitors.wants(request):
        if (r := await visitors.hand_on(request)) is not None:
            r.headers["Strict-Transport-Security"] = "max-age=2592000"
            return r
    request.state.who = accounts.who(request.cookies.get(COOKIE))
    if not request.state.who and path not in OPEN and not path.startswith("/static/") and not (request.method == "GET" and path.startswith(SHOWN)):
        return JSONResponse({"detail": "log in first"}, 401)
    if request.state.who and path not in OPEN and (no := accounts.may(request.state.who, request.method, path)):
        return JSONResponse({"detail": no}, 403)
    r = await call_next(request)
    if ONLINE:
        r.headers["Strict-Transport-Security"] = "max-age=2592000"
    r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: blob:; frame-ancestors 'self'"
    r.headers["X-Content-Type-Options"] = "nosniff"
    picture = r.status_code == 304 or r.headers.get("content-type", "").startswith("image/")
    r.headers["Cache-Control"] = "no-store" if not picture else "private, max-age=3600" if path.startswith(("/api/evidence/", "/api/samples/", "/static/")) else "private, no-cache"  # another company has the same addresses, but other pictures
    return r


async def forward(module: str, path: str, request: Request) -> Response:
    body = await request.body()
    if len(body) > MAX_BODY:
        raise HTTPException(413, "too large")
    h = {"Authorization": f"Bearer {TOKEN}", "Host": "localhost"}
    h.update({k: request.headers[k] for k in ("content-type", "x-bills", "x-hub-signature-256") if k in request.headers})
    if module in accounts.EACH_PART:  # whose entries this person may see and make
        h.update({"x-parts": "*" if request.state.who["root"] or request.state.who.get("looks") and request.method == "GET" else ",".join(request.state.who["parts"]), "x-by": quote(request.state.who["name"])})
    if module == "payments":  # who confirms an account, and who releases the money
        h["x-by"] = quote(request.state.who["email"])
    if module == "inbox":  # who handed in papers at the gate
        h["x-by"] = quote(request.state.who["name"])
    if module not in ADDRESS:
        return JSONResponse({"detail": f"the module {module} is not running"}, 503)
    try:
        r = await client.request(request.method, f"{ADDRESS[module]}/{path}", params=request.query_params, content=body, headers=h)
    except httpx.HTTPError:
        return JSONResponse({"detail": f"the module {module} is not running"}, 503)
    keep = {k: r.headers[k] for k in ("content-type", "content-disposition") if k in r.headers}
    if r.status_code == 200 and request.method == "GET" and keep.get("content-type", "").startswith("image/"):
        keep["ETag"] = f'"{hashlib.sha256(r.content).hexdigest()[:32]}"'
        if keep["ETag"] in request.headers.get("if-none-match", ""):
            return Response(status_code=304, headers={"ETag": keep["ETag"]})
    return Response(r.content, r.status_code, headers=keep)


@app.get("/api/health")
async def health():
    out = {}
    for m, url in ADDRESS.items():
        try:
            out[m] = (await client.get(f"{url}/health", timeout=3)).json()
        except (httpx.HTTPError, ValueError):
            out[m] = {"module": m, "ok": False}
    return {"mode": os.environ.get("SUITE_MODE", "demo"), "today": today().isoformat(), "modules": out}


# ---------------------------------------------------------------- the company and its people
def signed_in(key: str) -> JSONResponse:
    r = JSONResponse({"ok": True})
    r.set_cookie(COOKIE, key, max_age=accounts.HOURS * 3600, httponly=True, samesite="strict", secure=ONLINE.startswith("https"))
    r.delete_cookie(visitors.COOKIE)  # a person who logs in leaves the open demo
    return r


def here(request: Request, code: str | None = None) -> bool:
    """Opened for phones, the first account and the demo stay with the computer itself. On a server they need the start code; a web server in front hides who asks."""
    if ONLINE:
        return bool(START) and (code is None or hmac.compare_digest(code.strip().encode(), START.encode()))
    return not PHONE or (request.client.host if request.client else "") in ("127.0.0.1", "::1")


@app.get("/api/front")
def front(request: Request):
    """What the page shows before anybody has logged in."""
    return {"app": (HERE / "static" / "g2b.apk").exists(), "company": accounts.company(), "who": request.state.who, "login": accounts.ON, "accounts": not accounts.empty(), "first": accounts.empty() and not accounts.demo() and here(request), "demo": accounts.demo() and here(request), "code": bool(ONLINE), "visit": bool(visitors.AT)}


@app.post("/api/setup")
def setup(s: accounts.Setup, request: Request):
    if not here(request, s.start):
        raise HTTPException(403, "The start code is not right. It stands in the window or the log where G2B was started" if ONLINE else "The first account is made on the computer where G2B runs")
    return signed_in(accounts.setup(s))


@app.post("/api/login")
def login(x: accounts.Login):
    return signed_in(accounts.login(x))


@app.post("/api/join")
def join(x: accounts.Invited):
    return signed_in(accounts.join(x))


@app.get("/api/people")
def people():
    return {"people": accounts.people(), "parts": accounts.PARTS, "jobs": {k: {x: v[x] for x in ("name", "does", "parts", "pays")} | {"pages": v.get("pages")} for k, v in accounts.JOBS.items()}}


@app.post("/api/people")
def people_save(x: accounts.Person):
    return accounts.save_person(x)


class Email(BaseModel):
    email: str = Field(max_length=200)


@app.post("/api/people/code")
def people_code(x: Email):
    return accounts.invite(x.email)


@app.post("/api/people/remove")
def people_remove(x: Email, request: Request):
    accounts.remove_person(x.email, request.state.who["email"])
    return {"ok": True}


@app.post("/api/demo")
async def demo(request: Request, x: accounts.Demo | None = None):
    if visitors.AT:
        return await visitors.enter(ONLINE.startswith("https"))
    if not here(request, x.start if x else ""):
        raise HTTPException(403, "The start code is not right" if ONLINE else "The demo opens on the computer where G2B runs")
    return signed_in(accounts.enter_demo(x.part if x else ""))


@app.post("/api/logout")
def logout(request: Request):
    accounts.leave(request.cookies.get(COOKIE))
    r = JSONResponse({"ok": True})
    r.delete_cookie(COOKIE)
    return r


@app.post("/api/company")
def company(c: accounts.Company):
    return accounts.save_company(c)


@app.post("/api/password")
def password(p: accounts.Password, request: Request):
    accounts.change(request.state.who["email"], p)
    return {"ok": True}


# ---------------------------------------------------------------- where Patram runs
class Choice(placement.Placement):
    key: str = Field("", max_length=500)


def chosen() -> placement.Placement:
    e = os.environ
    return placement.Placement(mode=e.get("SUITE_MODE", "demo"), server=e.get("PATRAM_UPSTREAM") or "http://localhost:8000/v1", per_minute=int(float(e.get("PATRAM_PER_MINUTE") or 60)))


@app.get("/api/model")
async def model():
    p, count = chosen(), {}
    with suppress(httpx.HTTPError, ValueError, KeyError):
        count = (await client.get(f"{ADDRESS['patram']}/health", timeout=3)).json()
    return {**p.model_dump(), "hosted": placement.HOSTED, "can_change": bool(os.environ.get("SUITE_CAN_CHANGE")), "hosted_key": bool(placement.key(placement.HOSTED)), "own_key": bool(placement.key(p.server)), "hosted_end": masked(placement.key(placement.HOSTED)), "own_end": masked(placement.key(p.server)),
            "running": count.get("mode"), "asked": count.get("asked", 0), "from_saved": count.get("from_saved", 0), "saved_answers": count.get("saved_answers", 0)}


@app.post("/api/model/test")
async def model_test(c: Choice):
    """Ask the server for the list of its models. No picture is sent."""
    if c.mode == "demo":
        return {"ok": True, "said": "Saved answers need no connection."}
    base, k = c.base(), c.key.strip() or placement.key(c.base())
    if c.mode == "hosted" and not k:
        return {"ok": False, "said": "There is no key for the hosted API on this computer."}
    if k and not placement.may_carry_key(base):
        return {"ok": False, "said": "A key is only sent over https. Use an https address, or a server without a key."}
    try:
        r = await client.get(f"{base}/models", headers={"Authorization": f"Bearer {k}"} if k else {}, timeout=15)
        names = [str(m["id"]) for m in r.json()["data"]] if r.status_code == 200 else []
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return {"ok": False, "said": "The server does not answer as expected."}
    if r.status_code in (401, 403):
        return {"ok": False, "said": "The server did not accept the key."}
    return {"ok": bool(names), "said": f"Connected. Model: {', '.join(names[:3])}." if names else f"The server answered with status {r.status_code}."}


@app.post("/api/model")
def model_choose(c: Choice):
    """run.py sees the new choice and starts the modules again with it."""
    if not os.environ.get("SUITE_CAN_CHANGE"):
        raise HTTPException(409, "In this installation the place of the model is set by the start command")
    if c.key.strip():
        if not placement.may_carry_key(c.base()):
            raise HTTPException(422, "A key is only sent over https, so it cannot be used with this address")
        placement.save_key(c.base(), c.key.strip())
    if c.mode == "hosted" and not placement.key(placement.HOSTED):
        raise HTTPException(422, "The hosted API needs a key")
    p = placement.Placement(**c.model_dump(exclude={"key"}))
    os.environ.update(placement.environment(p, os.environ.get("SUITE_DAY") or None))
    placement.save(placement.folder(), p)
    return {"ok": True}


# ---------------------------------------------------------------- papers from the inbox become purchases
class Begin(BaseModel):
    module: Literal["trucks", "invoices", "books", "orders"] | None = None
    arrived: date | None = None
    sighting: int | None = Field(None, description="a picture of the gate camera that belongs to these papers")
    ahead: bool = Field(False, description="check the papers before the truck drives; the go-ahead goes out by mail, and the gate compares the truck when it comes")


async def ask(module: str, method: str, path: str, **kw) -> httpx.Response:
    if module not in ADDRESS:
        raise HTTPException(503, f"the module {module} is not running")
    try:
        r = await client.request(method, f"{ADDRESS[module]}/{path}", headers={"Authorization": f"Bearer {TOKEN}", **({"Host": "localhost", "x-bills": "1"} if module == "books" else {})}, **kw)
    except httpx.HTTPError as exc:
        raise HTTPException(503, f"the module {module} is not running") from exc
    if r.is_error and r.status_code != 409:
        why = r.json().get("detail") if r.headers.get("content-type", "").startswith("application/json") else None
        raise HTTPException(r.status_code, why if isinstance(why, str) else "the module did not accept this")
    return r


async def happened(txn: str, kind: str, text: str, at: str = "", key: str = "") -> None:
    """One line in the diary of the trip."""
    await ask("transactions", "POST", f"v1/transactions/{txn}/events", json={"kind": kind, "text": text[:300], "at": at, "key": key})


async def id_for(module: str, rec: int, title: str) -> str:
    """The ID of the transaction of this record; made now, if it has none."""
    r = await ask("transactions", "POST", "v1/transactions", json={"module": module, "record_id": rec, "title": title[:200]})
    if r.status_code != 409:
        return r.json()[0]["txn_id"]
    return next(y["txn_id"] for t in (await ask("transactions", "GET", "v1/transactions")).json() for y in t["links"] if (y["module"], y["record_id"]) == (module, rec))  # an open page saw the record first


async def to_books(files: list) -> int:
    got = (await ask("books", "POST", "api/bills", files=files)).json()
    if not got["ids"]:
        raise HTTPException(415, "This file is not a picture that can be read")
    return got["ids"][0]


async def begin(i: int, b: Begin) -> str:
    """Hand the pages of an inbox item to the module they are for, and give the purchase its ID."""
    truck = (await ask("camera", "GET", f"v1/sightings/{b.sighting}")).json() if b.sighting else None
    if truck and truck["state"] not in ("truck", "again"):
        raise HTTPException(409, "this picture shows no truck")
    r = await ask("inbox", "POST", f"v1/items/{i}/claim", json={"module": b.module})
    if r.status_code == 409:
        raise HTTPException(409, r.json()["detail"])
    x = r.json()
    try:
        files = [("files", (f"{x['channel']}_{i}_{k}.png", (await ask("inbox", "GET", f"v1/items/{i}/files/{k}")).content, "image/png")) for k in x["order"]]
        came = min(b.arrived or date.fromisoformat((truck["at"] if truck else x["received"])[:10]), today())  # the camera knows the day
        if b.sighting and x["module"] == "trucks" and len(files) == 3:  # the picture of the truck, taken by the camera at the gate
            files.append(("files", (f"camera_{b.sighting}.png", (await ask("camera", "GET", f"v1/sightings/{b.sighting}/truck.png")).content, "image/png")))
        ahead = b.ahead and not b.sighting and x["module"] == "trucks" and len(files) == 3
        if x["module"] == "books":
            rec = await to_books(files)
        elif x["module"] == "orders":  # not a purchase yet: the paper with which purchases will be compared
            what = "contract" if x["kinds"][0] == "Contract" else "po"
            name = re.sub(r"[^\w .()&-]+", " ", x["subject"]).strip() or f"Mail from {x['name'] or x['sender']}"
            rec = (await ask("orders", "POST", "v1/orders", files=[("files", (name[:100] + ".png", f[1][1], "image/png")) for f in files], data={"kind": what})).json()["id"]
            await ask("orders", "POST", f"v1/orders/{rec}/came", json={"way": x["channel"], "sender": x["name"] or x["sender"] if x["channel"] != "email" else x["sender"], "to": x["mailed"] if x["channel"] == "email" else [], "at": x["received"]})
            await ask("inbox", "POST", f"v1/items/{i}/started", json={"txn": f"PO-{rec}"})
            return f"PO-{rec}"
        else:
            rec = (await ask(x["module"], "POST", "v1/records", files=files, data={"arrived": AHEAD if ahead else came.isoformat()} if x["module"] == "trucks" else None)).json()["id"]
    except HTTPException:
        await ask("inbox", "POST", f"v1/items/{i}/release")
        raise
    way = {"email": "by email", "folder": "from a folder", "phone": "from a phone", "manual": "by hand at the gate"}[x["channel"]]
    title = f"{x['name'] or x['sender']}{', ' + x['subject'] if x['channel'] in ('folder', 'phone', 'manual') and x['subject'] else ''}, {way}"
    txn = await id_for(x["module"], rec, title)
    await ask("inbox", "POST", f"v1/items/{i}/started", json={"txn": txn})
    await happened(txn, "papers", f"{len(files)} page{'s' if len(files) > 1 else ''} came in {way}", x["received"][:19], f"inbox:{i}")
    if b.sighting:
        await ask("camera", "POST", f"v1/sightings/{b.sighting}/used", json={"txn": txn})
        await happened(txn, "arrival", f"The truck {truck['plate']['value'] or ''} was seen at the gate ({truck['source']})", truck["at"], f"sighting:{b.sighting}")
    return txn


@app.post("/api/start/{i}")
async def start(i: int, b: Begin):
    got = await begin(i, b)
    return {"order": int(got[3:])} if got.startswith("PO-") else {"txn_id": got}


async def room() -> dict:
    rule, items = (await ask("inbox", "GET", "v1/rule")).json(), (await ask("inbox", "GET", "v1/items?limit=500")).json()
    seen = (await ask("camera", "GET", "v1/sightings?limit=500")).json() if "camera" in ADDRESS else []
    return {**pairing.room(items, seen, datetime.combine(today(), datetime.now().time()), rule["minutes"], rule["days"]), "start": rule["start"], "wait": rule["wait"], "ahead": rule.get("ahead", False)}


@app.get("/api/waiting")
async def waiting():
    return await room()


async def start_by_itself() -> None:
    while True:
        await asyncio.sleep(2)
        if "inbox" not in ADDRESS:
            continue
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            due = (await ask("inbox", "GET", "v1/due")).json()
            ahead = due and (await ask("inbox", "GET", "v1/rule")).json().get("ahead", False)
            for i in due:
                await begin(i, Begin(ahead=ahead))
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            r = await room()
            for p in r["papers"] if r["start"] and r["wait"] and not r["ahead"] else []:
                if p["known"] and p["alone"]:  # its truck is here, and there is no other possibility
                    await begin(p["id"], Begin(sighting=p["trucks"][0]["id"]))
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await go_ahead()
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await meet_trucks()
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await outside_news()
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await two_deliveries()
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await file_away()
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await to_ledger()
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await transport()
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await to_orders()
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await enter_papers()


# ---------------------------------------------------------------- Upload Any Document
_no_vendor: dict[int, tuple] = {}  # paper -> how many vendors were on the list, and our own name, when it was looked at last


async def enter_papers() -> None:
    """The inbox read what somebody uploaded, anything.plan() says where it belongs, and here it is entered. Only empty fields are filled; a bank account still needs a person."""
    due = [p for p in (await ask("inbox", "GET", "v1/anything")).json()["papers"] if p["state"] in ("read", "vendor")]
    for p in sorted(due, key=lambda p: (p["state"] == "vendor" or p["kind"] == "BANK", p["id"])):  # a passbook after the paper that names its vendor
        vendors = (await ask("payments", "GET", "v1/vendors")).json()["vendors"]
        if p["state"] == "vendor" and _no_vendor.get(p["id"]) == (len(vendors), (accounts.company() or {}).get("name")):
            continue
        if (await ask("inbox", "POST", f"v1/anything/{p['id']}/claim")).status_code == 409:
            continue  # removed or taken meanwhile
        x = anything.plan(p["kind"], p["values"], p["doubt"], accounts.company() or {}, vendors, p["vendor"])
        unsure = [anything.FIELDS[k] for k in p["doubt"] if k in anything.FIELDS and p["values"].get(k)]
        out = {"state": "done", "why": x.get("said") or (f"Not entered, because two looks at the paper differ: {', '.join(unsure)}" if unsure else ""), "places": []}
        if "ask" in x or "vendor" in x:
            out = {"state": "ask" if "ask" in x else "vendor", "why": x.get("ask") or x["vendor"], "places": []}
            _no_vendor[p["id"]] = (len(vendors), (accounts.company() or {}).get("name"))
        try:
            for step in x.get("steps", []):
                out["places"].append(await enter(p, step, vendors))
        except HTTPException as exc:
            out = {**out, "state": "ask", "why": str(exc.detail)[:400]}
        except (ValueError, KeyError, IndexError):
            out = {**out, "state": "ask", "why": "This could not be entered. Compare the values and save once more"}
        await ask("inbox", "POST", f"v1/anything/{p['id']}/placed", json=out)


async def enter(p: dict, step: list, vendors: list[dict]) -> dict:
    """One paper into one place -> {"text", "link"} for the person who sent it"""
    v, what = {k: x for k, x in p["values"].items() if k not in p["doubt"]}, step[0]
    if what == "company":
        us = accounts.company() or {}
        new = {"name": us.get("name") or v["name"], "about": us.get("about") or v.get("business") or "", "city": us.get("city") or v.get("city") or "", "gstin": us.get("gstin") or v.get("gstin") or "",
               "contact": us.get("contact") or ", ".join(x for x in (v.get("phone"), v.get("email")) if x)}
        more = [k for k in new if new[k] and not us.get(k)]
        if more:
            accounts.save_company(accounts.Company(**{k: t[:{"name": 80, "about": 160, "city": 80}.get(k, 120)] for k, t in new.items()}))
        return {"text": f"Company profile: {', '.join({'gstin': 'GSTIN'}.get(k, k) for k in more)} entered" if more else "Company profile: everything was there already", "link": "#/settings/company"}
    if what == "vendor":
        old = anything.known(step[1], v, vendors) or {}
        new, more = anything.filled(old, v, step[1])
        if not old or more:
            r, was = await ask("payments", "POST", f"v1/vendors/{old['id']}" if old else "v1/vendors", json=new), bool(old)
            if r.status_code == 409:
                raise HTTPException(409, r.json()["detail"])
            old = {**r.json(), "was": was}
        text = "New vendor" if old.get("was") is False else f"Vendor, {', '.join(more)} added" if more else "Vendor, on the list already"
        return {"text": f"{text}: {old['name']}", "link": f"#/vendors/{old['id']}"}
    r = await ask("inbox", "GET", f"v1/anything/{p['id']}/file")
    pdf = r.headers.get("content-type", "").startswith("application/pdf")
    name = p["name"] if pdf else re.sub(r"\.\w{2,4}$", "", p["name"]) + (f" page {p['pages'][0]}" if p["pages"][0] > 1 else "") + ".jpg"
    files = [("files", (name, r.content, "application/octet-stream"))]
    if not pdf and len(p["pages"]) > 1:
        files += [("files", (name, (await ask("inbox", "GET", f"v1/anything/{p['id']}/pages/{k}")).content, "application/octet-stream")) for k in p["pages"][1:]]
    if what == "bank":
        await ask("payments", "POST", f"v1/vendors/{step[1]}/passbook", files=files[:1])
        return {"text": f"Bank paper of {next(x['name'] for x in vendors if x['id'] == step[1])}. A person confirms the account there", "link": f"#/vendors/{step[1]}"}
    if what == "order":
        o = (await ask("orders", "POST", "v1/orders", files=files, data={"kind": "po" if step[1] == "ORDER" else "contract"})).json()
        return {"text": f"{anything.KINDS[step[1]][0]}: compare it and confirm it", "link": f"#/po/{o['id']}"}
    folder = step[1]
    if what == "papers":
        folder = (await ask("library", "GET", "v1/vendor", params={"gstin": v.get("gstin") or "", "name": v["name"]})).json()["folder"] + "/" + step[1]
    got = (await ask("library", "POST", "v1/documents", files=files, data={"way": "upload", "origin": "Upload Any Document", "folder": folder})).json()
    if bad := next((g for g in got if g["state"] == "refused"), None):
        raise HTTPException(422, bad["why"])
    return {"text": f"Archive: {folder}", "link": "#/archive"}


# ---------------------------------------------------------------- the archive
_filed: dict[tuple[str, int], tuple] = {}
_said: set[str] = set()


async def file_away() -> None:
    """Track 1 files the papers of every trip under its ID, and brings the archive up to date when something about them changed."""
    trip = {(y["module"], y["record_id"]): y["txn_id"] for t in (await ask("transactions", "GET", "v1/transactions")).json() for y in t["links"]}
    for m in ("trucks", "invoices"):  # the invoice of a truck is filed with its truck papers
        for r in reversed((await ask(m, "GET", "v1/records?limit=0")).json() if m in ADDRESS else []):
            now = (r["state"], r["size"], r["decision"], r["decided"], r["arrived"])
            if (txn := trip.get((m, r["id"]))) and r["state"] in ("ready", "failed") and _filed.get((m, r["id"])) != now:
                with suppress(HTTPException):  # one trip that cannot be filed must not stop the others
                    place = (await ask(m, "POST", f"v1/records/{r['id']}/archive", json={"txn": txn})).json()["folder"]
                    if m == "trucks":
                        await happened(txn, "archive", f"The papers were filed in the archive: {place}", key=f"archive-{m}-{r['id']}")
                    _filed[m, r["id"]] = now
    with_papers = {t for (m, _), t in trip.items() if m in ("trucks", "invoices")}
    for b in (await ask("books", "GET", "api/state")).json()["bills"] if "books" in ADDRESS else []:  # a bill that began in the books is filed from there
        now = (b["state"], json.dumps(b.get("values")))
        if (txn := trip.get(("books", b["id"]))) and txn not in with_papers and b["state"] in ("review", "done", "failed") and _filed.get(("books", b["id"])) != now:
            with suppress(HTTPException):
                place = (await ask("books", "POST", f"v1/bills/{b['id']}/archive", json={"txn": txn})).json()["folder"]
                await happened(txn, "archive", f"The bill was filed in the archive: {place}", key=f"archive-books-{b['id']}")
                _filed["books", b["id"]] = now
    if "library" in ADDRESS:
        for f in (await ask("library", "GET", "v1/matches")).json()["found"]:
            if f["stop"] and f["key"] not in _said:
                await happened(f["txn"], "archive", f["text"], key=f"match-{f['key']}")
                _said.add(f["key"])


# ---------------------------------------------------------------- twice the same amount
def delivered(bill: dict, trip: dict | None) -> str | None:
    """The e-way bill under which the goods of this bill came in: the gate said GO, the truck arrived, and its papers name this very invoice."""
    flat = lambda v: re.sub(r"[^A-Z0-9]", "", str(v or "").upper())  # noqa: E731
    number = flat(bill["values"].get("invoice_number"))
    return trip["bill"] if trip and trip["outcome"] == "GO" and trip["arrived"] and number and number == flat(trip["invoice"]) and trip["bill"] else None


async def two_deliveries() -> None:
    """The books stop a bill with the supplier, day and amount of an earlier one: it may be a copy under a new number. If each of the two came with its own truck
    and its own e-way bill, they are two deliveries, and no person has to be asked. Without this proof the question stays."""
    if "books" not in ADDRESS or "trucks" not in ADDRESS:
        return
    bills = {b["id"]: b for b in (await ask("books", "GET", "api/state")).json()["bills"]}
    asked = [b for b in bills.values() if b["state"] == "review" and (b.get("duplicate") or {}).get("kind") == "maybe"]
    if not asked:
        return
    checked, txn, all_ = await trips()
    of = {y["record_id"]: t for t, x in all_.items() for y in x["links"] if y["module"] == "books"}
    newest = {txn[r["id"]]: r for r in reversed(checked) if r["id"] in txn}
    for b in asked:
        # every earlier bill with this supplier, day and amount, not only the one that the books name
        same = [o for o in bills.values() if b["values"].get("supplier_gstin") and o["id"] < b["id"] and o.get("values") and all(o["values"].get(k) == b["values"].get(k) for k in ("supplier_gstin", "invoice_date", "grand_total"))]
        ways = [delivered(x, newest.get(of.get(x["id"]))) for x in (b, *same)]
        if same and all(ways) and len(set(ways)) == len(ways):
            await ask("books", "POST", f"api/bills/{b['id']}/duplicate", json={"keep": True})
            await happened(of[b["id"]], "books", f"Same supplier, day and amount as an earlier bill, but no copy: each came with its own truck and e-way bill ({', '.join(ways)})", key=f"two-{b['id']}")


# ---------------------------------------------------------------- the ledger
_fed = ""


async def to_ledger() -> None:
    """Bring the finished bills and the confirmed payments, with the ID of their transaction, to the table of all entries."""
    global _fed
    if "ledger" not in ADDRESS:
        return
    trip = {(y["module"], y["record_id"]): t["txn_id"] for t in (await ask("transactions", "GET", "v1/transactions")).json() for y in t["links"]}
    body: dict = {"company": accounts.company() or {}, "bills": None, "payments": None, "sold": None, "received": None}
    if "billing" in ADDRESS:
        with suppress(HTTPException):
            await ask("billing", "POST", "company", json={k: str(body["company"].get(k) or "") for k in ("name", "gstin", "city", "contact")})
            body |= (await ask("billing", "GET", "books")).json()
    refused: dict[str, dict] = {}
    if "payments" in ADDRESS:
        with suppress(HTTPException):
            bill_of, goods = {t: i for (m, i), t in trip.items() if m == "books"}, [p for p in (await ask("payments", "GET", "v1/money")).json() if p["bill"].get("kind") != "freight"]
            newest = {t: p for p in reversed(goods) if (t := trip.get(("payments", p["id"]), ""))}
            refused = {t: {"said": p["rejected"] or "", "found": p["why"] or ""} for t, p in newest.items() if p["state"] == "rejected"}
            body["payments"] = [{**p, "txn": (t := trip.get(("payments", p["id"]), "")), "bill_id": bill_of.get(t)} for p in goods if p["state"] == "paid"]
    if "books" in ADDRESS:
        with suppress(HTTPException):
            keep = ("id", "state", "values", "split", "itc", "itc_why")
            body["bills"] = [{**{k: b[k] for k in keep}, "txn": (t := trip.get(("books", b["id"]), "")), "refused": refused.get(t)} for b in (await ask("books", "GET", "api/state")).json()["bills"] if b["state"] == "done"]
    if (now := json.dumps(body, sort_keys=True, default=str)) != _fed:
        await ask("ledger", "POST", "feed", json=body)
        _fed = now


# ---------------------------------------------------------------- the transport: the second payment of a trip
_driven: dict[str, str] = {}
_booked: set[int] = set()
_paying = asyncio.Lock()


async def transport() -> None:
    """Hand every truck that arrived to the module "freight", tell it how its payments stand, and enter a paid transport as an expense."""
    if "freight" not in ADDRESS:
        return
    checked, txn, _ = await trips()
    newest: dict[str, dict] = {}
    for r in checked:  # the newest papers of a trip come first
        if r["id"] in txn:
            newest.setdefault(txn[r["id"]], r)
    for t, r in sorted(newest.items()):
        body = {"txn": t, "record": r["id"], "truck": r["outcome"], "arrived": r["arrived"], **{k: r[k] for k in ("vehicle", "invoice", "packages")}}
        if not r["arrived"] or r["outcome"] not in ("GO", "HOLD", "PERSON") or _driven.get(t) == (state := json.dumps(body)):
            continue
        with suppress(HTTPException):
            page = (await ask("trucks", "GET", f"v1/records/{r['id']}/pages/3")).content  # page 3 is the lorry receipt
            await ask("freight", "POST", "v1/trips", files={"file": ("receipt.jpg", page, "image/jpeg")}, data={"trip": state})
            _driven[t] = state
    paid = {p["bill"]["txn"]: p for p in reversed((await ask("payments", "GET", "v1/money")).json()) if p["bill"].get("kind") == "freight"} if "payments" in ADDRESS else {}
    for j in (await ask("freight", "GET", "v1/trips?limit=0")).json() if paid else []:
        if not (p := paid.get(j["txn"])):
            continue
        await follow(j, p)
        if p["state"] == "paid" and "ledger" in ADDRESS and p["id"] not in _booked:
            await ask("ledger", "POST", "v1/entries", json={"kind": "expense", "date": p["paid"][:10], "account": "Transport", "amount": p["bill"]["grand_total"], "way": "bank", "unit": "goods", "party": p["bill"]["supplier_name"][:120],
                                                          "note": f"{p['bill']['supplier_name'][:80]}, lorry receipt {p['bill']['invoice_number']}, trip {j['txn']}", "once": f"freight-{p['id']}", "by": "G2B"})
            _booked.add(p["id"])


async def follow(j: dict, p: dict) -> None:
    new = {"payment": p["id"], "state": p["state"], "paid": p["paid"], "reference": p["reference"], "amount": f"{p['bill']['grand_total']:.2f}"}
    if (j["payment"], j["pay_state"], j["paid"], j["reference"], j["paid_amount"]) != tuple(new.values()):
        await ask("freight", "POST", f"v1/trips/{j['id']}/payment", json=new)


@app.post("/api/freight-pay/{i}", status_code=201)
async def freight_pay(i: int):
    """A person asks for the payment of a transport. The amount is worked out again now; the page cannot send one."""
    async with _paying:
        now = await ask("freight", "GET", f"v1/trips/{i}/check")
        d = now.json()
        if now.status_code == 409:
            raise HTTPException(409, d["detail"])
        if d["payment"]:
            raise HTTPException(409, "this trip has a payment for its transport already")
        if d["outcome"] != "READY":
            raise HTTPException(409, d["why"][0])
        v = d["read"]
        bill = {"kind": "freight", "txn": d["txn"], "supplier_name": v["transporter"], "invoice_number": v["receipt_number"], "grand_total": float(d["amount"]), "accepted_on": d["arrived"][:10], "accepted_from": "arrival", "steps": {"trucks": "ok"}}
        page = (await ask("freight", "GET", f"v1/trips/{i}/pages/1")).content
        p = (await ask("payments", "POST", "v1/records", files={"files": ("receipt.jpg", page, "image/jpeg")}, data={"bill": json.dumps(bill)})).json()
        await ask("transactions", "POST", f"v1/transactions/{d['txn']}/links", json={"module": "transport", "record_id": p["id"], "title": p["name"]})
        await follow({"id": i, **dict.fromkeys(("payment", "pay_state", "paid", "reference", "paid_amount"))}, p)
        return {"txn_id": d["txn"], "payment": p["id"]}


# ---------------------------------------------------------------- purchase orders
_ordered: dict[str, str] = {}
_us: dict = {}


async def purchase(txn: str, links: list[dict]) -> tuple[dict, tuple[str, int, int] | None]:
    """What the modules know about one purchase, for the module "orders". -> the facts, and where the picture of its invoice is"""
    last = {y["module"]: y for y in sorted(links, key=lambda y: y["record_id"])}
    get = lambda m: ask("books", "GET", f"api/bills/{last[m]['record_id']}") if m == "books" else ask(m, "GET", f"v1/records/{last[m]['record_id']}")  # noqa: E731
    truck, inv, bill, pay = [(await get(m)).json() if m in last and m in ADDRESS else None for m in ("trucks", "invoices", "books", "payments")]
    facts, have, lines = {}, set(), []
    if truck and truck["result"]:
        sure = {f["key"]: f["value"] for f in truck["result"]["fields"] if not f["doubt"]}
        facts = {"supplier_gstin": sure.get("e1.seller_gstin"), "buyer_gstin": sure.get("e1.buyer_gstin"), "invoice_number": sure.get("e1.invoice_number"), "invoice_date": str(sure.get("e1.invoice_date") or "")[:10], "grand_total": sure.get("e1.grand_total")}
        have |= {"invoice", "eway", "lorry", *(["photo"] if truck["pages"] > 3 else []), *(["slip"] if any(p["kind"] == "SLIP" for p in truck["result"].get("more") or []) else [])}
    if inv and inv["result"]:
        read = inv["result"].get("read") or {}
        facts |= {k: v for f in inv["result"]["fields"] if (k := f["field"]) in ("supplier_gstin", "buyer_gstin", "invoice_number", "invoice_date", "grand_total") and (v := f["value"]) is not None}
        facts["supplier_name"] = read.get("supplier_name")
        lines = [{k: x.get(k) for k in ("description", "hsn", "quantity", "rate", "amount")} for x in read.get("line_items") or [] if isinstance(x, dict)]
        have.add("invoice")
    if bill and bill.get("values"):
        facts |= {k: v for k in ("supplier_name", "supplier_gstin", "buyer_gstin", "invoice_number", "invoice_date", "grand_total") if (v := bill["values"].get(k)) not in (None, "")}
        have.add("invoice")
    if facts.get("supplier_gstin") and "payments" in ADDRESS and any(v["account"] and v["gstin"] == facts["supplier_gstin"] for v in (await ask("payments", "GET", "v1/vendors")).json()["vendors"]):
        have.add("bank")
    refused = any(r and r.get("decision") in ("HOLD", "REJECT") for r in (truck, inv)) or bool(pay and pay["state"] == "rejected") or bool(bill and bill["state"] == "removed")
    ready = bool(facts) and all(r["state"] not in ("new", "queued", "running", "reading") for r in (truck, inv, bill) if r) and ("invoices" in last or "books" in last)
    where = next(((m, last[m]["record_id"]) for m in ("invoices", "trucks", "books") if m in last), None)
    came = truck and (truck["result"] or {}).get("at") or truck and truck["arrived"]
    return {**{k: None if v in (None, "") else float(v) if k == "grand_total" else str(v) for k, v in facts.items()}, "txn": txn, "began": min(y["created"] for y in links), "counts": not refused, "ready": ready, "lines": lines, "have": sorted(have),
            "arrived": None if came == AHEAD else came, "record": "/".join(map(str, where)) if where else ""}, where


async def stands(txn: str, links: list[dict], always: bool = False) -> dict | None:
    """Tell the module "orders" how this purchase looks now, if something changed, and get its judgement."""
    try:
        facts, where = await purchase(txn, links)
    except HTTPException as exc:
        if exc.status_code == 404:  # a record was removed in its module
            return None
        raise
    x = json.dumps(facts)
    if not always and _ordered.get(txn) == x:
        return None
    got = (await ask("orders", "POST", "v1/deliveries", data={"x": x})).json()
    if got.get("picture"):
        m, i = where
        page = (await ask(m, "GET", f"api/bills/{i}/image" if m == "books" else f"v1/records/{i}/pages/1")).content
        got = (await ask("orders", "POST", "v1/deliveries", data={"x": x}, files={"file": ("invoice.jpg", page, "image/jpeg")})).json()
    if not always:  # the page may ask first; the diary is written by to_orders
        _ordered[txn] = x
    return got


async def to_orders() -> None:
    """Every purchase is held against its order. Without any order there is nothing to do, and Patram is not asked."""
    global _us
    if "orders" not in ADDRESS:
        return
    if (us := {k: str((accounts.company() or {}).get(k) or "") for k in ("name", "gstin")}) != _us:
        await ask("orders", "POST", "company", json=us)
        _us = us
    if not (await ask("orders", "GET", "v1/brief")).json()["orders"]:
        return
    for t in reversed((await ask("transactions", "GET", "v1/transactions")).json()):
        links = [y for y in t["links"] if y["module"] in ("trucks", "invoices", "books", "payments")]
        if links:
            with suppress(HTTPException, KeyError):  # one purchase that cannot be compared must not stop the others
                got = await stands(t["txn_id"], links)
                if got and got["order"]:
                    await happened(t["txn_id"], "order", f"Belongs to {got['order']['number']}: {got['how']}", key=f"order-{got['order']['id']}")


async def po_state(txn: str) -> dict | None:
    """None: there is no order in this company yet, so there is nothing to keep to."""
    if "orders" not in ADDRESS or not (await ask("orders", "GET", "v1/brief")).json()["orders"]:
        return None
    links = [y for y in (await ask("transactions", "GET", f"v1/transactions/{txn}")).json() if y["module"] in ("trucks", "invoices", "books", "payments")]
    return await stands(txn, links, True) if links else None


async def by_order(txn: str, bill: dict | None = None) -> None:
    """The last word before a payment: every paper is there, and the invoice keeps to its order."""
    x = await po_state(txn)
    if x and x["ready"] is False and (x["order"] or x["needed"]):
        raise HTTPException(425, "This purchase is still being compared with its purchase order. Try again in a few seconds")
    if x and x["stop"]:
        raise HTTPException(409, x["why"][0])
    order, by_hand = (x["order"]["number"] if x and x["order"] else None), bool(x and not x["auto"])
    if bill is not None and ((bill.get("order") or None) != order or bool(bill.get("by_hand")) != by_hand):
        raise HTTPException(409, "the order of this purchase changed; open the page again")
    if order:
        await ask("orders", "POST", f"v1/deliveries/{txn}/release")


@app.get("/api/po/{txn}")
async def po(txn: str):
    if not re.fullmatch(r"TX-\d+", txn):
        raise HTTPException(404, "no such purchase")
    return await po_state(txn) or {}


class SendOrder(BaseModel):
    vendor: int | None = Field(None, description="the number in the Vendor Directory; empty: a person sent it")


@app.post("/api/po/{i}/send")
async def po_send(i: int, x: SendOrder):
    """To the vendor by mail. The rules compare the chosen vendor with the one on the order first; another one gets nothing."""
    if x.vendor is None:
        return (await ask("orders", "POST", f"v1/orders/{i}/sent", json={"way": "hand"})).json()
    v = (await ask("payments", "GET", f"v1/vendors/{x.vendor}")).json()
    r = await ask("orders", "POST", f"v1/orders/{i}/match", json={"name": v["name"], "gstin": v["gstin"]})
    if r.status_code == 409:
        raise HTTPException(409, r.json()["detail"])
    if not v["emails"]:
        raise HTTPException(409, f"{v['name']} has no email address yet. Add it in the Vendor Directory, or choose “Manually sent”")
    o, us = (await ask("orders", "GET", f"v1/orders/{i}")).json(), (accounts.company() or {}).get("name", "")
    val, what = o["values"], {"po": "Purchase order", "contract": "Contract"}[o["kind"]]
    total = f"Order total: {payable.rupees(float(val['grand_total']))}\n" if val.get("grand_total") else ""
    papers = (await ask("orders", "GET", "v1/fields")).json()["papers"]
    asked = lambda when: [f"  - {p['name']}" for k, p in papers.items() if k in o["required"] and p["when"] == when]  # noqa: E731
    lists = "".join(f"\n{head}\n" + "\n".join(names) + "\n" for head, names in (("Please send us before you start:", asked("start")), ("Please send with every delivery:", asked("delivery"))) if names)
    body = (f"Dear {v['contact'] or v['name']},\n\nplease find attached our {what.lower()} {val['order_number']}.\n\n{total}" + (f"Deliver by: {payable.day(date.fromisoformat(val['delivery_date']))}\n" if val.get("delivery_date") else "") + lists
            + (f"\nWe pay when all these papers are with us. Please write {val['order_number']} on your invoice.\n" if lists else f"\nPlease write {val['order_number']} on your invoice.\n") + f"\n{us}\n")
    paper = (await ask("orders", "GET", f"v1/orders/{i}/file")).content
    m = (await ask("passes", "POST", "v1/letters", data={"email": v["emails"][0], "name": v["name"], "subject": f"{what} {val['order_number']} from {us}"[:200], "body": body},
                   files={"file": (re.sub(r"[^A-Za-z0-9.-]+", "-", val["order_number"]) + ".pdf", paper, "application/pdf")})).json()
    return (await ask("orders", "POST", f"v1/orders/{i}/sent", json={"way": "mail", "vendor": v["name"], "email": v["emails"][0], "mail": m["id"]})).json()


async def may_release(path: str, request: Request) -> None:
    """Only who may release payments can say that a purchase is paid without a person, or that it needs no order."""
    if request.state.who["root"] or request.state.who["pays"] or not re.fullmatch(r"v1/(orders/\d+/(confirm|terms)|written|deliveries/TX-\d+/order)", path):
        return
    try:
        x = await request.json()
    except ValueError as exc:
        raise HTTPException(422, "the values are not complete") from exc
    if path.startswith("v1/deliveries") and not x.get("order") or not path.startswith("v1/deliveries") and x.get("auto"):
        raise HTTPException(403, "Your account prepares payments. Root, or a person whom root allowed it, can decide this")


# ---------------------------------------------------------------- the go-ahead, and the truck that comes with it
_told: dict[str, str] = {}
_noted: set[str] = set()


async def trips(limit: int = 1000) -> tuple[list[dict], dict[int, str], dict[str, dict]]:
    """-> the checked truck papers, record -> ID of its trip, ID -> trip"""
    all_ = {t["txn_id"]: t for t in (await ask("transactions", "GET", "v1/transactions")).json()}
    return (await ask("trucks", "GET", f"v1/gate?limit={limit}")).json(), {y["record_id"]: k for k, t in all_.items() for y in t["links"] if y["module"] == "trucks"}, all_


async def go_ahead() -> None:
    """Hand the newest state of papers that were checked before the drive to the module "passes", and write into the diary what it mailed."""
    if "passes" not in ADDRESS:
        return
    checked, txn, all_ = await trips()
    newest = {txn[r["id"]]: r["id"] for r in reversed(checked) if r["id"] in txn}  # corrected papers take the place of the first ones
    company = (accounts.company() or {}).get("name", "")
    for r in checked:
        t = txn.get(r["id"])
        latest = max((y["record_id"] for y in all_[t]["links"] if y["module"] == "trucks"), default=0) if t else 0
        if not t or not r["early"] or newest[t] != r["id"]:
            continue
        body = {"txn": t, "record": r["id"], "outcome": r["outcome"] if latest == r["id"] else "PERSON", "arrived": r["arrived"], "company": company, **{k: r[k] for k in ("vehicle", "invoice", "bill", "until", "packages")}}
        if _told.get(t) != (state := json.dumps(body)):
            await ask("passes", "POST", "v1/passes", json=body)
            _told[t] = state
    for p in (await ask("passes", "GET", "v1/passes?limit=100")).json():
        for b in dict.fromkeys(m["batch"] for m in p["mails"]):
            mine = [m for m in p["mails"] if m["batch"] == b]
            if b in _noted or any(m["state"] in ("queued", "sending") for m in mine):
                continue
            n = {k: sum(m["state"] == k for m in mine) for k in ("sent", "kept", "failed", "stopped")}
            what = "Go-ahead" if mine[0]["kind"] == "go" else "Withdrawal of the go-ahead"
            words = {"sent": "sent", "kept": "kept in the outbox", "failed": "not sent", "stopped": "stopped"}
            await happened(p["txn"], "mail", f"{what} for {len(mine)} {'person' if len(mine) == 1 else 'people'}: " + ", ".join(f"{v} {words[k]}" for k, v in n.items() if v), "", f"mail:{b}")
            _noted.add(b)


def comes_with(r: dict, s: dict) -> bool:
    """These papers may be the ones of the truck in this picture: the same whole number, and not before the e-way bill was made."""
    if not (r["ahead"] and s["plate"] and s["plate"]["state"] == "sure" and s["plate"]["value"] in r["vehicles"] and r["made"]):
        return False
    last = date.fromisoformat(r["until"] or r["made"]) + timedelta(days=30)
    return r["made"] <= s["at"][:10] <= last.isoformat()


async def arrives(r: dict, txn: str, s: dict) -> None:
    """The papers of a trip meet the picture of their truck."""
    pic = (await ask("camera", "GET", f"v1/sightings/{s['id']}/truck.png")).content
    got = await ask("trucks", "POST", f"v1/records/{r['id']}/arrival", files={"picture": ("truck.png", pic, "image/png")}, data={"plate": json.dumps(s["plate"]), "at": s["at"]})
    if got.status_code == 409:
        raise HTTPException(409, got.json()["detail"])
    await ask("camera", "POST", f"v1/sightings/{s['id']}/used", json={"txn": txn})
    await happened(txn, "arrival", f"The truck {s['plate']['value'] or ''} arrived at the gate ({s['source']})", s["at"], f"sighting:{s['id']}")


async def meet_trucks() -> None:
    """A truck whose papers were passed on before: joined by its number, if there is only one possibility."""
    if "camera" not in ADDRESS:
        return
    seen = [s for s in (await ask("camera", "GET", "v1/sightings?limit=500")).json() if s["state"] == "truck" and not s["txn"]]
    if not seen:
        return
    (checked, txn, _), wait = await trips(), {t["id"]: t for t in (await room())["trucks"]}
    for s in sorted(seen, key=lambda s: s["at"]):
        fit = [r for r in checked if r["id"] in txn and comes_with(r, s)]
        if len(fit) == 1 and not wait.get(s["id"], {}).get("papers"):
            await arrives(fit[0], txn[fit[0]["id"]], s)
            fit[0]["ahead"] = False
        elif not fit:  # the program was closed between the two writes above
            for r in checked:
                if r["early"] and r["arrived"] == s["at"] and s["plate"] and s["plate"]["value"] in r["vehicles"] and r["id"] in txn:
                    await ask("camera", "POST", f"v1/sightings/{s['id']}/used", json={"txn": txn[r["id"]]})


_compared: dict[str, tuple] = {}


async def outside_news() -> None:
    """Compare the number of every checked truck with the reports from outside. A note goes into the diary; the decision stays as it is."""
    if "library" not in ADDRESS:
        return
    x = (await ask("library", "GET", "v1/news")).json()
    what = tuple(sorted(r["url"] + r["added"] for r in x["reports"]))
    checked, txn, _ = await trips()
    for r in checked:
        if not (t := txn.get(r["id"])) or not r["vehicles"] or _compared.get(f"{t}/{r['id']}") == (what, tuple(r["vehicles"])):
            continue
        await ask("library", "POST", "v1/news/compare", json={"txn": t, "numbers": r["vehicles"][:6]})
        for n in (await ask("library", "GET", f"v1/news/notes?txn={t}")).json():  # the same key is written once
            await happened(t, "news", f"Note for a person: a public report names the number {n['number']} ({n['site']})", "", f"news:{n['id']}")
        _compared[f"{t}/{r['id']}"] = (what, tuple(r["vehicles"]))


class Meeting(BaseModel):
    txn: str = Field(pattern=r"^TX-\d+$")
    sighting: int


@app.post("/api/arrive")
async def arrive_by_hand(m: Meeting):
    """A person says that this truck belongs to these papers. The number plate is still compared."""
    (checked, txn, _), s = await trips(), (await ask("camera", "GET", f"v1/sightings/{m.sighting}")).json()
    r = next((r for r in checked if r["ahead"] and txn.get(r["id"]) == m.txn), None)
    if not r or s["state"] != "truck" or m.txn in s["txns"]:
        raise HTTPException(409, "this truck and these papers do not wait for each other")
    await arrives(r, m.txn, s)
    return {"txn_id": m.txn}


# ---------------------------------------------------------------- the report of all purchases
async def purchases_report(since: str, until: str, state: str, vendor: str, q: str) -> tuple[list[dict], list[dict], list[dict]]:
    """-> every purchase, the ones that were asked for, and whether Pay, the journal and this report hold the same money"""
    async def get(module: str, path: str, empty):
        try:
            return (await ask(module, "GET", path)).json()
        except HTTPException:  # a module that is not running leaves its columns empty
            return empty
    known, books = await get("payments", "v1/vendors", {"vendors": []}), await get("books", "api/state", {"bills": []})
    paid = await get("payments", "v1/money", None)
    all_ = report.rows((await ask("transactions", "GET", "v1/transactions")).json(), await get("trucks", "v1/gate?limit=0", []), books["bills"], paid or [],
                       await get("freight", "v1/trips?limit=0", []), known["vendors"], await get("library", "v1/news/notes", []))
    stopped = {d["txn"] for d in await get("orders", "v1/deliveries", []) if d["stop"]}
    for r in all_:
        if r["state"] == "next" and r["txn"] in stopped:  # it does not keep to its order: nothing is paid until a person decides
            r["state"] = "held"
    for day in (since, until):
        if day and not re.fullmatch(r"\d{4}-\d\d-\d\d", day):
            raise HTTPException(422, "the days must look like 2026-12-18")
    if state and state not in report.STATES:
        raise HTTPException(422, "no such state")
    checks = report.agree(paid, await get("ledger", "v1/paid", None), all_)
    if paid is not None and any(c["ok"] is False for c in checks):  # a payment of this moment may not stand in the journal yet
        with suppress(HTTPException, ValueError, KeyError, IndexError):
            await to_ledger()
            await transport()
        checks = report.agree(paid, await get("ledger", "v1/paid", None), all_)
    return all_, report.chosen(all_, since, until, state, vendor, q), checks


@app.get("/api/report")
async def report_page(since: str = "", until: str = "", state: str = "", vendor: str = "", q: str = Query("", max_length=100)):
    all_, some, checks = await purchases_report(since, until, state, vendor, q)
    return {"rows": some, "all": len(all_), "vendors": sorted({(r["gstin"] or r["vendor"], r["vendor"] or r["gstin"]) for r in all_ if r["vendor"] or r["gstin"]}, key=lambda x: x[1].lower()), "states": report.STATES, "totals": report.totals(some), "checks": checks}


@app.get("/api/report.csv")
async def report_csv(since: str = "", until: str = "", state: str = "", vendor: str = "", q: str = Query("", max_length=100)):
    _, some, _ = await purchases_report(since, until, state, vendor, q)
    return Response(report.table(some), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="purchases_{today().isoformat()}.csv"'})


async def payment_history(since: str, until: str, kind: str, party: str, state: str, q: str) -> tuple[list[dict], list[dict]]:
    for day in (since, until):
        if day and not re.fullmatch(r"\d{4}-\d\d-\d\d", day):
            raise HTTPException(422, "the days must look like 2026-12-18")
    if kind and kind not in report.KINDS or state and state not in report.STANDS:
        raise HTTPException(422, "no such kind or state")
    trip = {y["record_id"]: t["txn_id"] for t in (await ask("transactions", "GET", "v1/transactions")).json() for y in t["links"] if y["module"] == "payments"}
    all_ = report.history((await ask("payments", "GET", "v1/money")).json(), trip)
    return all_, report.picked(all_, since, until, kind, party, state, q)


@app.get("/api/report/payments")
async def payments_page(since: str = "", until: str = "", kind: str = "", party: str = Query("", max_length=200), state: str = "", q: str = Query("", max_length=100)):
    """The history of the payments: goods, truck service or both, for all companies or for one."""
    all_, some = await payment_history(since, until, kind, party, state, q)
    names = {report.flat(r["party"]): r["party"] for r in all_ if r["party"] and (not kind or r["kind"] == kind)}
    return {"rows": some, "all": len(all_), "parties": sorted(names.values(), key=str.lower), "kinds": report.KINDS, "states": report.STANDS, "totals": report.paid_sums(some)}


@app.get("/api/report/payments.csv")
async def payments_csv(since: str = "", until: str = "", kind: str = "", party: str = Query("", max_length=200), state: str = "", q: str = Query("", max_length=100)):
    _, some = await payment_history(since, until, kind, party, state, q)
    return Response(report.table(some, report.HISTORY, {"kind": report.KINDS, "state": report.STANDS}), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="payments_{today().isoformat()}.csv"'})


# ---------------------------------------------------------------- the log of the gate
RESULT = {"go": "Papers in order", "hold": "Stopped", "person": "Needs a person", "running": "Being checked", "choose": "Choose the papers", "unread": "Number not read", "nopapers": "No papers for this number", "aside": "Needs no papers"}


async def log(since: str, until: str) -> dict:
    seen = [s for s in (await ask("camera", "GET", "v1/sightings?limit=0")).json() if s["state"] in ("truck", "aside")] if "camera" in ADDRESS else []
    checked, txn, all_ = await trips(0)
    record, back = {r["id"]: r for r in checked}, {}
    for r in checked:
        if r["id"] in txn:
            back.setdefault(txn[r["id"]], r)  # the newest papers of the trip
    out = []
    for s in sorted(seen, key=lambda s: (s["at"], s["id"]), reverse=True):
        if not since <= s["at"][:10] <= until:
            continue
        sure = bool(s["plate"] and s["plate"]["state"] == "sure")
        mine = [back.get(t) for t in s["txns"]]
        fit = [] if mine else [r for r in checked if r["id"] in txn and comes_with(r, s)]
        near = [txn[r["id"]] for r in checked if not mine and not fit and sure and r["ahead"] and r["id"] in txn and any(pairing.almost(s["plate"]["value"], v) for v in r["vehicles"])]
        if s["state"] == "aside":
            state = "aside"
        elif mine:
            state = next((k for k in ("hold", "running", "person", "go") if k in {r["outcome"].lower() if r else "running" for r in mine}), "running")
        else:
            state = "unread" if not sure else "choose" if fit else "nopapers"
        out.append({"id": s["id"], "at": s["at"], "clock": s.get("clock") or "", "source": s["source"], "plate": s["plate"]["value"] if s["plate"] else None, "sure": sure, "state": state, "result": RESULT[state],
                    "why": [w for r in mine if r for w in r["why"]], "note": " ".join(r["note"] for r in mine if r and r["outcome"] != "GO"), "invoice": ", ".join(r["invoice"] or "?" for r in mine if r), "until": next((r["until"] for r in mine if r), None),
                    "trips": [{"txn_id": t, "links": all_[t]["links"]} for t in s["txns"] if t in all_], "could": [txn[r["id"]] for r in fit], "near": near})
    waiting = [{"txn_id": txn[r["id"]], "vehicles": r["vehicles"], "invoice": r["invoice"], "until": r["until"], "outcome": r["outcome"]} for r in record.values() if r["ahead"] and r["id"] in txn and back[txn[r["id"]]] is r]
    return {"rows": out, "waiting": waiting}


def span(since: str, until: str) -> tuple[str, str]:
    try:
        a, b = date.fromisoformat(since) if since else today() - timedelta(days=30), date.fromisoformat(until) if until else max(today(), date.today())
    except ValueError as exc:
        raise HTTPException(422, "the days must look like 2026-12-18") from exc
    return a.isoformat(), b.isoformat()


async def period(since: str, until: str) -> tuple[str, str, dict]:
    """-> first day, last day, the log of these days. Without a choice: the last 30 days, from the first truck in them to the last one."""
    a, b = span(since, until)
    x = await log(a, b)
    if days := [r["at"][:10] for r in x["rows"]]:
        a, b = a if since else min(days), b if until else max(days)
    return a, b, x


@app.get("/api/arrivals")
async def arrivals(since: str = "", until: str = ""):
    a, b, x = await period(since, until)
    return {**x, "since": a, "until": b}


@app.get("/api/arrivals.csv")
async def arrivals_csv(since: str = "", until: str = ""):
    a, b, x = await period(since, until)
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(["Trip", "Day of arrival", "Time", "Number plate", "Camera or folder", "Result", "Reason", "Tax invoice", "E-way bill valid until"])
    safe = lambda v: "'" + v if v[:1] in "=+-@\t\r" and v else v  # noqa: E731  a table program must not take a text for a formula
    for r in x["rows"]:
        w.writerow([safe(str(v or "")) for v in (" ".join(t["txn_id"] for t in r["trips"]), r["at"][:10], r["at"][11:19], r["plate"], r["source"], r["result"], "; ".join(r["why"]), r["invoice"], r["until"])])
    return Response("\ufeff" + f.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="arrivals_{a}_{b}.csv"'})


@app.post("/api/arrivals/report")
async def arrivals_report(since: str = "", until: str = ""):
    """The program counts, Patram writes."""
    a, b, x = await period(since, until)
    rows, say_day = x["rows"], lambda d: f"{date.fromisoformat(d).day} {date.fromisoformat(d):%B %Y}"
    if not rows:
        return {"text": "No truck came in these days.", "by": "engine"}
    count = {k: sum(r["state"] == k for r in rows) for k in RESULT}
    days = say_day(a) if a == b else f"{say_day(a)} to {say_day(b)}"
    facts = [f"Period: {days}.", f"Trucks that came: {len(rows)}.", *(f"{RESULT[k]}: {v}." for k, v in count.items() if v)]
    bad = [r for r in rows if r["state"] in ("hold", "person", "nopapers", "unread", "choose")]
    for r in bad[:5]:
        facts.append(f"Truck {r['plate'] if r['sure'] else 'with a number that was not read'}, {say_day(r['at'][:10])} at {r['at'][11:16]}: {r['result']}" + (f", because this check did not pass: {r['why'][0]}." if r["why"] else "."))
    return (await ask("trucks", "POST", "v1/report", json={"facts": facts, "must": [str(len(rows)), *(r["plate"] for r in bad[:5] if r["sure"])]})).json()


class About(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@app.post("/api/truck")
async def truck(x: About):
    """A question about the state of one truck. {} if it is no such question: then the archive is asked."""
    number = truck_status.asked(x.question)
    if not number:
        return {}
    all_, _, _ = await purchases_report("", "", "", "", "")
    try:
        gate = (await log("0000", "9999"))["rows"]
    except HTTPException:  # no camera module
        gate = []
    try:
        w = (await ask("library", "GET", f"v1/news?number={number}")).json()
        reports = [{**n, "title": r.get("title") or r["url"], "site": r["site"], "date": r.get("date"), "url": r["url"]} for r in w["reports"] for n in r.get("numbers", [])]
    except HTTPException:
        w, reports = None, []
    out = truck_status.look(number, all_, gate, w["rulings"] if w else None, reports, *((w["endings"], w["pages"]) if w else ()))
    try:
        said = (await ask("trucks", "POST", "v1/report", json={"facts": out["facts"], "about": "truck", "must": out["must"]})).json()
    except HTTPException:
        said = {"text": " ".join(out["facts"]), "by": "engine"}
    return {**out, "text": said["text"], "by": said["by"]}


# ---------------------------------------------------------------- phones
@app.get("/api/phones")
def phones():
    return {"phones": accounts.phones(), "addresses": PHONE, "app": (HERE / "static" / "g2b.apk").exists()}


@app.post("/api/phones/code")
def phones_code(x: accounts.Code | None = None):
    return accounts.phone_code(x.role if x else "transport")


@app.post("/api/phones/{i}/remove")
def phones_remove(i: int):
    accounts.forget_phone(i)
    return {"ok": True}


@app.post("/api/phone/join")
def phone_join(x: accounts.Joining, request: Request):
    key, role = accounts.join_phone(x) if x.code.strip() else accounts.open_phone(x, request.client.host if request.client else "")
    return {"key": key, "company": (accounts.company() or {}).get("name", ""), "role": role}


def only(request: Request, *roles: str) -> None:
    if request.state.phone["role"] not in roles:
        raise HTTPException(403, f"This phone was joined for the {request.state.phone['role']} side. Join it again with a code for the {roles[0]} side")


@app.post("/api/phone/papers", status_code=201)
async def phone_papers(request: Request, files: list[UploadFile], note: Annotated[str, Form(max_length=80)] = "", key: Annotated[str, Form(max_length=80)] = ""):
    only(request, "transport", "staff")
    return await handed(request, "inbox", "v1/phone", files, {"who": request.state.phone["name"], "note": note, "key": key})


@app.post("/api/phone/gate", status_code=201)
async def phone_gate(request: Request, files: list[UploadFile], key: Annotated[str, Form(max_length=80)] = ""):
    only(request, "transport", "staff")
    return await handed(request, "camera", "v1/photos", files, {"source": f"Phone {request.state.phone['name']}"[:80], "key": key})


@app.get("/api/phone/trucks")
async def phone_trucks(request: Request, vehicle: Annotated[str, Query(max_length=20)] = ""):
    """What was decided about the papers. Staff of the company sees the newest trucks; a driver or truck owner only the truck whose whole number is typed."""
    only(request, "transport", "staff")
    plain = lambda v: re.sub(r"[^A-Z0-9]", "", (v or "").upper())  # noqa: E731
    want = plain(vehicle)
    if request.state.phone["role"] == "transport" and len(want) < 6:
        raise HTTPException(422, "Type the whole number of your truck")
    day = lambda d: f"{date.fromisoformat(d[:10]):%d %B %Y}".lstrip("0")  # noqa: E731
    say = []
    for p in (await ask("passes", "GET", "v1/passes")).json():
        if want and plain(p.get("vehicle")) != want:
            continue
        word = {"GO": "GO: the papers agree", "HOLD": "HOLD: the papers do not agree", "PERSON": "A person is looking at the papers"}[p["outcome"]]
        until = f". E-way bill valid until {day(p['until'])}" if p["outcome"] == "GO" and p.get("until") and not p["arrived"] else ""
        say.append(f"{p.get('vehicle') or 'Number not read'} ({p['txn']})\n{word}{until}{'. Arrived ' + day(p['arrived']) if p['arrived'] else ''}")
        if len(say) == (3 if want else 10):
            break
    return {"say": "\n\n".join(say) or ("No papers of this truck yet" if want else "No truck yet"), "trucks": len(say)}


# the phone of a shop: bills go straight into the purchase books, sales and expenses into the ledger
_bills: dict[str, dict] = {}


@app.post("/api/phone/bills", status_code=201)
async def phone_bills(request: Request, files: list[UploadFile], key: Annotated[str, Form(max_length=80)] = ""):
    """Every picture is one bill, and every bill gets its ID."""
    only(request, "shop")
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        raise HTTPException(413, "too large: at most 45 MB at once")
    who, seen = request.state.phone, _bills.setdefault(f"{request.state.phone['id']}/{key}" if key else os.urandom(8).hex(), {})  # sent again after a lost answer: go on where it stopped
    for k, f in enumerate(files[:20]):
        if k not in seen:
            rec = await to_books([("files", (f"phone_{f.filename or 'photo.jpg'}", await f.read(), "application/octet-stream"))])
            seen[k] = await id_for("books", rec, f"{who['name']}, bill by phone")
            await happened(seen[k], "papers", f"A bill came in from the phone {who['name']}", key=f"phone:{seen[k]}")
    return {"ok": True, "pages": len(seen), "ids": list(seen.values())}


@app.post("/api/phone/entry", status_code=201)
async def phone_entry(request: Request):
    only(request, "shop")
    try:
        x = json.loads((await request.body())[:20_000])
        body = {k: x[k] for k in ("kind", "date", "amount", "way", "account", "rate", "cash", "bank", "credit", "note", "once") if k in x}
        if body["kind"] not in ("sale", "expense", "stock"):
            raise ValueError
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        raise HTTPException(422, "a phone can enter sales, expenses and a stock count") from exc
    return (await ask("ledger", "POST", "v1/entries", json={**body, "by": f"Phone {request.state.phone['name']}"[:80]})).json()


@app.get("/api/phone/shop")
async def phone_shop(request: Request):
    only(request, "shop")
    bills = (await ask("books", "GET", "api/state")).json()["bills"]
    look = [{"id": b["id"], "supplier": (b.get("values") or {}).get("supplier_name") or "Bill", "total": (b.get("values") or {}).get("grand_total"), "state": b["state"]} for b in reversed(bills)]
    x = (await ask("ledger", "GET", "v1/brief")).json()
    n = sum(b["state"] in ("review", "failed") for b in bills)
    say = [f"Sold today: {x['sold_today']:,.0f}", f"Sold this month: {x['sold_month']:,.0f}", f"Bills in the books this month: {x['bills_month']}", f"To pay to suppliers: {x['to_pay']:,.0f}", f"GST credit to use: {x['credit']:,.0f}",
           *([f"GST credit on hold: {x['on_hold']:,.0f}"] if x["on_hold"] else []), *([f"Bills that need you on the computer: {n}"] if n else [])]
    return {"say": "\n".join(say), **x, "look": n, "reading": sum(b["state"] in ("queued", "reading") for b in bills), "last": look[:5]}


async def handed(request: Request, module: str, path: str, files: list[UploadFile], data: dict) -> dict:
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        raise HTTPException(413, "too large: at most 45 MB at once")
    blobs = [("files", (f.filename or "photo.jpg", await f.read(), "application/octet-stream")) for f in files]
    return (await ask(module, "POST", path, files=blobs, data=data)).json()


# ---------------------------------------------------------------- other programs hand over documents for the library
@app.post("/api/documents", status_code=201)
async def documents_in(request: Request, files: list[UploadFile], folder: Annotated[str, Form(max_length=200)] = ""):
    return await handed(request, "library", "v1/documents", files, {"way": "api", "origin": request.state.program["name"], "folder": folder})


@app.get("/api/documents/{i}")
async def documents_state(i: int, request: Request):
    """Is it read yet? A key cannot read the documents themselves, and it asks only for those that it sent."""
    d = (await ask("library", "GET", f"v1/documents/{i}")).json()
    if d.get("origin") != request.state.program["name"]:
        raise HTTPException(404, "no such document")
    return {k: d[k] for k in ("id", "name", "state", "pages", "said")}


@app.post("/api/purchase-orders", status_code=201)
async def orders_in(request: Request, files: list[UploadFile], kind: Annotated[Literal["po", "contract"], Form()] = "po"):
    """One purchase order or contract. Patram reads it; it counts only after a person confirmed it in G2B."""
    o = await handed(request, "orders", "v1/orders", files, {"kind": kind})
    await ask("orders", "POST", f"v1/orders/{o['id']}/came", json={"way": "api", "sender": request.state.program["name"], "to": [], "at": datetime.now().isoformat(timespec="seconds")})
    return {"id": o["id"], "kind": o["kind"], "state": o["state"], "pages": o["pages"]}


@app.get("/api/purchase-orders/{i}")
async def orders_state(i: int, request: Request):
    """Is it read and confirmed yet? A key cannot read prices or vendors, and it asks only for the orders that it sent."""
    o = (await ask("orders", "GET", f"v1/orders/{i}")).json()
    if o.get("via") != "api" or (o.get("came") or {}).get("sender") != request.state.program["name"]:
        raise HTTPException(404, "no such order")
    return {"id": o["id"], "kind": o["kind"], "state": o["state"], "number": o["values"].get("order_number"), "confirmed": o["confirmed"]}


@app.get("/api/programs")
def programs():
    return {"programs": accounts.programs(), "addresses": PHONE}


@app.post("/api/programs", status_code=201)
def programs_add(x: accounts.Program):
    return {"key": accounts.add_program(x)}


@app.post("/api/programs/{i}/remove")
def programs_remove(i: int):
    accounts.forget_program(i)
    return {"ok": True}


# ---------------------------------------------------------------- papers that a search found outside the archive
class Take(BaseModel):
    key: str = Field(max_length=150)
    folder: str = Field("", max_length=300)


async def place(i: str) -> dict:
    x = next((p for p in (await ask("inbox", "GET", "v1/search")).json() if p["id"] == i), None)
    if not x:
        raise HTTPException(404, "This place is no longer connected")
    return x


@app.get("/api/outside/{i}")
async def outside(i: str, q: str):
    """The inbox module knows the places, the library knows the archive; this joins the two."""
    x = await place(i)
    got = (await ask("inbox", "GET", f"v1/search/{x['id']}", params={"q": q})).json()
    about = lambda h: " ".join((h["name"], h["title"], h["who"], h["sender"], re.sub(r"[\x01\x02]", "", h["text"])))[:2000]  # noqa: E731
    known = (await ask("library", "POST", "v1/known", json={"papers": [{"sha": h["sha"], "text": about(h)} for h in got["hits"]]})).json() if got["hits"] else []
    return {**got, "place": x, "hits": [{**h, **k} for h, k in zip(got["hits"], known)]}


@app.post("/api/outside/{i}/take", status_code=201)
async def outside_take(i: str, t: Take):
    """A person puts one of these papers into the archive. Patram reads it there, and it is compared with the invoices."""
    x = await place(i)
    r = await ask("inbox", "GET", f"v1/search/{x['id']}/file", params={"key": t.key})
    name = unquote(r.headers["content-disposition"].split("utf-8''")[-1])
    got = (await ask("library", "POST", "v1/documents", files=[("files", (name, r.content, "application/octet-stream"))], data={"way": x["where"], "origin": unquote(r.headers.get("x-origin", "")), "folder": t.folder})).json()[0]
    if got["state"] == "refused":
        raise HTTPException(422, got["why"])
    return got


@app.get("/hooks/google")
async def google(request: Request):
    try:
        await ask("inbox", "GET", "hooks/google", params={k: request.query_params.get(k, "")[:2000] for k in ("state", "code", "error")})
        said = "Google Drive is connected."
    except HTTPException as exc:
        said = html.escape(str(exc.detail))
    return HTMLResponse(f'<!doctype html><meta charset="utf-8"><title>G2B</title><p>{said}</p><p><a href="/#/settings/sources">Back to G2B</a></p>', headers={"Content-Security-Policy": "default-src 'none'", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"})


@functools.lru_cache(maxsize=1)
def simulated() -> dict:
    """The papers of the trucks on the page "Accuracy Results": truck -> its pages. Only these files are ever sent."""
    home, out = ROOT / "track1" / "dispatch", {}
    for t in json.loads((HERE / "static" / "simulations.json").read_text(encoding="utf-8"))["trucks"]:
        out[t["id"]] = [home / t["set"] / p for p in t["pages"]]
    return out


@app.get("/api/simulations/{case}/{page}")
def simulated_page(case: str, page: int):
    pages = simulated().get(case, [])
    if not 1 <= page <= len(pages) or not pages[page - 1].exists():
        raise HTTPException(404, "no such page")
    return FileResponse(pages[page - 1], media_type="image/jpeg")


@functools.lru_cache(maxsize=1)
def tested() -> dict:
    """The papers of the cases of Tracks 2, 3 and 4 on the page "Test results": (track, case) -> its pages. Only these files are ever sent."""
    all_ = json.loads((HERE / "static" / "cases.json").read_text(encoding="utf-8"))
    return {(track, c["id"].replace("/", ":")): [ROOT / p for p in c["pages"]] for track, cases in all_.items() for c in cases}


@app.get("/api/evidence/{track}/{case}/{page}")
def tested_page(track: str, case: str, page: int):
    pages = tested().get((track, case), [])
    if not 1 <= page <= len(pages) or not pages[page - 1].exists():
        raise HTTPException(404, "no such page")
    return FileResponse(pages[page - 1], media_type="image/jpeg")


@app.get("/api/samples")
def samples():
    more = json.loads((HERE / "scenarios" / "index.json").read_text(encoding="utf-8")) if os.environ.get("SUITE_SCENARIOS") else []
    return json.loads((HERE / "samples" / "index.json").read_text(encoding="utf-8")) + more


@app.get("/api/samples/{name}")
def sample(name: str):
    if name not in {s["file"] for s in samples()}:
        raise HTTPException(404, "no such sample")
    own = HERE / "samples" / name
    return FileResponse(own if own.exists() else HERE / "scenarios" / "papers" / name)


# what only the server itself tells the modules; a page has no business there
INTERNAL = re.compile(r"freight/v1/trips(/\d+/payment)?|inbox/v1/items/\d+/(claim|started|release)|inbox/v1/anything/\d+/(claim|placed)|passes/v1/passes|trucks/v1/records/\d+/arrival|transactions/v1/transactions/[^/]+/events|(billing|orders)/company|ledger/feed|passes/v1/letters|orders/v1/deliveries(/[^/]+/release)?|orders/v1/orders/\d+/(match|sent|came)")


async def passed(module: str, i: int) -> bool:
    """Did this step really pass? Asked from the module that did it."""
    r = (await ask("books", "GET", f"api/bills/{i}") if module == "books" else await ask("payments" if module == "transport" else module, "GET", f"v1/records/{i}")).json()
    if module == "books":
        return r["state"] == "done"
    if module in ("payments", "transport"):
        return r["state"] == "paid"
    return r["state"] == "ready" and (r["decision"] or r["outcome"]) == {"trucks": "GO", "invoices": "APPROVE"}.get(module, r["decision"] or r["outcome"])


async def true_state(request: Request) -> None:
    try:
        x = await request.json()
        module, i, status = str(x["module"]), int(x["record_id"]), x["status"]
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, "the state is not complete") from exc
    if status == "ok" and module in ("trucks", "invoices", "books", "payments", "transport") and not await passed(module, i):
        raise HTTPException(409, "this step has not passed")


@app.api_route("/api/{module}/{path:path}", methods=["GET", "POST"])
async def module_call(module: str, path: str, request: Request):
    if module not in PUBLIC or not path.startswith(("v1/", "openapi.json")):
        raise HTTPException(404, "no such module")
    if request.method == "POST" and INTERNAL.fullmatch(f"{module}/{path}"):
        raise HTTPException(403, "only G2B itself writes this")
    if request.method == "POST" and (module, path) == ("transactions", "v1/status"):
        await true_state(request)
    if module == "payments" and request.method == "POST":
        await agreed(path, request)
    if module == "orders" and request.method == "POST":
        await may_release(path, request)
    r = await forward(module, path, request)
    if (module, path) in (("inbox", "v1/sources"), ("passes", "v1/account")) and r.status_code == 200 and not request.state.who["root"]:  # the end of a key is for root
        clean = lambda s: {k: v for k, v in s.items() if k not in ("verify", "secret_end")}  # noqa: E731
        x = clean(json.loads(r.body))
        return JSONResponse({**x, "sources": [clean(s) for s in x["sources"]]} if "sources" in x else x)
    return r


async def agreed(path: str, request: Request) -> None:
    """No payment while the purchase does not keep to its order, or while the archive says that this invoice does not keep to what was agreed, unless a person accepted it with a reason."""
    links = [(t["txn_id"], y) for t in (await ask("transactions", "GET", "v1/transactions")).json() for y in t["links"]]
    if path == "v1/records":
        await request.body()  # kept by the request, so that it can still be handed on
        txn = (await request.form()).get("txn")
        if not txn:
            raise HTTPException(422, "a payment belongs to a purchase: send its ID as txn")
        try:
            kind = json.loads((await request.form()).get("bill") or "{}").get("kind", "goods")
        except (ValueError, TypeError, AttributeError) as exc:
            raise HTTPException(422, "the values of the bill are not complete") from exc
        if kind != "goods":  # the amount for a transport is worked out here, never taken from a page
            raise HTTPException(403, "the transport is paid from the page Freight & Rates")
        bill = json.loads((await request.form()).get("bill") or "{}")
        await prices_agreed(txn, links)
        await as_in_the_books(txn, bill, [y for t, y in links if t == txn])
        if "orders" in ADDRESS:
            await by_order(txn, bill)
    elif m := re.fullmatch(r"v1/records/(\d+)/(approve|pay|account|proof|retry)", path):
        txn = next((t for t, y in links if y["module"] == "payments" and y["record_id"] == int(m[1])), None)
        if m[2] in ("approve", "pay"):
            bill = (await ask("payments", "GET", f"v1/records/{m[1]}")).json()["bill"]
            if bill["kind"] == "goods":
                if not txn:
                    raise HTTPException(409, "This payment belongs to no purchase, so nothing shows what it is for")
                await steps_passed(bill, {y["module"]: y["record_id"] for t, y in sorted(links, key=lambda x: x[1]["record_id"]) if t == txn})
                if "orders" in ADDRESS:
                    await by_order(txn)
        await prices_agreed(txn, links)


async def prices_agreed(txn: str | None, links: list) -> None:
    """The archive has compared the invoice with the agreed prices, and nothing in it stops the payment."""
    if "library" not in ADDRESS:
        return
    record = max((y["record_id"] for t, y in links if t == txn and y["module"] == "invoices"), default=0)
    if not record:  # a purchase that began with the bill has no checked invoice to compare
        return
    x = (await ask("library", "GET", f"v1/matches?txn={txn}&record={record}")).json()
    if not x["ready"]:
        raise HTTPException(425, "This invoice is still being compared with the agreed prices. Try again in a few seconds")
    if x.get("unread"):
        raise HTTPException(409, f"Patram could not read this price paper of the vendor: {x['unread'][0]}. Open the archive and let it be read again, or remove it")
    if any(f["stop"] and not f["accepted"] for f in x["found"]):
        raise HTTPException(409, "This invoice does not fit to a paper in the archive. Look at both papers first")


async def steps_passed(bill: dict, last: dict[str, int]) -> None:
    """Every step that this purchase has is named by its payment, with its true state at this moment, and the truck has come."""
    said = bill.get("steps") or {}
    for m, name in MODULE_NAME.items():
        if m in said and m not in last or said.get(m) == "ok" and not await passed(m, last[m]):
            raise HTTPException(409, f"the step {name} has not passed for this purchase")
        if m in last and m not in said:
            raise HTTPException(409, f"the payment does not name the step {name} of this purchase")
    if "trucks" in last:
        if (await ask("trucks", "GET", f"v1/records/{last['trucks']}")).json()["arrived"] == AHEAD:
            raise HTTPException(409, "The truck has not come yet. The payment follows when the gate has seen it")
        flat = lambda x: re.sub(r"[^A-Z0-9]", "", str(x or "").upper())  # noqa: E731
        for r in (await ask("trucks", "GET", f"v1/gate?record={last['trucks']}")).json():  # the GO of one truck does not pay the goods of another
            for name, gate, paid in (("invoice", r["invoice"], bill.get("invoice_number")), ("seller", r["seller"], bill.get("supplier_gstin"))):
                if gate and paid and flat(gate) != flat(paid):
                    raise HTTPException(409, f"The truck papers of this purchase name another {name} ({gate}) than the bill ({paid})")


async def as_in_the_books(txn: str, bill: dict, links: list[dict]) -> None:
    """The amount, the numbers and the steps of a payment are those of the modules. A page that sends others is refused."""
    last = {y["module"]: y["record_id"] for y in sorted(links, key=lambda y: y["record_id"])}
    if "books" not in last:
        raise HTTPException(409, "This purchase is not in the books yet, so there is nothing to pay" if last else "There is no such purchase")
    await steps_passed(bill, last)
    v = (await ask("books", "GET", f"api/bills/{last['books']}")).json().get("values") or {}
    flat = lambda x: re.sub(r"[^A-Z0-9]", "", str(x or "").upper())  # noqa: E731
    same = all(flat(bill.get(k)) == flat(v.get(k)) for k in ("supplier_gstin", "invoice_number", "invoice_date"))
    try:
        same = same and (bill.get("grand_total") is None) == (v.get("grand_total") is None) and abs(float(bill.get("grand_total") or 0) - float(v.get("grand_total") or 0)) < 0.005
    except (TypeError, ValueError):
        same = False
    if not same:
        raise HTTPException(409, "the values of a payment are those of the bill in the books and cannot be changed")


MODULE_NAME = {"trucks": "Gate", "invoices": "Check", "books": "Books"}


async def not_paid(i: int) -> None:
    """A bill with a payment stays as it is, whoever asks."""
    for t in (await ask("transactions", "GET", "v1/transactions")).json():
        if any((y["module"], y["record_id"]) == ("books", i) for y in t["links"]):
            for y in t["links"]:
                if y["module"] == "payments" and (p := (await ask("payments", "GET", f"v1/records/{y['record_id']}")).json())["state"] != "rejected":
                    raise HTTPException(409, f"this bill has a payment ({p['state']}), so it stays as it is")


@app.api_route("/books/{path:path}", methods=["GET", "POST"])
async def books(path: str, request: Request):
    if request.method == "POST" and "payments" in ADDRESS and (m := re.fullmatch(r"api/bills/(\d+)/(field|items|duplicate|remove|done)", path)):
        await not_paid(int(m[1]))
    return await forward("books", path, request)


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


mimetypes.add_type("application/vnd.android.package-archive", ".apk")  # so a phone offers to install it
app.mount("/static", StaticFiles(directory=Path(HERE / "static")), name="static")

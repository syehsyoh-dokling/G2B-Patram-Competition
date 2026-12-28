"""Purchase bills to books: the app. Runs on this computer only (127.0.0.1).

  python track4/app.py                                            # demo: saved answers, no key, no GPU, no network
  python track4/app.py --mode hosted                              # hosted Patram (key: see README); images leave this computer
  python track4/app.py --mode own --server http://localhost:8000/v1   # Patram on your own GPU (vLLM)
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import threading
import time
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

import ask_books
import bills as B
import books
import engine as E
import readers
from store import Store

HERE = Path(__file__).resolve().parent
DEMO = HERE / "demo"
STATIC = HERE / "static"
DEMO_DAY = date(2026, 11, 15)  # the demo always shows the same day, so its bills keep the same status
MAX_FILES, MAX_BYTES, MAX_SIDE = 100, 20_000_000, 4000
TEXT = json.loads((STATIC / "text.json").read_text(encoding="utf-8"))


class FieldIn(BaseModel):
    field: str
    value: str | None = None


class ItemsIn(BaseModel):
    items: list[tuple[float, float]]


class KeepIn(BaseModel):
    keep: bool


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)


class SettingsIn(BaseModel):
    own_gstin: str


def clean_image(data: bytes) -> tuple[bytes, str]:
    """(bytes, ending) of an upright picture without camera data such as the place where it was taken."""
    try:
        Image.open(io.BytesIO(data)).verify()
        img = Image.open(io.BytesIO(data))
        if img.width * img.height > 60_000_000:
            raise ValueError("too large")
        if img.format in ("PNG", "JPEG") and max(img.size) <= MAX_SIDE and not img.getexif():
            img.load()
            return data, ".png" if img.format == "PNG" else ".jpg"
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((MAX_SIDE, MAX_SIDE))
    except Exception as exc:
        raise HTTPException(415, "not_an_image") from exc
    out = io.BytesIO()
    img.save(out, "JPEG", quality=92)
    return out.getvalue(), ".jpg"


def view(b: dict, everyone: list[dict], own: str, today: date) -> dict:
    """What the page needs to know about one bill."""
    out = {k: b[k] for k in ("id", "name", "state", "error", "title", "created", "sec", "calls")}
    if not b["fields"]:
        return out
    v = {n: f["value"] for n, f in b["fields"].items()}
    earlier = [{"id": o["id"], "digest": o["digest"], "values": {n: f["value"] for n, f in o["fields"].items()}}
               for o in everyone if o["fields"] and (o["id"] < b["id"] if o["state"] == b["state"] or "done" not in (o["state"], b["state"]) else o["state"] == "done")]  # what is in the books was there first
    other, kind = (None, None) if b["keep_duplicate"] else books.duplicate_of(v, b["digest"], earlier)
    state, why = books.itc(v, b["items"], b["title"], today, own, kind == "duplicate")
    split, _ = B.rate_split(v, b["items"])
    warn = B.problems(v, b["items"], today)
    return {**out, "fields": b["fields"], "values": v, "items": b["items"], "split": split, "warnings": warn,
            "doubt": [n for n, f in b["fields"].items() if f["status"] in ("check", "unread")],
            "duplicate": {"of": other, "kind": kind} if kind else None, "itc": state, "itc_why": why, "tax": books.tax(v)}


def create_app(folder: Path, reader, mode: str = "demo", server: str = "", workers: int = 1, today=date.today, ask=None, locked: bool = False) -> FastAPI:
    """locked: a person completes only the values that are in doubt; every other value, and a bill in the books, stays as it was printed.
    ask(prompt, max_tokens) -> text: Patram without a picture, for questions and notes; None = saved answers only."""
    ask = ask or ask_books.DemoAsk(DEMO)
    store = Store(folder)
    wake, stop = threading.Event(), threading.Event()

    def views() -> list[dict]:
        rows, own = store.bills(), store.setting("own_gstin")
        return [view(b, rows, own, today()) for b in rows]

    def one(i: int) -> dict:
        b = store.bill(i)
        if not b:
            raise HTTPException(404, "no_such_bill")
        v = view(b, store.bills(), store.setting("own_gstin"), today())
        if locked and "fields" in v:
            v["open"] = [n for n, f in v["fields"].items() if f["status"] in ("check", "unread", "person")] if v["state"] == "review" else []
        return v

    def settle(i: int) -> dict:
        """A bill without any doubt goes to the books by itself; everything else waits for a person."""
        v = one(i)
        if v["state"] == "review" and not v["doubt"] and not v["duplicate"] and v["itc"] != "blocked" and not v["warnings"]:
            store.update(i, state="done")
            v["state"] = "done"
        return v

    def read_one(b: dict) -> None:
        try:
            t = time.time()
            ask = B.ahead(reader.page(folder / "images" / b["file"]))
            got = B.read_bill(ask, today(), store.setting("own_gstin") or "")
            try:
                B.check_lines(ask, got)
            except readers.NoSavedAnswer:  # sample bills saved before this check
                pass
            with store.lock:  # nobody sees the bill between the two steps, as if it waited for a person
                store.update(b["id"], state="review", error=None, reading=got, fields=got["fields"], items=got["items"], title=got["title"],
                             sec=round(time.time() - t, 2), calls=len(ask.sec))
                settle(b["id"])
        except readers.NoSavedAnswer:
            store.update(b["id"], state="failed", error="demo_only")
        except Exception as exc:  # the reason may hold an address or a key, so only its type is printed
            print("reading failed:", type(exc).__name__, flush=True)
            store.update(b["id"], state="failed", error="reader_error")

    def work() -> None:
        while not stop.is_set():
            b = store.take()
            if b:
                read_one(b)
            else:
                wake.wait(1)
                wake.clear()

    @asynccontextmanager
    async def life(_):
        threads = [threading.Thread(target=work, daemon=True) for _ in range(workers)]
        for t in threads:
            t.start()
        yield
        stop.set()
        wake.set()
        for t in threads:
            t.join(timeout=5)
        store.close()

    app = FastAPI(title="Purchase bills to books", lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store

    @app.middleware("http")
    async def only_this_page(request: Request, call_next):
        # Another web page open in the same browser must not be able to read or change the books.
        if request.url.hostname not in ("127.0.0.1", "localhost", "testserver"):
            return JSONResponse({"detail": "wrong_host"}, 403)
        if request.method != "GET" and request.headers.get("x-bills") != "1":
            return JSONResponse({"detail": "wrong_page"}, 403)
        r = await call_next(request)
        r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'self'"
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Cache-Control"] = "no-store"
        return r

    def add(name: str, data: bytes) -> int:
        data, ending = clean_image(data)
        digest = hashlib.sha256(data).hexdigest()[:20]
        file = f"{digest}{ending}"
        (folder / "images" / file).write_bytes(data)
        i = store.add(Path(name or "bill").name[:80], file, digest)
        wake.set()
        return i

    @app.get("/api/state")
    def state():
        return {"mode": mode, "server": server, "own_gstin": store.setting("own_gstin"), "today": today().isoformat(),
                "demo_bills": len(list((DEMO / "bills").glob("*"))), "bills": [{k: v for k, v in b.items() if k != "items"} for b in views()]}

    @app.post("/api/bills")
    def upload(files: list[UploadFile]):
        if len(files) > MAX_FILES:
            raise HTTPException(413, "too_many")
        ids, bad = [], []
        for f in files:
            data = f.file.read(MAX_BYTES + 1)
            try:
                if len(data) > MAX_BYTES:
                    raise HTTPException(413, "too_large")
                ids.append(add(f.filename, data))
            except HTTPException as exc:
                bad.append({"name": f.filename, "error": exc.detail})
        return {"ids": ids, "bad": bad}

    @app.post("/api/demo")
    def demo():
        return {"ids": [add(p.name, p.read_bytes()) for p in sorted((DEMO / "bills").glob("*"))]}

    @app.get("/api/bills/{i}")
    def get_bill(i: int):
        return one(i)

    @app.get("/api/bills/{i}/image")
    def image(i: int):
        b = store.bill(i)
        if not b:
            raise HTTPException(404, "no_such_bill")
        return FileResponse(folder / "images" / b["file"])

    @app.post("/api/bills/{i}/retry")
    def retry(i: int):
        if one(i)["state"] != "failed":
            raise HTTPException(409, "not_failed")
        store.update(i, state="queued", error=None)
        wake.set()
        return one(i)

    @app.post("/api/bills/{i}/field")
    def set_field(i: int, x: FieldIn):
        with store.lock:
            before = one(i)
            if x.field not in B.FIELDS or "fields" not in before:
                raise HTTPException(422, "no_such_field")
            if locked and x.field not in before["open"]:
                raise HTTPException(409, "locked")
            f, value = before["fields"][x.field], parse(x.field, x.value)
            changed = value != f["value"]
            new = {**before["fields"], x.field: {**f, "value": value, "status": "person", "why": None, "other": None}}
            if changed:
                # A slip while typing shows up as a check that passed before and fails now: ask once more.
                fresh = set(B.problems({n: y["value"] for n, y in new.items()}, before["items"], today())) - set(before["warnings"])
                mine = {"supplier_gstin": "supplier_gstin", "buyer_gstin": "buyer_gstin", "invoice_date": "date_range"}.get(x.field)
                code = mine if mine in fresh else None
                if x.field in B.AMOUNTS:
                    code = next((c for c in ("total_sum", "items_sum", "round_off", "tax_type", "tax_amount") if c in fresh), None)
                if x.field.endswith("gstin") and value and not E.gstin_ok(value):
                    code = "gstin_digit"
                if code:
                    new[x.field].update(status="check", why=code)
            store.update(i, fields=new, state="review")
            store.log(i, x.field, "correct" if changed else "confirm", f["value"], value, f["status"], f["why"])
            return settle(i)

    @app.post("/api/bills/{i}/items")
    def set_items(i: int, x: ItemsIn):
        with store.lock:
            before = one(i)
            if "fields" not in before:
                raise HTTPException(409, "not_read")
            if locked and before["state"] != "review":
                raise HTTPException(409, "locked")
            store.update(i, items=[list(r) for r in x.items], state="review")
            store.log(i, "items", "correct", json.dumps(before["items"]), json.dumps(x.items), "check", None)
            return settle(i)

    @app.post("/api/bills/{i}/duplicate")
    def duplicate(i: int, x: KeepIn):
        before = one(i)
        if not before.get("duplicate"):
            raise HTTPException(409, "not_a_duplicate")
        store.log(i, "duplicate", "keep" if x.keep else "remove", before["duplicate"]["of"], None, before["duplicate"]["kind"], None)
        if not x.keep:
            store.update(i, state="removed")
            return {"id": i, "state": "removed"}
        store.update(i, keep_duplicate=1)
        return settle(i)

    @app.post("/api/bills/{i}/done")
    def done(i: int):
        """A person puts a bill into the books although its input tax credit stays on hold."""
        with store.lock:
            v = one(i)
            if v["state"] != "review" or v["doubt"] or v["duplicate"]:
                raise HTTPException(409, "still_open")
            store.update(i, state="done")
            return one(i)

    @app.post("/api/bills/{i}/remove")
    def remove(i: int):
        one(i)
        store.update(i, state="removed")  # the picture and the log stay in the data folder
        return {"id": i, "state": "removed"}

    @app.post("/api/settings")
    def settings(x: SettingsIn):
        g = E.norm("supplier_gstin", x.own_gstin) or ""
        if g and not E.gstin_ok(g):
            raise HTTPException(422, "gstin_digit")
        store.setting("own_gstin", g)
        return {"own_gstin": g}

    def in_books() -> list[dict]:
        return [b for b in views() if b["state"] == "done"]

    @app.get("/api/register")
    def register():
        r = books.register(in_books())
        r["waiting"] = sum(b["state"] in ("queued", "reading", "review", "failed") for b in views())
        return r

    def words(make):
        try:
            return make()
        except Exception as exc:  # the reason may hold an address or a key, so only its type is printed
            print("no answer:", type(exc).__name__, flush=True)
            raise HTTPException(*((404, "demo_only") if type(exc).__name__ in ("NotCached", "NotInDemo") else (502, "reader_error"))) from exc

    @app.get("/api/examples")
    def examples():
        return list(ask_books.DemoAsk(DEMO).orders)

    @app.post("/api/ask")
    def ask_register(x: QuestionIn):
        """A question about the register: Patram writes the order, the engine calculates, Patram writes the sentence."""
        r = words(lambda: ask_books.answer(ask, x.question.strip(), in_books()))
        return {k: r[k] for k in ("text", "by", "found", "steps")}

    @app.post("/api/bills/{i}/note")
    def note(i: int):
        """A bill on hold: a message to the supplier, or a note for the owner. Nothing is sent."""
        b = one(i)
        if b.get("itc") != "blocked" or b["doubt"]:
            raise HTTPException(409, "still_open")
        r = words(lambda: ask_books.bill_note(ask, b))
        return {k: r[k] for k in ("text", "by", "to", "facts")}

    @app.get("/api/corrections")
    def corrections():
        """What persons confirmed, changed or removed, for an auditor. No page shows it yet."""
        return store.corrections()

    def download(text: str, name: str, kind: str) -> Response:
        return Response(text.encode("utf-8-sig" if kind == "text/csv" else "utf-8"), media_type=f"{kind}; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/export/register.csv")
    def csv_file():
        return download(books.to_csv(books.register(in_books()), TEXT["en"]["why"]), "purchase-register.csv", "text/csv")

    @app.get("/export/tally-ledgers.xml")
    def masters():
        return download(books.tally_masters(in_books()), "tally-1-ledgers.xml", "application/xml")

    @app.get("/export/tally-vouchers.xml")
    def vouchers():
        return download(books.tally_vouchers(in_books()), "tally-2-vouchers.xml", "application/xml")

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def parse(field: str, raw: str | None):
    """A value typed by a person, in the form the reader uses."""
    raw = (raw or "").strip()
    if not raw:
        if field.endswith("_gstin"):
            return None  # none printed on the bill
        raise HTTPException(422, "value_needed")
    if field in B.AMOUNTS:
        x = E.norm(field, raw)
    elif field == "invoice_date":
        x = E.printed_date(raw)
    elif field == "place_of_supply":
        x = B._state(raw)
        x = x if x in books.STATES else None
    elif field.endswith("_gstin"):
        x = E.norm(field, raw)
    else:
        x = raw[:200]
    if x is None:
        raise HTTPException(422, "bad_value")
    return x


def make_reader(mode: str, server: str):
    if mode == "demo":
        return readers.Saved(DEMO / "answers.jsonl")
    return readers.hosted(None) if mode == "hosted" else readers.own_server(server)


def make_ask(mode: str, server: str, folder: Path):
    if mode == "demo":
        return None
    from engines.patram import Text
    return Text(folder / "texts.jsonl", base_url=readers.HOSTED if mode == "hosted" else server, per_minute=30 if mode == "hosted" else 600)


def main() -> None:
    import uvicorn

    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["demo", "hosted", "own"], default="demo")
    ap.add_argument("--server", default="http://localhost:8000/v1", help="address of your own Patram server (--mode own)")
    ap.add_argument("--data", help="folder for bills and database (default: track4/data/<mode>)")
    ap.add_argument("--port", type=int, default=8040)
    a = ap.parse_args()
    server = {"demo": "", "hosted": urlparse(readers.HOSTED).hostname, "own": urlparse(a.server).hostname}[a.mode]
    folder = Path(a.data) if a.data else HERE / "data" / a.mode
    app = create_app(folder, make_reader(a.mode, a.server), a.mode, server,
                     workers=2 if a.mode != "demo" else 1, today=(lambda: DEMO_DAY) if a.mode == "demo" else date.today,
                     ask=make_ask(a.mode, a.server, folder))
    print(f"Open http://127.0.0.1:{a.port}  (mode: {a.mode}; stop with Ctrl+C)")
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()

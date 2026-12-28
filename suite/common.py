"""What every module shares: the token check, the Patram client, page pictures and a small record store.

A module never calls another module. Each one has its own process, its own API and its own data folder.
Settings come from the environment (set by suite/run.py or compose.yml):
  SUITE_TOKEN      shared secret between the UI server and the modules; empty = no check (one module run alone on this computer)
  SUITE_DATA       folder for data; every module uses its own subfolder
  SUITE_TODAY      fixed date for the demo, e.g. 2026-12-18; empty = the real date
  PATRAM_BASE_URL  where Patram answers (the shared gate, your own vLLM server, or the hosted API)
"""
from __future__ import annotations

import base64
import hmac
import io
import json
import os
import re
import sqlite3
import sys
import threading
import time
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from suite import archive

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
MAX_BYTES, MAX_PAGES, MAX_SIDE = 20_000_000, 8, 2600
PDF = threading.Lock()  # the PDF library cannot be used by two threads at once
AHEAD = "ahead"  # instead of a day of arrival: the papers are checked before the truck drives


def today() -> date:
    d = os.environ.get("SUITE_TODAY")
    return date.fromisoformat(d) if d else date.today()


def data_folder(name: str) -> Path:
    p = Path(os.environ.get("SUITE_DATA") or ROOT / "suite" / "data") / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def most(limit: int) -> int:
    """For LIMIT in SQLite. 0 is everything: reports and the journal must never lose the oldest records without a word."""
    return -1 if limit == 0 else max(1, min(limit, 1000))


def guard(app: FastAPI) -> FastAPI:
    """Only callers that know the token get past /health."""
    token = os.environ.get("SUITE_TOKEN", "")

    @app.middleware("http")
    async def check(request: Request, call_next):
        given = request.headers.get("authorization", "")
        if token and request.url.path != "/health" and not hmac.compare_digest(given.encode(), f"Bearer {token}".encode()):
            return JSONResponse({"detail": "token needed"}, 401)
        return await call_next(request)

    return app


# ---------------------------------------------------------------- Patram
class NotInDemo(RuntimeError):
    """Demo mode was given a page or a question it has no saved answer for."""


def openai_client():
    from openai import OpenAI

    return OpenAI(base_url=os.environ.get("PATRAM_BASE_URL", "http://127.0.0.1:8106/v1"), api_key=os.environ.get("SUITE_TOKEN") or "EMPTY",
                  max_retries=4, timeout=240)


def patram():
    """generate(image path, prompt, max_tokens) -> text."""
    url = os.environ.get("PATRAM_BASE_URL", "")
    if url.startswith("https://"):  # a module run alone against the hosted API
        from patram_orch.reader import PatramOpenAI

        r = PatramOpenAI(base_url=url, model_id="auto")
        return lambda image, prompt, max_tokens: r._chat(str(image), prompt, schema=False, max_tokens=max_tokens)
    from openai import NotFoundError

    client = openai_client()

    def generate(image, prompt: str, max_tokens: int) -> str:
        kind = "png" if str(image).lower().endswith(".png") else "jpeg"
        data = base64.b64encode(Path(image).read_bytes()).decode()
        try:
            r = client.chat.completions.create(model=os.environ.get("PATRAM_MODEL", "patram"), temperature=0, max_tokens=max_tokens, messages=[
                {"role": "user", "content": [{"type": "image_url", "image_url": {"url": f"data:image/{kind};base64,{data}"}},
                                             {"type": "text", "text": prompt}]}])
        except NotFoundError as exc:
            raise NotInDemo from exc
        return r.choices[0].message.content or ""

    return generate


def patram_text():
    """ask(prompt, max_tokens) -> text, without a picture."""
    from openai import NotFoundError

    client = None

    def ask(prompt: str, max_tokens: int = 300) -> str:
        nonlocal client
        client = client or openai_client()
        try:
            r = client.chat.completions.create(model=os.environ.get("PATRAM_MODEL", "patram"), temperature=0, max_tokens=max_tokens,
                                               messages=[{"role": "user", "content": prompt}])
        except NotFoundError as exc:
            raise NotInDemo from exc
        return r.choices[0].message.content or ""

    return ask


# ---------------------------------------------------------------- pages
def sharp(page) -> float:
    """150 dots per inch, but never more dots than a picture may have."""
    w, h = page.get_size()
    return min(150 / 72, (60_000_000 / max(w * h, 1)) ** 0.5)


def to_images(files: list[tuple[str, bytes]]) -> list:
    """The pages of pictures and PDFs, upright and not too large."""
    from PIL import Image, ImageOps

    out = []
    for name, data in files:
        try:
            if data[:5] == b"%PDF-":
                import pypdfium2 as pdfium

                with PDF, pdfium.PdfDocument(data) as pdf:
                    if len(pdf) + len(out) > MAX_PAGES:
                        raise HTTPException(413, f"at most {MAX_PAGES} pages")
                    images = [pdf[i].render(scale=sharp(pdf[i])).to_pil() for i in range(len(pdf))]
            else:
                img = Image.open(io.BytesIO(data))
                if img.width * img.height > 60_000_000:
                    raise ValueError("picture too large")
                images = [ImageOps.exif_transpose(img)]
            for img in images:
                img = img.convert("RGB")
                img.thumbnail((MAX_SIDE, MAX_SIDE))
                out.append(img)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(415, f"{name}: not a picture or PDF that can be read") from exc
    if not out or len(out) > MAX_PAGES:
        raise HTTPException(413 if out else 422, f"1 to {MAX_PAGES} pages")
    return out


def to_pages(files: list[tuple[str, bytes]]) -> list[bytes]:
    """The same pages as JPEG, without camera data."""
    out = []
    for img in to_images(files):
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=92)
        out.append(buf.getvalue())
    return out


# ---------------------------------------------------------------- records of one module
class Records:
    """The module's own table. A record: queued -> running -> ready or failed; a person may then decide."""

    def __init__(self, folder: Path):
        self.folder, self.lock = folder, threading.RLock()
        self.db = sqlite3.connect(folder / "records.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY, created TEXT, name TEXT, pages INTEGER, state TEXT,
                           outcome TEXT, result TEXT, error TEXT, decision TEXT, note TEXT, decided TEXT, arrived TEXT)""")
        if "arrived" not in {c[1] for c in self.db.execute("PRAGMA table_info(records)")}:  # a table from an older version
            self.db.execute("ALTER TABLE records ADD COLUMN arrived TEXT")
        self.db.execute("UPDATE records SET state='queued' WHERE state='running'")  # the program was closed while it worked
        self.db.commit()

    def run(self, sql: str, args=()) -> sqlite3.Cursor:
        with self.lock, self.db:
            return self.db.execute(sql, args)

    def rows(self, sql: str, args=()) -> list[dict]:
        with self.lock:
            out = [dict(r) for r in self.db.execute(sql, args)]
        for r in out:
            r["result"] = json.loads(r["result"]) if r["result"] else None
        return out

    def add(self, name: str, pages: list[bytes], arrived: str | None = None, more: list[bytes] = ()) -> int:
        with self.lock:
            i = self.run("INSERT INTO records (created, name, pages, arrived, state) VALUES (?,?,?,?,'new')", (now(), name[:80] if pages else name, len(pages), arrived)).lastrowid
            for k, data in enumerate(pages, 1):
                self.page(i, k).write_bytes(data)
            for k, data in enumerate(more, len(pages) + 1):
                (self.folder / f"{i:06d}_more_{k}.jpg").write_bytes(data)
            self.run("UPDATE records SET state='queued' WHERE id=?", (i,))
        return i

    def keep(self, i: int, blobs: list[tuple[str, bytes]]) -> None:
        """The files exactly as they came in, for the archive."""
        (self.folder / "originals").mkdir(exist_ok=True)
        for k, (name, data) in enumerate(blobs, 1):
            ending = ".pdf" if data[:5] == b"%PDF-" else Path(name).suffix.lower()
            (self.folder / "originals" / f"{i:06d}_{k}{ending if re.fullmatch(r'[.][a-z]{3,4}', ending) else '.jpg'}").write_bytes(data)

    def originals(self, i: int) -> list[Path]:
        return sorted((self.folder / "originals").glob(f"{i:06d}_*"), key=lambda p: int(p.stem.split("_")[1])) or [self.page(i, k) for k in range(1, self.one(i)["pages"] + 1)]

    def more(self, i: int) -> list[Path]:
        """Pages behind the papers that the module needs."""
        return sorted(self.folder.glob(f"{i:06d}_more_*.jpg"))

    def page(self, i: int, k: int) -> Path:
        return self.folder / f"{i:06d}_{k}.jpg"

    def one(self, i: int) -> dict:
        r = self.rows("SELECT * FROM records WHERE id=?", (i,))
        if not r:
            raise HTTPException(404, "no such record")
        return r[0]

    def take(self) -> dict | None:
        with self.lock:
            r = self.rows("SELECT * FROM records WHERE state='queued' ORDER BY id LIMIT 1")
            if r:
                self.run("UPDATE records SET state='running' WHERE id=?", (r[0]["id"],))
        return r[0] if r else None


def masked(secret: str | None) -> str:
    """What a page may show of a saved key: that it is there, and its last four characters if it is long."""
    s = (secret or "").strip()
    return "" if not s else "\u2022" * 8 + (s[-4:] if len(s) >= 16 else "")


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def came(r: dict) -> date | None:
    return None if r["arrived"] == AHEAD else date.fromisoformat(r["arrived"] or r["created"][:10])


class Decision(BaseModel):
    decision: str
    note: str = Field("", max_length=500)


class Corrected(BaseModel):
    values: dict[str, str | None] = Field(max_length=200)
    note: str = Field("", max_length=300)


PAGES_MORE = 3  # so many further pages may lie behind the papers of a truck that has not come yet, such as a weighbridge slip


def paper_module(name: str, title: str, work, outcomes: dict[str, str], pages_needed: int, workers: int = 1, arrival: bool = False, pages_most: int = 0, revise=None, about=None, beside=None) -> FastAPI:
    """A module that reads papers. work(page paths) -> {"outcome", "why": [...], ...}; outcomes: what a person may decide -> its meaning.
    arrival: the papers come with the day on which the truck arrived; work gets it as its second argument, and as its third the pages behind the papers.
    revise(result, {field: value}, arrived) -> (new result, what changed): a person compared the values with the papers and corrected them; the same rules judge again.
    about(record) -> what the archive writes down about these papers (suite/archive.py).
    beside(id, result) -> the result once the other records are looked at as well: papers that were used before. Nothing else is written in between."""
    beside = beside or (lambda i, got: got)
    db = Records(data_folder(name))
    wake, stop = threading.Event(), threading.Event()

    def loop() -> None:
        while not stop.is_set():
            r = db.take()
            if not r:
                wake.wait(1)
                wake.clear()
                continue
            t = time.time()
            try:
                paths = [db.page(r["id"], k) for k in range(1, r["pages"] + 1)]
                got = work(paths, came(r), db.more(r["id"])) if arrival else work(paths)
                got["seconds"] = round(time.time() - t, 1)
                with db.lock:
                    got = beside(r["id"], got)
                    db.run("UPDATE records SET state='ready', outcome=?, result=? WHERE id=?", (got["outcome"], json.dumps(got, ensure_ascii=False, default=str), r["id"]))
            except Exception as exc:  # the text of an error may hold an address, so only its type is kept
                print(name, "failed:", type(exc).__name__, flush=True)
                db.run("UPDATE records SET state='failed', error=? WHERE id=?", ("not in the demo" if isinstance(exc, NotInDemo) else "Patram did not answer", r["id"]))

    @asynccontextmanager
    async def life(_):
        threads = [threading.Thread(target=loop, daemon=True) for _ in range(workers)]
        for t in threads:
            t.start()
        yield
        stop.set()
        wake.set()

    app = guard(FastAPI(title=title, lifespan=life, docs_url=None, redoc_url=None))
    app.state.records = db

    @app.get("/health")
    def health():
        return {"module": name, "ok": True}

    @app.post("/v1/records", status_code=202)
    def create(files: list[UploadFile], arrived: Annotated[str, Form()] = ""):
        """Papers of one case: a PDF, or one picture per page in the right order. Returns at once; ask again for the result.
        arrived (truck papers only): the day of arrival, YYYY-MM-DD; empty = today; "ahead" = the truck has not come yet."""
        ahead = arrival and arrived == AHEAD
        try:
            day = date.fromisoformat(arrived) if arrived and not ahead else today()
        except ValueError as exc:
            raise HTTPException(422, "the day of arrival must be a date") from exc
        if day > today():
            raise HTTPException(422, "the day of arrival is in the future")
        blobs = [(f.filename or "paper", f.file.read(MAX_BYTES + 1)) for f in files[:MAX_PAGES + 1]]
        if any(len(b) > MAX_BYTES for _, b in blobs):
            raise HTTPException(413, "a file is larger than 20 MB")
        pages = to_pages(blobs)
        if ahead and not pages_needed <= len(pages) <= pages_needed + PAGES_MORE:
            raise HTTPException(422, f"{pages_needed} pages needed before the truck drives, {len(pages)} given")
        pages, more = (pages[:pages_needed], pages[pages_needed:]) if ahead else (pages, [])
        if not pages_needed <= len(pages) <= max(pages_needed, pages_most):
            raise HTTPException(422, f"{pages_needed}{f' or {pages_most}' if pages_most else ''} page(s) needed, {len(pages)} given")
        i = db.add(Path(blobs[0][0]).name, pages, (AHEAD if ahead else day.isoformat()) if arrival else None, more)
        db.keep(i, blobs)
        wake.set()
        return db.one(i)

    @app.get("/v1/records")
    def index(limit: int = 200):
        return db.rows("SELECT id, created, name, pages, state, outcome, NULL AS result, LENGTH(result) AS size, error, decision, note, decided, arrived FROM records ORDER BY id DESC LIMIT ?",
                       (most(limit),))

    @app.get("/v1/records/{i}")
    def record(i: int):
        return db.one(i)

    @app.get("/v1/records/{i}/pages/{k}")
    def page(i: int, k: int):
        if not 1 <= k <= db.one(i)["pages"]:
            raise HTTPException(404, "no such page")
        return FileResponse(db.page(i, k), media_type="image/jpeg")

    if about:
        @app.post("/v1/records/{i}/archive")
        def to_archive(i: int, txn: Annotated[str, Body(embed=True, pattern=r"^TX-\d+$")]):
            """File these papers under the ID of their trip. Calling it again brings the archive up to date."""
            r = db.one(i)
            if r["state"] not in ("ready", "failed"):
                raise HTTPException(409, "there is no result yet")
            place = archive.file_away(data_folder("archive"), txn, name, i, originals=db.originals(i), **about(r))
            return {"folder": place.relative_to(data_folder("archive")).as_posix()}

    @app.post("/v1/records/{i}/decision")
    def decide(i: int, d: Decision):
        """A person decides. The result of the module itself stays as it was."""
        if d.decision not in outcomes:
            raise HTTPException(422, f"choose one of {sorted(outcomes)}")
        r = db.one(i)
        if r["state"] != "ready":
            raise HTTPException(409, "there is no result yet")
        if len(d.note.strip()) < 3:
            raise HTTPException(422, "write a short reason first")
        if d.decision == next(iter(outcomes)) and not r["decision"]:  # other papers may have been let through since this page was opened
            with db.lock:
                got = beside(i, r["result"])
                if new := [x for x in got["why"] if x not in r["result"]["why"]]:
                    db.run("UPDATE records SET outcome=?, result=? WHERE id=? AND decision IS NULL", (got["outcome"], json.dumps(got, ensure_ascii=False, default=str), i))
                    raise HTTPException(409, f"{new[0]} Look at it, then decide again")
        if not db.run("UPDATE records SET decision=?, note=?, decided=? WHERE id=? AND decision IS NULL", (d.decision, d.note.strip(), now(), i)).rowcount:
            raise HTTPException(409, "a person decided this already. A decision is not changed; use corrected papers")
        return db.one(i)

    if revise:
        @app.post("/v1/records/{i}/values")
        def correct(i: int, c: Corrected):
            """A person compared the values with the papers. The rules decide again; a contradiction stays one, and every change is kept."""
            r = db.one(i)
            if r["state"] != "ready" or r["decision"]:
                raise HTTPException(409, "this record is not open")
            if r["outcome"] == next(iter(outcomes)):
                raise HTTPException(409, "these papers passed every check, so their values stay as they are")
            free = {f["key"] for f in r["result"]["fields"] if f.get("doubt", True)} | {x["field"] for e in r["result"].get("edits") or [] for x in e["changed"]}
            try:
                got, changed = revise(r["result"], c.values, came(r))
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            if fixed := [x["field"] for x in changed if x["field"] not in free]:
                raise HTTPException(409, f"{fixed[0].split('.')[-1].replace('_', ' ')}: Patram read this value for certain, so it stays as it is printed. If the paper is wrong, use corrected papers")
            got["edits"] = [*(r["result"].get("edits") or []), {"at": now(), "note": c.note.strip(), "changed": changed}]
            got["seconds"] = r["result"].get("seconds")
            with db.lock:
                got = beside(i, got)
                done = db.run("UPDATE records SET outcome=?, result=? WHERE id=? AND decision IS NULL AND result=?",
                          (got["outcome"], json.dumps(got, ensure_ascii=False, default=str), i, json.dumps(r["result"], ensure_ascii=False, default=str))).rowcount
            if not done:
                raise HTTPException(409, "somebody else changed this record; open it again")
            return db.one(i)

    @app.post("/v1/records/{i}/retry")
    def retry(i: int):
        if db.one(i)["state"] != "failed":
            raise HTTPException(409, "only a failed record can be tried again")
        db.run("UPDATE records SET state='queued', error=NULL WHERE id=?", (i,))
        wake.set()
        return db.one(i)

    return app

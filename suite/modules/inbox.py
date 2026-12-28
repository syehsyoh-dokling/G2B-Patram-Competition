"""Module "inbox": papers that come by email, from a folder or from the G2B app on a phone. It fetches them on a schedule, Patram says what each page is, and rules sort them:
one tax invoice, e-way bill and lorry receipt -> a set for the gate; a single tax invoice -> the invoice check; a purchase order or contract, such as the copy of the mail to a vendor -> the page POs & Contracts; everything else -> a person.

The same places can be searched for old papers, together with Google Drive and folders that are only for searching (suite/outside.py).
It starts no check itself, because modules never call each other: the UI server takes what is ready and starts the purchase (suite/modules/ui.py).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote, unquote, urlsplit

import httpx
from fastapi import FastAPI, Form, Header, HTTPException, Query, UploadFile
from fastapi import Path as PathParam
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from suite import anything, folders, mail_in, outside, pairing
from suite.common import MAX_BYTES, MAX_PAGES, NotInDemo, data_folder, guard, masked, now, patram, to_images, to_pages, today

FOLDER = data_folder("inbox")
RULE = {"start": False, "known": [], "bills": "invoices", "wait": True, "ahead": False, "minutes": 30, "days": 7}
INSIDE = ("folder", "phone", "manual")  # these come from our own people, not from an address that can be faked
lock, wake, stop = threading.RLock(), threading.Event(), threading.Event()
busy: set[int] = set()
disk, held, asking = outside.Disk(FOLDER / "disk.db"), outside.Shelf(), {}  # asking: sign-ins to Google that are open now
SHARED = Path(__file__).resolve().parents[1] / "samples" / "outside"
db = sqlite3.connect(FOLDER / "inbox.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS sources (id INTEGER PRIMARY KEY, kind TEXT, config TEXT, secret TEXT, minutes INTEGER, checked TEXT, next REAL DEFAULT 0, said TEXT);
CREATE TABLE IF NOT EXISTS seen (source INTEGER, key TEXT, PRIMARY KEY (source, key));
CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, source INTEGER, channel TEXT, sender TEXT, name TEXT, subject TEXT, received TEXT, state TEXT, due REAL, pages INTEGER,
  kinds TEXT, module TEXT, page_order TEXT, why TEXT, txn TEXT);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);
DROP TABLE IF EXISTS media;
DELETE FROM sources WHERE kind NOT IN ('email','folder','sample','disk','drive');
UPDATE items SET channel='email' WHERE channel NOT IN ('email','folder','phone','manual');
UPDATE items SET state='collecting' WHERE state='sorting';
UPDATE items SET state='ready' WHERE state='starting';
""")
if "vehicles" not in {r["name"] for r in db.execute("PRAGMA table_info(items)")}:  # since the waiting room
    db.executescript("ALTER TABLE items ADD COLUMN vehicles TEXT; ALTER TABLE items ADD COLUMN sure INTEGER; ALTER TABLE items ADD COLUMN until TEXT;")
if "mailed" not in {r["name"] for r in db.execute("PRAGMA table_info(items)")}:  # since the copies of orders
    db.executescript("ALTER TABLE items ADD COLUMN mailed TEXT;")
if os.environ.get("SUITE_MODE", "demo") == "demo" or os.environ.get("SUITE_SAMPLES"):
    if not db.execute("SELECT 1 FROM settings WHERE name='sample'").fetchone():  # once: a person may remove it
        db.execute("INSERT INTO sources (kind, config, secret, minutes) VALUES ('sample','{}','{}',0)")
        db.execute("INSERT INTO settings VALUES ('sample','added')")
        db.execute("INSERT OR IGNORE INTO settings VALUES ('rule',?)", (json.dumps({"start": False, "ahead": True, "known": ["@konkan-supplies.example", "ravi@tapti-wholesale.example"]}),))
db.commit()


class Source(BaseModel):
    kind: Literal["email", "folder", "sample", "disk"] = Field(description="disk: a folder that is only searched; its papers start nothing")
    provider: Literal["gmail", "zoho", "yahoo", "outlook", "other"] = "gmail"
    host: str = Field("", max_length=200, pattern=r"^[A-Za-z0-9.-]*$")
    address: str = Field("", max_length=200, description="mailbox, or the path of a folder")
    folder: str = Field("INBOX", max_length=100, pattern=r"^[^\r\n]*$")
    minutes: int = Field(5, ge=0, le=1440, description="how often the mailbox is read; 0 = only when a person asks")
    secret: str = Field("", max_length=4000, description="app password or access token; written, never shown")
    client_id: str = Field("", max_length=200, description="Outlook only: your own app; then secret is a refresh token")
    client_secret: str = Field("", max_length=500)
    days: int = Field(7, ge=1, le=365, description="how far back the mailbox is read")


class Rule(BaseModel):
    start: bool = False
    known: list[str] = Field([], max_length=500)
    wait: bool = Field(True, description="papers for the gate wait for the picture of their truck; without a gate camera switch it off")
    ahead: bool = Field(False, description="papers for the gate are checked at once, before the truck drives; counts more than wait")
    bills: Literal["invoices", "books"] = Field("invoices", description="where a single tax invoice or bill goes: to the invoice check first, or, for a small shop, straight into the purchase books")
    minutes: int = Field(30, ge=1, le=1440, description="a truck may stand at the gate without papers for so long")
    days: int = Field(7, ge=1, le=30, description="papers may wait for their truck for so long, if the e-way bill names no last day")


BROUGHT = {"INVOICE": "Tax invoice", "EWAY": "E-way bill", "LORRY": "Lorry receipt", "TRUCK": "Picture of the truck", "SLIP": "Weighment slip", "PACKING": "Packing list", "MORE": "Another paper"}  # what a driver may hand over at the gate


class Txn(BaseModel):
    txn: str = Field(pattern=r"^(TX|PO)-\d+$", description="PO-7: it became order 7, not a purchase")


class Kind(BaseModel):
    module: Literal["trucks", "invoices", "books", "orders"] | None = None


def mail_app(secret: dict) -> dict | None:
    return {k: secret[k] for k in ("client_id", "client_secret")} if secret.get("client_id") else None


def run(sql: str, args=()) -> sqlite3.Cursor:
    with lock, db:
        return db.execute(sql, args)


def rows(sql: str, args=()) -> list[dict]:
    with lock:
        return [dict(r) for r in db.execute(sql, args)]


def source(i: int) -> dict:
    r = rows("SELECT * FROM sources WHERE id=?", (i,))
    if not r:
        raise HTTPException(404, "no such source")
    return {**r[0], "config": json.loads(r[0]["config"]), "secret": json.loads(r[0]["secret"])}


def item(i: int) -> dict:
    r = rows("SELECT * FROM items WHERE id=?", (i,))
    if not r:
        raise HTTPException(404, "no such item")
    return shown(r[0], rule())


def rule() -> dict:
    r = rows("SELECT value FROM settings WHERE name='rule'")
    return {**RULE, **(json.loads(r[0]["value"]) if r else {})}


def known(sender: str, names: list[str]) -> bool:
    return any(sender == n or (n.startswith("@") and sender.endswith(n)) for n in names)


def shown(r: dict, u: dict) -> dict:
    kinds = json.loads(r["kinds"] or "[]")
    return {k: r[k] for k in ("id", "channel", "sender", "name", "subject", "received", "state", "pages", "module", "why", "txn")} | {
        "kinds": [(BROUGHT | mail_in.KINDS | {k: n for k, (_, n) in mail_in.ORDERS.items()}).get(k, "Not clear") for k in kinds], "mailed": json.loads(r["mailed"] or "[]"), "order": json.loads(r["page_order"] or "[]"), "known": r["channel"] in INSIDE or known(r["sender"], u["known"]),
        "vehicles": json.loads(r["vehicles"]) if r["vehicles"] else None, "sure": bool(r["sure"]), "until": r["until"]}


def file(i: int, k: int):
    return FOLDER / f"{i:06d}_{k}.png"


# ---------------------------------------------------------------- what came in
def put(src: dict, channel: str, x: mail_in.Letter, kinds: list[str] | None = None) -> int:
    """Keep the pages of a letter. kinds: what a person said each page is. -> 1 if something new stands in the list"""
    new = 0
    with lock:
        if rows("SELECT 1 FROM seen WHERE source=? AND key=?", (src["id"], x.key)):
            return 0
        if x.files:
            why, images = "", []
            try:
                images = to_images(x.files)
            except HTTPException as exc:
                why = str(exc.detail)
            new = 1
            i = run("INSERT INTO items (source, channel, sender, name, subject, received, state, pages, why, mailed) VALUES (?,?,?,?,?,?,'saving',0,?,?)",
                    (src["id"], channel, x.sender, x.name, x.subject, x.received, why, json.dumps([a for a in x.to if a not in (x.sender, str(src.get("config", {}).get("address", "")).lower())]))).lastrowid
            for k, img in enumerate(images, 1):
                img.save(file(i, k))  # without loss: the module sees the same pixels as from an upload
            run("UPDATE items SET kinds=? WHERE id=?", (json.dumps(kinds) if kinds else None, i))
            run("UPDATE items SET pages=?, state=?, due=? WHERE id=?", (len(images), "collecting" if images else "unclear", time.time(), i))
        run("INSERT OR IGNORE INTO seen VALUES (?,?)", (src["id"], x.key))
    wake.set()
    return new


def check(i: int) -> dict:
    """Look into one source now."""
    src = source(i)
    with lock:
        if i in busy:
            raise HTTPException(409, "this source is being read now")
        busy.add(i)
    try:
        new = 0  # what came in now; a mail with two invoices is divided later, by the other thread
        if src["kind"] == "email":
            have = lambda k: bool(rows("SELECT 1 FROM seen WHERE source=? AND key=?", (i, k)))  # noqa: E731
            for x in mail_in.fetch(src["config"], src["secret"].get("secret", ""), have, app=mail_app(src["secret"])):
                new += put(src, "email", x)
        elif src["kind"] == "folder":
            have = lambda k: bool(rows("SELECT 1 FROM seen WHERE source=? AND key=?", (i, k)))  # noqa: E731
            try:
                found, copying = folders.sets(folders.opened(src["config"]["address"]), have)
                for name, keys, paths in found:
                    at = datetime.fromtimestamp(max(p.stat().st_mtime for p in paths)).isoformat(timespec="seconds")
                    big = any(p.stat().st_size > MAX_BYTES for p in paths[:MAX_PAGES + 1])
                    x = mail_in.Letter(keys[0], "folder", src["config"].get("name", ""), name, at, [(p.name, b"" if big else p.read_bytes()) for p in paths[:MAX_PAGES + 1]])
                    if name:  # a paper was added to this truck: the set from before is replaced
                        run("UPDATE items SET state='aside', why='Newer files came into the same folder' WHERE source=? AND channel='folder' AND subject=? AND state IN ('ready','unclear')", (i, name))
                    new += put(src, "folder", x)
                    for k in keys[1:]:
                        run("INSERT OR IGNORE INTO seen VALUES (?,?)", (i, k))
            except (folders.FolderError, OSError) as exc:
                raise mail_in.MailError(str(exc) if isinstance(exc, folders.FolderError) else "The folder cannot be read") from exc
        elif src["kind"] == "sample":
            for channel, x in mail_in.sample_letters():
                new += put(src, channel, x)
        said, ok = f"{new} new" if new else "Files are still being copied" if src["kind"] == "folder" and copying else "Nothing new", True
    except mail_in.MailError as exc:
        said, ok, new = str(exc), False, 0
    finally:
        with lock:
            busy.discard(i)
    run("UPDATE sources SET checked=?, next=?, said=? WHERE id=?", (now(), time.time() + 60 * (src["minutes"] or 1), said, i))
    return {"ok": ok, "said": said, "new": new}


_generate = None


def sort(r: dict) -> None:
    """Patram names every page, the rules sort."""
    global _generate
    i, kinds = r["id"], []
    try:
        _generate = _generate or patram()
        kinds = [mail_in.kind_of(_generate(file(i, k), mail_in.QUESTION, 12)) for k in range(1, r["pages"] + 1)]
        module, order, why = mail_in.sort(kinds)
        if not {"EWAY", "LORRY", "TRUCK"} & set(kinds):  # an order looks much like an invoice: Patram is asked once more
            try:
                what = mail_in.order_of(_generate(file(i, 1), mail_in.ORDER_QUESTION, 12))
            except NotInDemo:
                what = None
            if what:
                module, order, why, kinds = "orders", list(range(1, len(kinds) + 1)), "", [what] * len(kinds)
    except NotInDemo:
        module, order, why = None, [], "The demo has saved answers for the samples only"
    except Exception as exc:  # the text of an error may hold an address
        print("inbox failed:", type(exc).__name__, flush=True)
        module, order, why = None, [], "Patram did not answer"
    kinds = kinds if len(kinds) == r["pages"] else [None] * r["pages"]
    module = rule()["bills"] if module == "invoices" else module
    with lock:
        if module in ("invoices", "books"):  # several invoices in one letter: one purchase each
            for k in order[1:]:
                n = run("INSERT INTO items (source, channel, sender, name, subject, received, state, pages, kinds, module, page_order, why) VALUES (?,?,?,?,?,?,'saving',1,?,?,'[1]','')",
                        (r["source"], r["channel"], r["sender"], r["name"], r["subject"], r["received"], '["INVOICE"]', module)).lastrowid
                file(i, k).replace(file(n, 1))
                run("UPDATE items SET state='ready' WHERE id=?", (n,))
            order, kinds = [1], kinds[:1]
        run("UPDATE items SET state=?, module=?, page_order=?, kinds=?, pages=?, why=? WHERE id=?", ("ready" if module else "unclear", module, json.dumps(order), json.dumps(kinds), len(kinds), why, i))


def sort_brought(r: dict) -> None:
    """Papers from the form at the gate: a person said what each page is. Patram looks as well; if it sees another paper, a person looks again."""
    global _generate
    i, kinds, other = r["id"], json.loads(r["kinds"]), []
    order = [kinds.index(k) + 1 for k in ("INVOICE", "EWAY", "LORRY", "TRUCK") if k in kinds]
    missing = [BROUGHT[k] for k in ("INVOICE", "EWAY", "LORRY") if k not in kinds]
    try:
        _generate = _generate or patram()
        for k in range(1, len(kinds) + 1):  # the other papers as well: a second lorry receipt must not stay unseen
            seen = mail_in.kind_of(_generate(file(i, k), mail_in.QUESTION, 12))
            if seen in ("INVOICE", "EWAY", "LORRY", "TRUCK") and seen != kinds[k - 1]:
                other.append(f"Page {k} was given as {BROUGHT[kinds[k - 1]]}, Patram takes it for {BROUGHT[seen]}")
    except NotInDemo:
        pass  # what the person said counts; the gate reads the papers in any case
    except Exception as exc:
        print("manual papers not looked at:", type(exc).__name__, flush=True)
    why = "Missing: " + ", ".join(missing) + ". The truck waits until a person has decided" if missing else "; ".join(other)
    run("UPDATE items SET state=?, module=?, page_order=?, why=? WHERE id=?", ("unclear" if why else "ready", None if why else "trucks", json.dumps(order), why, i))


def number(r: dict) -> None:
    """Which truck are these papers for? Read once, so that they can wait for it."""
    global _generate
    got = {"vehicles": [], "sure": False, "until": None}
    try:
        _generate = _generate or patram()
        order = json.loads(r["page_order"])
        with tempfile.TemporaryDirectory() as folder:
            pages = [Path(folder) / f"{k}.jpg" for k in order[1:3]]
            for page, data in zip(pages, to_pages([(x.name, file(r["id"], k).read_bytes()) for x, k in zip(pages, order[1:3])])):
                page.write_bytes(data)  # the very pictures that the gate will show to Patram: its saved answers are used again there
            got = pairing.read(_generate, *pages)
    except NotInDemo:
        pass
    except Exception as exc:  # a person can still join them by hand
        print("vehicle number not read:", type(exc).__name__, flush=True)
    run("UPDATE items SET vehicles=?, sure=?, until=? WHERE id=?", (json.dumps(got["vehicles"]), got["sure"], got["until"], r["id"]))


def loop() -> None:
    global _generate
    while not stop.is_set():
        try:
            for s in rows("SELECT id FROM sources WHERE kind NOT IN ('drive','disk') AND minutes>0 AND next<=?", (time.time(),)):
                check(s["id"])
            for r in rows("SELECT * FROM items WHERE state='collecting' AND due<=? ORDER BY id", (time.time(),)):
                if run("UPDATE items SET state='sorting' WHERE id=? AND state='collecting' AND pages=?", (r["id"], r["pages"])).rowcount:
                    (sort_brought if r["channel"] == "manual" else sort)(r)
            for r in rows("SELECT * FROM items WHERE state='ready' AND module='trucks' AND (pages=3 OR channel='manual') AND vehicles IS NULL ORDER BY id"):
                number(r)
            _generate = _generate or patram()
            while anything_waits(_generate):
                pass
        except Exception as exc:
            print("inbox:", type(exc).__name__, flush=True)
        wake.wait(1)
        wake.clear()


@asynccontextmanager
async def life(_):
    threading.Thread(target=loop, daemon=True).start()
    threading.Thread(target=index, daemon=True).start()
    yield
    stop.set()
    wake.set()


app = guard(FastAPI(title="Papers that come in", lifespan=life, docs_url=None, redoc_url=None))
anything_waits = anything.routes(app, FOLDER / "anything", run, rows, lock, wake)


@app.get("/health")
def health():
    return {"module": "inbox", "ok": True}


# ---------------------------------------------------------------- sources
def source_shown(s: dict) -> dict:
    return {"id": s["id"], "kind": s["kind"], "minutes": s["minutes"], "checked": s["checked"], "said": s["said"], **s["config"], "secret_set": bool(s["secret"].get("secret")), "secret_end": masked(s["secret"].get("secret"))}


@app.get("/v1/sources")
def sources():
    return {"sources": [source_shown(source(r["id"])) for r in rows("SELECT id FROM sources ORDER BY id")], "providers": mail_in.PROVIDERS}


@app.post("/v1/sources", status_code=201)
def add(s: Source):
    if s.kind in ("folder", "disk"):
        try:
            path = str(folders.opened(s.address))
        except folders.FolderError as exc:
            raise HTTPException(422, str(exc)) from exc
        if any(json.loads(r["config"])["address"] == path for r in rows("SELECT config FROM sources WHERE kind IN ('folder','disk')")):
            raise HTTPException(409, "this folder is connected already")
        i = run("INSERT INTO sources (kind, config, secret, minutes, next) VALUES (?,?,'{}',?,0)", (s.kind, json.dumps({"address": path, "name": Path(path).name}), s.minutes)).lastrowid
        wake.set()
        look.set()
        return source_shown(source(i))
    if s.kind != "sample" and (not s.address.strip() or not s.secret):
        raise HTTPException(422, "the address and the password or token are needed")
    if s.kind != "email" and rows("SELECT 1 FROM sources WHERE kind=?", (s.kind,)):
        raise HTTPException(409, "there is one already")
    if s.kind == "email" and s.provider == "other" and not s.host:
        raise HTTPException(422, "the address of the mail server is needed")
    config = {"address": s.address.strip()} | ({"provider": s.provider, "host": s.host, "folder": s.folder or "INBOX", "days": s.days} if s.kind == "email" else {})
    secret = {"secret": s.secret.strip()}
    if s.kind == "email" and s.provider == "outlook" and s.client_id.strip():
        secret |= {"client_id": s.client_id.strip(), "client_secret": s.client_secret.strip()}
    if s.kind == "email":  # a source that does not work is not kept
        try:
            mail_in.test(config, secret["secret"], mail_app(secret))
        except mail_in.MailError as exc:
            raise HTTPException(422, str(exc)) from exc
    i = run("INSERT INTO sources (kind, config, secret, minutes, next) VALUES (?,?,?,?,?)", (s.kind, json.dumps(config), json.dumps(secret), 0 if s.kind == "sample" else s.minutes, 0)).lastrowid
    wake.set()
    return source_shown(source(i))


class Changed(BaseModel):
    address: str = Field("", max_length=200)
    host: str = Field("", max_length=200, pattern=r"^[A-Za-z0-9.-]*$")
    folder: str = Field("INBOX", max_length=100, pattern=r"^[^\r\n]*$")
    days: int = Field(7, ge=1, le=365)
    secret: str = Field("", max_length=4000, description="empty = keep the saved one; another mailbox or server needs its own")


@app.post("/v1/sources/{i}/change")
def change(i: int, c: Changed):
    """Another address, folder or password for a mailbox that is connected. Kept only if the mailbox opens."""
    s = source(i)
    if s["kind"] != "email":
        raise HTTPException(409, "only a mailbox can be changed; connect a folder again instead")
    config = {**s["config"], "address": c.address.strip() or s["config"]["address"], "host": c.host or s["config"].get("host", ""), "folder": c.folder or "INBOX", "days": c.days}
    if (config["address"], config["host"]) != (s["config"]["address"], s["config"].get("host", "")) and not c.secret.strip():
        raise HTTPException(422, "Another mailbox or server needs its own password")  # a saved password never goes anywhere else
    secret = {**s["secret"], **({"secret": c.secret.strip()} if c.secret.strip() else {})}
    try:
        mail_in.test(config, secret["secret"], mail_app(secret))
    except mail_in.MailError as exc:
        raise HTTPException(422, str(exc)) from exc
    run("UPDATE sources SET config=?, secret=?, next=0 WHERE id=?", (json.dumps(config), json.dumps(secret), i))
    wake.set()
    return source_shown(source(i))


@app.post("/v1/sources/{i}/check")
def check_now(i: int):
    if source(i)["kind"] in ("drive", "disk"):
        try:
            said = reach(source(i))
        except (outside.OutsideError, mail_in.MailError) as exc:
            said = str(exc)
        run("UPDATE sources SET checked=?, said=? WHERE id=?", (now(), said, i))
        return {"ok": True, "said": said, "new": 0}
    return check(i)


class Every(BaseModel):
    minutes: int = Field(ge=0, le=1440)


@app.post("/v1/sources/{i}/every")
def every(i: int, e: Every):
    source(i)
    run("UPDATE sources SET minutes=?, next=0 WHERE id=?", (e.minutes, i))
    wake.set()
    return source_shown(source(i))


@app.post("/v1/sources/{i}/remove")
def remove(i: int):
    """The password goes too. Papers that came in stay."""
    source(i)
    disk.drop(i)
    for t, c in (("sources", "id"), ("seen", "source")):
        run(f"DELETE FROM {t} WHERE {c}=?", (i,))
    return {"ok": True}


@app.get("/v1/rule")
def get_rule():
    return rule()


@app.post("/v1/rule")
def set_rule(r: Rule):
    names = sorted({n.strip().lower() for n in r.known if n.strip()})
    bad = [n for n in names if not re.fullmatch(r"[^@\s]*@[^@\s]+\.[^@\s]+|\+?[\d ]{8,20}", n)]
    if bad:
        raise HTTPException(422, f"{bad[0]} is not an email address, a domain such as @supplier.in, or a phone number")
    run("INSERT OR REPLACE INTO settings VALUES ('rule',?)", (json.dumps({**r.model_dump(), "known": names}),))
    return rule()


# ---------------------------------------------------------------- the same places, searched for a paper
look = threading.Event()  # a folder was connected: read its names now


def index() -> None:
    """The folders are read again now and then, so that a search answers at once."""
    done: dict[int, float] = {}
    while not stop.is_set():
        look.clear()
        for s in rows("SELECT id, kind, config, minutes FROM sources WHERE kind IN ('folder','disk') ORDER BY id"):
            if time.time() - done.get(s["id"], 0) < 60 * max(s["minutes"], 15):
                continue
            try:
                said = disk.scan(s["id"], json.loads(s["config"])["address"], stop.is_set)
            except Exception as exc:
                print("index:", type(exc).__name__, flush=True)
                said = str(exc) if isinstance(exc, outside.OutsideError) else "The folder cannot be read"
            done[s["id"]] = time.time()
            if not rows("SELECT 1 FROM sources WHERE id=?", (s["id"],)):  # it was removed in the meantime
                disk.drop(s["id"])
            elif s["kind"] == "disk":
                run("UPDATE sources SET checked=?, said=? WHERE id=?", (now(), said, s["id"]))
        look.wait(5)


def web() -> httpx.Client:
    return httpx.Client(timeout=40, headers={"User-Agent": "G2B"})


def reach(s: dict) -> str:
    if s["kind"] == "disk":
        return disk.scan(s["id"], s["config"]["address"], stop.is_set)
    with web() as http:
        outside._get(http, s["secret"], outside.GOOGLE, {"pageSize": 1, "fields": "files(id)"})
    return "Google Drive answers"


def places() -> list[dict]:
    """Where a search can look. The sample mailbox brings a sample folder of the office with it."""
    out = []
    for r in rows("SELECT id FROM sources ORDER BY id"):
        s = source(r["id"])
        where = {"email": "email", "sample": "email", "drive": "drive"}.get(s["kind"], "disk")
        out.append({"id": str(s["id"]), "where": where, "name": {"sample": "Sample mailbox"}.get(s["kind"]) or s["config"]["address"], "busy": disk.busy.get(s["id"])})
        if s["kind"] == "sample":
            out.append({"id": f"{s['id']}-disk", "where": "disk", "name": "Sample office folder", "busy": None})
    return out


def sample_mails() -> list[mail_in.Letter]:
    return [x for c, x in mail_in.sample_letters() if c == "email"] + [mail_in.read_email(p.read_bytes()) for p in sorted((SHARED / "mail").glob("*.eml"))]


def seek(place: str, q: str) -> tuple[list[dict], str | None]:
    i, _, part = place.partition("-")
    s = source(int(i))
    if part:
        disk.scan(0, str(SHARED / "office"))
        return disk.find(0, q)
    if s["kind"] == "email":
        return outside.mail_find(s["config"], s["secret"].get("secret", ""), q, mail_app(s["secret"]))
    if s["kind"] == "drive":
        with web() as http:
            return outside.drive_find(s["config"], s["secret"], q, http)
    if s["kind"] == "sample":  # the real mailbox is searched by its server; here a few words are compared
        ws = outside.words(q)
        for ask in outside.tries(ws):
            out = [f for x in sample_mails() for f in outside.of_letter(str(int(hashlib.sha256(x.key.encode()).hexdigest()[:8], 16)), x, ws)
                   if all(w.lower() in f"{f['title']} {f['who']} {f['sender']} {f['name']} {f['text']}".replace(chr(1), "").replace(chr(2), "").lower() for w in ask)]
            if out:
                return sorted(out, key=lambda f: f["at"], reverse=True), None if ask == ws else " ".join(ask)
        return [], None
    return disk.find(int(i), q)


def fetched(place: str, key: str) -> dict:
    if have := held.get((place, key)):
        return have
    i, _, part = place.partition("-")
    s = source(int(i))
    if s["kind"] == "email":
        x = outside.mail_file(s["config"], s["secret"].get("secret", ""), key, mail_app(s["secret"]))
    elif s["kind"] == "drive":
        with web() as http:
            x = outside.drive_file(s["secret"], key, http)
    elif s["kind"] == "sample" and not part:
        x = next((f for y in sample_mails() for f in outside.of_letter(key.split(".")[0], y, []) if f["key"] == key), None) or outside._gone()
    else:
        x = disk.file(0 if part else int(i), key)
    held.put((place, key), x)
    return x


@app.get("/v1/search")
def search_places():
    return places()


@app.get("/v1/search/{place}")
def search(place: Annotated[str, PathParam(pattern=r"^\d{1,9}(-disk)?$")], q: str = Query(min_length=2, max_length=200)):
    """One place. The page asks all of them at the same time and shows each answer as it comes."""
    t = time.perf_counter()
    try:
        found, read_as = seek(place, q)
    except (outside.OutsideError, mail_in.MailError) as exc:
        raise HTTPException(502, str(exc)) from exc
    for f in found:
        if "data" in f:
            held.put((place, f["key"]), {**f})
    return {"hits": [{k: v for k, v in f.items() if k != "data"} for f in found], "read_as": read_as, "ms": round(1000 * (time.perf_counter() - t))}


@app.get("/v1/search/{place}/file")
def search_file(place: Annotated[str, PathParam(pattern=r"^\d{1,9}(-disk)?$")], key: str = Query(max_length=150)):
    """The original, as it lies there."""
    try:
        x = fetched(place, key)
    except (outside.OutsideError, mail_in.MailError) as exc:
        raise HTTPException(404, str(exc)) from exc
    kind = outside.kind(x["data"])
    if not kind:
        raise HTTPException(415, "This is not a PDF, JPG or PNG")
    return Response(x["data"], media_type=kind, headers={"content-disposition": f"inline; filename*=utf-8''{quote(x['name'], safe='')}", "x-origin": quote(x["origin"][:200], safe="")})


class Google(BaseModel):
    client_id: str = Field(min_length=10, max_length=200, pattern=r"^[\w.-]+$")
    client_secret: str = Field(min_length=5, max_length=200)
    folder: str = Field("", max_length=300, description="link of a folder; empty = everything this account can see")
    back: str = Field(max_length=200, description="the address of this page; Google sends the person back to it")


@app.post("/v1/google")
def google(g: Google):
    """The first half: the page of Google where a person allows G2B to read."""
    u = urlsplit(g.back)
    if not (u.scheme == "https" or u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost")) or u.path not in ("", "/") or u.username:
        raise HTTPException(422, "Google sends you back only to this computer or to an address with https")
    try:
        folder = outside.folder_id(g.folder)
    except outside.OutsideError as exc:
        raise HTTPException(422, str(exc)) from exc
    back = f"{u.scheme}://{u.netloc}/hooks/google"
    url, state, proof = outside.sign_in(g.client_id, back)
    with lock:
        for k in [k for k, v in asking.items() if v["until"] < time.time()]:
            del asking[k]
        asking[state] = {"until": time.time() + 900, "proof": proof, "back": back, "folder": folder, "app": {"client_id": g.client_id, "client_secret": g.client_secret.strip()}}
    return {"url": url}


@app.get("/hooks/google")
def google_back(state: str = "", code: str = "", error: str = ""):
    """The second half: Google sends the person back with a code, which is good once."""
    with lock:
        a = asking.pop(state, None)
    if not a or a["until"] < time.time():
        raise HTTPException(403, "This sign-in was not started here, or it is too old. Start it again")
    if error or not code:
        raise HTTPException(422, "Google Drive was not connected")
    try:
        with web() as http:
            secret = {"secret": outside.signed_in(http, a["app"], code, a["back"], a["proof"]), **a["app"]}
            outside._get(http, secret, outside.GOOGLE, {"pageSize": 1, "fields": "files(id)"})
            name = outside._get(http, secret, f"{outside.GOOGLE}/{a['folder']}", {"fields": "name", "supportsAllDrives": "true"}).json().get("name", "") if a["folder"] else ""
            who = outside._get(http, secret, outside.GOOGLE.replace("/files", "/about"), {"fields": "user(emailAddress)"}).json().get("user", {}).get("emailAddress", "")
    except outside.OutsideError as exc:
        raise HTTPException(422, str(exc)) from exc
    run("INSERT INTO sources (kind, config, secret, minutes, checked, said) VALUES ('drive',?,?,0,?,'Google Drive answers')",
        (json.dumps({"address": " / ".join(filter(None, ("Google Drive", who, name))), "folder": a["folder"]}), json.dumps(secret), now()))
    return {"ok": True}


# ---------------------------------------------------------------- the G2B app on a phone
@app.post("/v1/phone", status_code=201)
def phone(files: list[UploadFile], who: Annotated[str, Form(max_length=80)] = "", note: Annotated[str, Form(max_length=80)] = "", key: Annotated[str, Form(max_length=80)] = ""):
    """The papers of one truck. The pictures are also kept as they came, in one folder for each truck. key: the same number when the app sends again after a lost answer."""
    got = [((f.filename or "photo.jpg"), f.file.read(MAX_BYTES + 1)) for f in files[:MAX_PAGES + 1]]
    if any(len(d) > MAX_BYTES for _, d in got):
        raise HTTPException(413, "a file is larger than 20 MB")
    to_images(got)  # refuses what is not a picture, so that the phone says it at once
    key = key or secrets.token_hex(8)
    if not rows("SELECT 1 FROM seen WHERE source=0 AND key=?", (key,)):
        safe = lambda t: re.sub(r"[^\w-]+", " ", t).strip()[:40]  # noqa: E731
        box = FOLDER / "incoming" / f"{datetime.now():%Y-%m-%d %H%M%S} {safe(note) or 'papers'} {secrets.token_hex(2)}"
        box.mkdir(parents=True)
        for k, (name, d) in enumerate(got, 1):
            (box / f"{k}{'.pdf' if d[:5] == b'%PDF-' else '.png' if d[:4] == bytes([137, 80, 78, 71]) else '.jpg'}").write_bytes(d)
        put({"id": 0, "kind": "phone"}, "phone", mail_in.Letter(key, "phone", who, note, now(), got))
    return {"ok": True, "pages": len(got)}


# ---------------------------------------------------------------- the form at the gate
@app.post("/v1/manual", status_code=201)
def manual(files: list[UploadFile], kinds: Annotated[list[str], Form()], vehicle: Annotated[str, Form(max_length=20)] = "", day: Annotated[str, Form(pattern=r"^(\d{4}-\d\d-\d\d)?$")] = "",
           x_by: Annotated[str, Header(max_length=300)] = ""):
    """A truck came and its papers were never sent: a person at the gate hands in what the driver really brought. files and kinds go together, one page each.
    They join the papers from email, folders and phones, and go the same way from there."""
    if len(kinds) != len(files) or not 1 <= len(files) <= MAX_PAGES or set(kinds) - set(BROUGHT):
        raise HTTPException(422, "Choose for each file which paper it is")
    for k in ("INVOICE", "EWAY", "LORRY", "TRUCK"):
        if kinds.count(k) > 1:
            raise HTTPException(422, f"{BROUGHT[k]} is there twice. One truck brings one of it for each purchase")
    got = [((f.filename or "paper.jpg"), f.file.read(MAX_BYTES + 1)) for f in files]
    if any(len(d) > MAX_BYTES for _, d in got):
        raise HTTPException(413, "a file is larger than 20 MB")
    for k, one in zip(kinds, got):
        if len(to_images([one])) != 1:
            raise HTTPException(422, f"{BROUGHT[k]}: this file has more than one page. Hand in one page for each paper")
    number_ = re.sub(r"[^A-Z0-9]", "", vehicle.upper())
    at, came, late = now(), date.fromisoformat(day) if day else today(), ""
    if not 0 <= (today() - came).days <= 7:
        raise HTTPException(422, "The day of arrival can be today or one of the last seven days")
    if came != today():  # said openly: the validity of the e-way bill hangs on this day
        late = f", handed in {(today() - came).days} days later"
    at = came.isoformat() + at[10:]
    key = secrets.token_hex(8)
    x = mail_in.Letter(key, "gate", unquote(x_by) or "Gate desk", (f"Truck {number_}" if number_ else "Papers handed in at the gate") + late, at, got)
    with lock:  # nobody else's papers may come between the two lines
        put({"id": 0, "kind": "manual"}, "manual", x, kinds)
        i = rows("SELECT MAX(id) AS i FROM items WHERE channel='manual'")[0]["i"]
    return item(i)


# ---------------------------------------------------------------- items
@app.get("/v1/items")
def items(limit: int = 100):
    u = rule()
    return [shown(r, u) for r in rows("SELECT * FROM items WHERE state<>'saving' ORDER BY received DESC, id DESC LIMIT ?", (max(1, min(limit, 500)),))]


@app.post("/v1/sample-order", status_code=201)
def sample_order():
    """The demo only: a buyer mailed an order to the vendor, with a copy to this mailbox."""
    s = rows("SELECT id FROM sources WHERE kind='sample'")
    if not s:
        raise HTTPException(404, "the sample mailbox is not connected")
    x = mail_in.read_email(mail_in.SAMPLES.with_name("order_mail.eml").read_bytes())
    x.key += f" {time.time()}"  # may be tried again
    return {"new": put(source(s[0]["id"]), "email", x)}


@app.get("/v1/due")
def due():
    """What the UI server may start without a person: sorted papers of known senders, if the rule is on. Papers for the gate wait for their truck (GET /api/waiting)."""
    u = rule()
    ready = [shown(r, u) for r in rows("SELECT * FROM items WHERE state='ready' ORDER BY id")]
    if not u["start"]:  # an order starts nothing: it is read, and then a person confirms it
        return [x["id"] for x in ready if x["known"] and x["module"] == "orders"]
    return [x["id"] for x in ready if x["known"] and not (u["wait"] and not u["ahead"] and x["module"] == "trucks" and len(x["order"]) == 3)]


@app.get("/v1/items/{i}/files/{k}")
def page(i: int, k: int):
    if not 1 <= k <= item(i)["pages"]:
        raise HTTPException(404, "no such page")
    return FileResponse(file(i, k), media_type="image/png")


@app.post("/v1/items/{i}/claim")
def claim(i: int, k: Kind):
    """Take it for a start; only one can. module: what a person says the papers are, else what the rules found."""
    x = item(i)
    module = k.module or x["module"]
    if not module:
        raise HTTPException(422, "say what these papers are")
    known_order = module == x["module"] or module == "trucks" and x["channel"] == "manual"  # a person named each page
    if known_order and x["channel"] == "manual" and module == "trucks" and (missing := [BROUGHT[m] for m in ("INVOICE", "EWAY", "LORRY") if BROUGHT[m] not in x["kinds"]]):
        raise HTTPException(422, "Missing: " + ", ".join(missing) + ". Hand in all three papers together")
    if not (3 <= (len(x["order"]) if known_order else x["pages"]) <= 4 if module == "trucks" else module == "orders" or x["pages"] == 1):
        raise HTTPException(422, "The gate needs three papers, and a picture of the truck if there is one" if module == "trucks" else "This step takes one page")
    if not run("UPDATE items SET state='starting' WHERE id=? AND state IN ('ready','unclear')", (i,)).rowcount:
        raise HTTPException(409, "these papers were taken already")
    return {**x, "module": module, "order": x["order"] if known_order else list(range(1, x["pages"] + 1))}


@app.post("/v1/items/{i}/started")
def started(i: int, t: Txn):
    run("UPDATE items SET state='started', txn=? WHERE id=? AND state='starting'", (t.txn, i))
    return item(i)


@app.post("/v1/items/{i}/release")
def release(i: int):
    run("UPDATE items SET state=CASE WHEN module IS NULL THEN 'unclear' ELSE 'ready' END WHERE id=? AND state='starting'", (i,))
    return item(i)


@app.post("/v1/items/{i}/aside")
def aside(i: int):
    if not run("UPDATE items SET state='aside' WHERE id=? AND state IN ('ready','unclear')", (i,)).rowcount:
        raise HTTPException(409, "these papers were taken already")
    return item(i)

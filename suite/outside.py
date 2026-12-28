"""Search where papers still lie outside the archive: a mailbox, Google Drive, and folders on this computer or in the network.

  email    the mail server searches (Gmail also looks into the attachments); only mails with a picture or a PDF are opened, to read only
  drive    Google Drive searches with its own index, which also holds the text of scans. The sign-in may read, nothing else
  disk     an index on this computer: names, folders, and the text inside PDFs. A scan without text is found by its name

Nothing is moved, changed or marked at the source, and no model is asked. A file comes into the archive only when a person takes it.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import secrets
import sqlite3
import stat
import threading
import time
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

import httpx

from suite import chunks, folders, mail_in, quickfind
from suite.common import PDF

ENDINGS = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_FILE, MAX_FILES, MAX_PAGES, MOST = 25_000_000, 50_000, 60, 12
SECONDS = 25  # for one mailbox
AWAY = 0x1000 | 0x400000  # the marks of Windows for a file that lies only in the cloud; opening it would fetch it
LESS = quickfind.NOISE | set("please any about have has been can could should there this that these those their our you your paper papers document documents file files email mail latest last new".split())


class OutsideError(RuntimeError):
    """Its text is shown to the person, so it holds no secret."""


def kind(data: bytes) -> str | None:
    return "application/pdf" if data[:5] == b"%PDF-" else "image/jpeg" if data[:3] == b"\xff\xd8\xff" else "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else None


def words(q: str) -> list[str]:
    """The words of a question that say what is looked for; nothing in them can be a command of a mail server or of Google."""
    ts = [t.strip(".,_") for t in quickfind.terms(re.sub(r"[\"\\'\x00-\x1f]", " ", q))]
    ts = [t for t in dict.fromkeys(ts) if t]
    return [t for t in ts if t.lower() not in LESS] or ts


def tries(ws: list[str]) -> list[list[str]]:
    """All words; if nothing has them all, the two longest; then the longest."""
    long = sorted(ws, key=len, reverse=True)
    out = [ws, [w for w in ws if w in long[:2]], long[:1]]
    return [x for k, x in enumerate(out) if x and x not in out[:k]]


def pdf_text(data: bytes) -> list[str]:
    """The text inside a PDF, page by page; empty for a scan."""
    import pypdfium2

    with PDF:
        try:
            with pypdfium2.PdfDocument(data) as pdf:
                return [pdf[k].get_textpage().get_text_range() for k in range(min(len(pdf), MAX_PAGES))]
        except pypdfium2.PdfiumError:
            return []


def look(data: bytes, ws: list[str]) -> tuple[int, str]:
    """-> the page of a PDF that holds most of the words, and the words around them; 0 if its text says nothing"""
    best = (0, 0, "")
    for k, text in enumerate(pdf_text(data) if data[:5] == b"%PDF-" else [], 1):
        for c in chunks.cut(text)[1]:
            n = sum(chunks.alike(w.lower()) in chunks.alike(c.text.lower()) for w in ws)
            if n > best[0]:
                best = n, k, c.text
    return best[1], chunks.show(best[2], ws) if best[2] else ""


class Shelf:
    """The last files that were opened, so that a look, a click and a take do not fetch three times."""

    def __init__(self, most: int = 100_000_000):
        self.most, self.held, self.lock = most, OrderedDict(), threading.Lock()

    def put(self, key: tuple, x: dict) -> None:
        with self.lock:
            self.held[key] = x
            self.held.move_to_end(key)
            while sum(len(v["data"]) for v in self.held.values()) > self.most and len(self.held) > 1:
                self.held.popitem(last=False)

    def get(self, key: tuple) -> dict | None:
        with self.lock:
            return self.held.get(key)


# ---------------------------------------------------------------- email
def of_letter(uid: str, x: mail_in.Letter, ws: list[str]) -> list[dict]:
    out = []
    for n, (name, data) in enumerate(x.files):
        if not kind(data) or len(data) > MAX_FILE:
            continue
        page, text = look(data, ws)
        sha = hashlib.sha256(data).hexdigest()
        out.append({"key": f"{uid}.{n}.{sha[:16]}", "name": name, "title": x.subject, "who": x.name or x.sender, "sender": x.sender, "at": x.received, "page": page, "text": text, "sha": sha, "link": None,
                    "origin": ", ".join(filter(None, (x.sender, x.subject, x.received[:10]))), "data": data})
    return out


def _uids(c, cfg: dict, ws: list[str]) -> list[str]:
    plain = [w for w in ws if w.isascii()]
    if cfg["provider"] == "gmail":  # Google's own search, which knows the text of attachments
        ask, rest = "has:attachment " + " ".join(ws), None
        if ask.isascii():
            ok, got = c.uid("SEARCH", "X-GM-RAW", f'"{ask}"')
        else:
            c.literal = ask.encode()
            ok, got = c.uid("SEARCH", "CHARSET", "UTF-8", "X-GM-RAW")
    else:
        parts = [y for w in plain for y in ("TEXT", f'"{w}"')]
        rest = max((w for w in ws if not w.isascii()), key=len, default=None)
        if rest:  # a mail server takes one such word at a time
            c.literal = rest.encode()
            ok, got = c.uid("SEARCH", "CHARSET", "UTF-8", *parts, "TEXT")
        else:
            ok, got = c.uid("SEARCH", *parts)
    return (got[0] or b"").decode().split()[::-1] if ok == "OK" and got else []  # the newest first


def _letter(c, uid: str) -> mail_in.Letter | None:
    ok, body = c.uid("FETCH", uid, "(BODY.PEEK[])")
    row = next((x for x in body or [] if isinstance(x, tuple)), None)
    return mail_in.read_email(row[1]) if ok == "OK" and row else None


def mail_find(cfg: dict, secret: str, q: str, app: dict | None = None) -> tuple[list[dict], str | None]:
    """-> files, and the words that were looked for if not all of them were found"""
    ws, end = words(q), time.time() + SECONDS
    if not ws:
        return [], None
    c = mail_in.connect(cfg, secret, app)
    try:
        for ask in tries(ws):
            out, got = [], 0
            for uid in _uids(c, cfg, ask)[:60]:
                if time.time() > end or len(out) >= MOST or got > 60_000_000:
                    break
                ok, head = c.uid("FETCH", uid, "(RFC822.SIZE BODYSTRUCTURE)")
                head = b" ".join(p for x in head or [] for p in (x if isinstance(x, tuple) else (x,)) if isinstance(p, bytes))
                size = re.search(rb"RFC822\.SIZE (\d+)", head)
                if ok != "OK" or size and int(size[1]) > 1.4 * MAX_FILE or b"BODYSTRUCTURE" in head and not re.search(rb'(?i)"(pdf|image|octet-stream)"', head):
                    continue
                if x := _letter(c, uid):
                    files = of_letter(uid, x, ws)
                    got += sum(len(f["data"]) for f in files)
                    out += files
            if out:
                return out[:MOST], None if ask == ws else " ".join(ask)
        return [], None
    except (mail_in.imaplib.IMAP4.error, OSError) as exc:
        raise OutsideError("The connection to the mail server was lost") from exc
    finally:
        mail_in.close(c)


def mail_file(cfg: dict, secret: str, key: str, app: dict | None = None) -> dict:
    m = re.fullmatch(r"(\d+)\.(\d+)\.[0-9a-f]{16}", key)
    if not m:
        raise OutsideError("There is no such paper")
    c = mail_in.connect(cfg, secret, app)
    try:
        x = _letter(c, m[1])
    except (mail_in.imaplib.IMAP4.error, OSError) as exc:
        raise OutsideError("The connection to the mail server was lost") from exc
    finally:
        mail_in.close(c)
    return next((f for f in (of_letter(m[1], x, []) if x else []) if f["key"] == key), None) or _gone()


def _gone():
    raise OutsideError("This paper is no longer there. Search again")


# ---------------------------------------------------------------- Google Drive
GOOGLE = "https://www.googleapis.com/drive/v3/files"
SIGN, RENEW, SCOPE = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", "https://www.googleapis.com/auth/drive.readonly"
DOC = "application/vnd.google-apps.document"
TYPES = ("application/pdf", "image/jpeg", "image/png", DOC)
_tokens: dict[str, tuple[str, float]] = {}
_inner: dict[tuple, tuple[float, list[str]]] = {}
ID = re.compile(r"[\w-]{5,120}")


def sign_in(client_id: str, back: str) -> tuple[str, str, str]:
    """-> the page of Google where a person agrees, and the two secrets that prove that the answer belongs to it"""
    state, proof = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    known = base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b"=").decode()
    return SIGN + "?" + urlencode({"client_id": client_id, "redirect_uri": back, "response_type": "code", "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state, "code_challenge": known, "code_challenge_method": "S256"}), state, proof


def _ask(http: httpx.Client, data: dict) -> dict:
    try:
        r = http.post(RENEW, data=data)
        got = r.json()
        if "access_token" not in got:
            raise OutsideError("Google did not accept the sign-in. Connect Google Drive again")
        return got
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        raise OutsideError("Google does not answer") from exc


def signed_in(http: httpx.Client, app: dict, code: str, back: str, proof: str) -> str:
    got = _ask(http, {"grant_type": "authorization_code", "code": code, "redirect_uri": back, "code_verifier": proof, **app})
    if SCOPE not in got.get("scope", SCOPE).split():
        raise OutsideError("Google Drive was not ticked on the page of Google. Connect it again and allow reading")
    if not got.get("refresh_token"):
        raise OutsideError("Google gave no lasting sign-in. Connect it again")
    return got["refresh_token"]


def token(http: httpx.Client, secret: dict) -> str:
    name = hashlib.sha256(f"{secret['client_id']} {secret['secret']}".encode()).hexdigest()
    have, ends = _tokens.get(name, ("", 0.0))
    if ends < time.time() + 60:
        got = _ask(http, {"grant_type": "refresh_token", "refresh_token": secret["secret"], "client_id": secret["client_id"], "client_secret": secret["client_secret"]})
        have = got["access_token"]
        _tokens[name] = have, time.time() + float(got.get("expires_in", 3600))
    return have


def _get(http: httpx.Client, secret: dict, url: str, params: dict) -> httpx.Response:
    try:
        r = http.get(url, params=params, headers={"Authorization": f"Bearer {token(http, secret)}"})
    except httpx.HTTPError as exc:
        raise OutsideError("Google does not answer") from exc
    if r.status_code == 401:
        raise OutsideError("The sign-in to Google has ended. Connect Google Drive again")
    if r.status_code == 403:
        raise OutsideError("Google does not allow this. Is the Google Drive API switched on in your Google project?")
    if r.status_code == 404:
        _gone()
    if r.status_code != 200:
        raise OutsideError(f"Google answers {r.status_code}")
    return r


def folder_id(text: str) -> str:
    """The ID out of the link of a folder; '' is the whole Drive."""
    text = text.strip()
    m = re.search(r"/folders/([\w-]+)", text) or re.fullmatch(r"([\w-]{10,})", text)
    if text and not m:
        raise OutsideError("This is not the link of a folder in Google Drive")
    return m[1] if m else ""


def _folders(http: httpx.Client, secret: dict, top: str) -> list[str]:
    """The folder and the folders in it: Google searches one level only."""
    key = (secret["secret"], top)
    at, have = _inner.get(key, (0.0, []))
    if time.time() - at < 600:
        return have
    out, new = [top], [top]
    while new and len(out) < 100:
        r = _get(http, secret, GOOGLE, {"q": "(" + " or ".join(f"'{x}' in parents" for x in new[:40]) + ") and mimeType='application/vnd.google-apps.folder' and trashed=false", "fields": "files(id)", "pageSize": 100,
                                        "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}).json()
        new = [f["id"] for f in r.get("files", []) if ID.fullmatch(f["id"]) and f["id"] not in out]
        out += new
    _inner[key] = time.time(), out[:100]
    return out[:100]


def drive_find(cfg: dict, secret: dict, q: str, http: httpx.Client) -> tuple[list[dict], str | None]:
    ws = words(q)
    if not ws:
        return [], None
    where = " and trashed=false and (" + " or ".join(f"mimeType='{t}'" for t in TYPES) + ")"
    if cfg.get("folder"):
        where += " and (" + " or ".join(f"'{x}' in parents" for x in _folders(http, secret, cfg["folder"])) + ")"
    for ask in tries(ws):
        r = _get(http, secret, GOOGLE, {"q": " and ".join(f"fullText contains '{w}'" for w in ask) + where, "pageSize": MOST, "fields": "files(id,name,mimeType,modifiedTime,size,sha256Checksum,webViewLink,owners(displayName))",
                                        "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}).json()
        out = [_drive_row(f) for f in r.get("files", []) if ID.fullmatch(f.get("id", ""))]
        if out:
            return out, None if ask == ws else " ".join(ask)
    return [], None


def _drive_row(f: dict) -> dict:
    who, link = (f.get("owners") or [{}])[0].get("displayName", ""), f.get("webViewLink") or ""
    return {"key": f["id"], "name": f["name"] + (".pdf" if f.get("mimeType") == DOC else ""), "title": "", "who": who, "sender": "", "at": f.get("modifiedTime", "")[:19], "page": 0, "text": "", "sha": f.get("sha256Checksum"),
            "link": link if link.startswith(("https://drive.google.com/", "https://docs.google.com/")) else None, "origin": ", ".join(filter(None, ("Google Drive", f["name"], who)))}


def drive_file(secret: dict, key: str, http: httpx.Client) -> dict:
    if not ID.fullmatch(key):
        _gone()
    f = _get(http, secret, f"{GOOGLE}/{key}", {"fields": "id,name,mimeType,modifiedTime,size,webViewLink,owners(displayName)", "supportsAllDrives": "true"}).json()
    if int(f.get("size") or 0) > MAX_FILE:
        raise OutsideError(f"This file is larger than {MAX_FILE // 1_000_000} MB")
    if f.get("mimeType") == DOC:  # a text written in Google Docs has no file of its own
        r = _get(http, secret, f"{GOOGLE}/{key}/export", {"mimeType": "application/pdf"})
    else:
        r = _get(http, secret, f"{GOOGLE}/{key}", {"alt": "media", "supportsAllDrives": "true"})
    return {**_drive_row(f), "data": r.content}


# ---------------------------------------------------------------- folders on this computer or in the network
class Disk:
    """An index of names and of the text inside PDFs. It is filled in the background and brought up to date on a schedule; the files stay where they are."""

    def __init__(self, path: Path):
        self.lock, self.busy = threading.RLock(), {}
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;
CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY, source INTEGER, name TEXT UNIQUE, state TEXT DEFAULT 'ready', path TEXT, mark TEXT, at TEXT, pages INTEGER, sha TEXT);
""")
        if quickfind.prepare(self.db):
            self.db.execute("UPDATE documents SET mark=NULL")
        self.db.commit()

    def run(self, sql: str, args=()) -> sqlite3.Cursor:
        with self.lock:
            return self.db.execute(sql, args)

    def rows(self, sql: str, args=()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    def forget(self, ids: list[int]) -> None:
        with self.lock, self.db:
            for i in ids:
                quickfind.put(self.run, self.rows, i, [])
                self.run("DELETE FROM documents WHERE id=?", (i,))

    def drop(self, source: int) -> None:
        self.forget([r["id"] for r in self.rows("SELECT id FROM documents WHERE source=?", (source,))])

    def scan(self, source: int, address: str, stop=lambda: False) -> str:
        """-> a short report"""
        with self.lock:
            if source in self.busy:
                return "Still reading the names"
            self.busy[source] = 0
        try:
            top = folders.opened(address)
            have, there, full = {r["name"]: r for r in self.rows("SELECT id, name, mark FROM documents WHERE source=?", (source,))}, set(), False
            for base, dirs, names in os.walk(top):
                dirs[:] = sorted(d for d in dirs if not d.startswith((".", "$")))
                for n in sorted(names):
                    p = Path(base) / n
                    if stop():
                        return "Stopped"
                    if p.suffix.lower() not in ENDINGS or n.startswith((".", "~")):
                        continue
                    if len(there) >= MAX_FILES:
                        full = True
                        break
                    name = f"{source}/{p.relative_to(top).as_posix()}"
                    try:
                        s = p.lstat()
                        if not stat.S_ISREG(s.st_mode):  # a link may lead out of the folder
                            continue
                        there.add(name)
                        mark = folders.mark([p])
                        if name not in have or have[name]["mark"] != mark:
                            self._take(source, name, p, s, mark, have.get(name))
                    except (OSError, UnicodeError):  # open in another program, or not allowed
                        continue
                    self.busy[source] = len(there)
                if full:
                    break
            if not full:
                folders.opened(address)  # a network folder that went away in between is not an empty folder
                self.forget([r["id"] for n, r in have.items() if n not in there])
            return f"{len(there)} papers can be searched" + (f"; only the first {MAX_FILES} files are looked at" if full else "")
        except (folders.FolderError, OSError) as exc:
            raise OutsideError(str(exc) if isinstance(exc, folders.FolderError) else "The folder cannot be read") from exc
        finally:
            with self.lock:
                self.busy.pop(source, None)

    def _take(self, source: int, name: str, p: Path, s: os.stat_result, mark: str, old: dict | None) -> None:
        texts = []
        if p.suffix.lower() == ".pdf" and s.st_size <= MAX_FILE and not getattr(s, "st_file_attributes", 0) & AWAY:
            texts = pdf_text(p.read_bytes())
        at = datetime.fromtimestamp(s.st_mtime).isoformat(timespec="seconds")
        with self.lock, self.db:
            if old:
                self.run("UPDATE documents SET mark=?, at=?, pages=?, sha=NULL WHERE id=?", (mark, at, len(texts), old["id"]))
            i = old["id"] if old else self.run("INSERT INTO documents (source, name, path, mark, at, pages) VALUES (?,?,?,?,?,?)", (source, name, str(p), mark, at, len(texts))).lastrowid
            pieces = [(0, "name", name.split("/", 1)[1].rsplit(".", 1)[0].replace("/", " ").replace("_", " "))]
            for k, t in enumerate(texts, 1):
                pieces += quickfind.of_page(k, "text", t)
            quickfind.put(self.run, self.rows, i, pieces)

    def find(self, source: int, q: str) -> tuple[list[dict], str | None]:
        ws = words(q)
        if not ws:
            return [], None
        got = quickfind.find(self.rows, " ".join(ws), str(source), MOST)
        if not got["hits"]:
            got = quickfind.find(self.rows, " ".join(ws), str(source), MOST, any_word=True)
        out = []
        for h in got["hits"]:
            d = self.rows("SELECT * FROM documents WHERE id=?", (h["doc"],))[0]
            out.append(self._row(d) | {"page": h["page"], "text": h["text"] if h["page"] else "", "head": h["head"]})
        return out, got["read_as"]

    def _row(self, d: dict) -> dict:
        p = Path(d["path"])
        if not d["sha"]:
            try:
                s = p.stat()
                if s.st_size <= MAX_FILE and not getattr(s, "st_file_attributes", 0) & AWAY:
                    d["sha"] = hashlib.sha256(p.read_bytes()).hexdigest()
                    with self.lock, self.db:
                        self.run("UPDATE documents SET sha=? WHERE id=?", (d["sha"], d["id"]))
            except OSError:
                pass
        return {"key": str(d["id"]), "name": p.name, "title": "", "who": d["name"].split("/", 1)[1].rpartition("/")[0], "sender": "", "at": d["at"], "sha": d["sha"], "link": None, "origin": str(p)}

    def file(self, source: int, key: str) -> dict:
        """The path comes from the index, never from the page."""
        d = self.rows("SELECT * FROM documents WHERE id=? AND source=?", (int(key), source)) if re.fullmatch(r"\d{1,12}", key) else []
        try:
            p = Path(d[0]["path"]) if d else _gone()
            if p.is_symlink() or not p.is_file():
                _gone()
            if p.stat().st_size > MAX_FILE:
                raise OutsideError(f"This file is larger than {MAX_FILE // 1_000_000} MB")
            return {**self._row(d[0]), "page": 0, "text": "", "data": p.read_bytes()}
        except OSError as exc:
            raise OutsideError("The file cannot be read now") from exc

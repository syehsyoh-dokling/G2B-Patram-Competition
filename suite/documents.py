"""The documents of the archive: truck papers, contracts, price memos, circulars, old files. Three ways in, one folder.

  upload     from the page
  API        another program hands them over (POST /api/documents, with a key made on the page)
  address    a folder on this computer or in the network (D:\\Circulars, \\\\server\\share), or an http address in the network: one file, or a page that lists files

A paper that a search found in a mailbox, in Google Drive or in a folder (suite/outside.py) comes in when a person takes it.
Every file is kept in the archive (suite/archive.py), in any folder inside it; a file put there by hand or by Track 1 is taken as well. At the place
where a file comes from nothing is changed. When a newer file comes from the same place under the same name, it takes the place of the old one.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import httpx

from suite import folders, quickfind
from suite.archive import NOTE, inside, write
from suite.common import PDF, now, sharp

ENDINGS = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_FILE, MAX_FILES, MAX_PAGES = 25_000_000, 300, 60
WAYS = {"upload": "Upload", "api": "API", "folder": "Folder", "url": "Address", "here": "Put into the folder", "trip": "Track 1", "email": "Email", "drive": "Google Drive", "disk": "Office folder"}
BY_HAND = ("upload", "email", "drive", "disk")  # a person chose the file


class DocumentError(RuntimeError):
    """Its text is shown to the person."""


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a" and dict(attrs).get("href"):
            self.found.append(dict(attrs)["href"])


def kind(data: bytes) -> str | None:
    """By what is in the file, not by its name."""
    return ".pdf" if data[:5] == b"%PDF-" else ".jpg" if data[:3] == b"\xff\xd8\xff" else ".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else None


def safe_name(name: str, ending: str) -> str:
    stem = re.sub(r"[^\w .()-]+", "_", Path(name.replace("\\", "/")).stem, flags=re.UNICODE).strip(" ._")[:80] or "document"
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)", stem.split(".")[0]):  # names that Windows keeps for itself
        stem = "file " + stem
    return stem + ending


class Store:
    def __init__(self, folder: Path, root: Path | None = None):
        root = root or folder / "documents"
        self.folder, self.pages, self.aside = root, folder / "pages", root / ".removed"
        self.aside.mkdir(parents=True, exist_ok=True)
        self.pages.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(folder / "archive.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY, name TEXT, sha TEXT, way TEXT, origin TEXT, added TEXT, pages INTEGER DEFAULT 0, state TEXT, said TEXT DEFAULT '', number TEXT, title TEXT, date TEXT, sign TEXT);
CREATE TABLE IF NOT EXISTS sources (id INTEGER PRIMARY KEY, kind TEXT, address TEXT UNIQUE, minutes INTEGER, checked TEXT, next REAL DEFAULT 0, said TEXT);
CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, tag TEXT);
CREATE TABLE IF NOT EXISTS terms (doc INTEGER PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS accepted (key TEXT PRIMARY KEY, note TEXT, at TEXT);
UPDATE documents SET state='waiting' WHERE state='reading';
""")
        if quickfind.prepare(self.db):
            self.db.execute("UPDATE documents SET sign=NULL")
        self.db.commit()

    def run(self, sql: str, args=()) -> sqlite3.Cursor:
        with self.lock, self.db:
            return self.db.execute(sql, args)

    def rows(self, sql: str, args=()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    # ------------------------------------------------------------ one file
    def take(self, name: str, data: bytes, way: str, origin: str = "", folder: str = "") -> dict:
        """-> the document, with "new": False if the same file is here already. folder: where in the archive it goes."""
        ending = kind(data)
        if not ending:
            raise DocumentError(f"{name}: not a PDF, JPG or PNG")
        if len(data) > MAX_FILE:
            raise DocumentError(f"{name}: larger than {MAX_FILE // 1_000_000} MB")
        sha = hashlib.sha256(data).hexdigest()
        with self.lock:
            for old in self.rows("SELECT * FROM documents WHERE sha=? AND state NOT IN ('replaced','gone')", (sha,)):
                if old["state"] != "removed" or way not in BY_HAND:  # what a person removed comes back only by hand
                    return {**old, "new": False}
            place = self.folder / inside(folder)
            place.mkdir(parents=True, exist_ok=True)
            path, k = place / safe_name(name, ending), 1
            while path.exists():
                k += 1
                path = place / f"{Path(safe_name(name, ending)).stem} ({k}){ending}"
            write(path, data)  # whole or not at all: here() may look at the folder at this moment
            i = self.add(path, sha, way, origin)
            if way in ("folder", "url"):
                self.run("UPDATE documents SET state='replaced', said='A newer file came from the same place' WHERE origin=? AND id<>? AND state<>'removed'", (origin, i))
            return {**self.rows("SELECT * FROM documents WHERE id=?", (i,))[0], "new": True}

    def add(self, path: Path, sha: str, way: str, origin: str = "") -> int:
        name = path.relative_to(self.folder).as_posix()
        self._note(name, folders.mark([path]))
        return self.run("INSERT INTO documents (name, sha, way, origin, added, state) VALUES (?,?,?,?,?,'waiting')", (name, sha, way, origin, now())).lastrowid

    def file(self, d: dict) -> Path:
        return self.folder / d["name"]

    def remove(self, i: int) -> None:
        """The file is put aside, not deleted."""
        with self.lock:
            for d in self.rows("SELECT * FROM documents WHERE id=? AND state<>'removed'", (i,)):
                if self.file(d).exists():
                    self.file(d).replace(self.aside / f"{i} {self.file(d).name}")
                self.run("UPDATE documents SET state='removed' WHERE id=?", (i,))

    def draw(self, d: dict) -> list[str]:
        """One picture for each page, drawn like the pages of track2/t2/shelf.py. -> the names of the pages"""
        from PIL import Image, ImageOps

        path = self.file(d)
        if path.suffix.lower() == ".pdf":
            import pypdfium2

            data = path.read_bytes()
            for wait in (0.5, 1.5, None):  # on a full computer a good file sometimes does not open at the first try
                try:
                    with PDF, pypdfium2.PdfDocument(data):
                        break
                except pypdfium2.PdfiumError:
                    if wait is None:
                        raise
                    time.sleep(wait)
            with PDF, pypdfium2.PdfDocument(data) as pdf:
                if len(pdf) > MAX_PAGES:
                    raise DocumentError(f"{len(pdf)} pages; at most {MAX_PAGES} pages in one document")
                names = [f"D{d['id']}-{k + 1}" for k in range(len(pdf))]
                for k, n in enumerate(names):
                    if not (self.pages / f"{n}.jpg").exists():
                        pdf[k].render(scale=sharp(pdf[k])).to_pil().convert("RGB").save(self.pages / f"{n}.jpg", quality=88)
        else:
            names, img = [f"D{d['id']}-1"], Image.open(path)
            if img.format == "JPEG" and img.mode == "RGB" and max(img.size) <= 2600 and img.getexif().get(0x0112, 1) == 1:
                (self.pages / f"{names[0]}.jpg").write_bytes(path.read_bytes())  # the picture as it is
                return names
            if img.width * img.height > 60_000_000:
                raise DocumentError("the picture is too large")
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.thumbnail((2600, 2600))
            img.save(self.pages / f"{names[0]}.jpg", quality=88)
        return names

    # ------------------------------------------------------------ places
    def connect(self, address: str, minutes: int) -> int:
        address = address.strip().strip('"')
        web = re.match(r"(?i)https?://", address)
        if web:
            u = urlsplit(address)
            if not u.hostname or u.username or u.password:
                raise DocumentError("Write the address without a user name or password")
        else:
            try:
                address = str(folders.opened(address))
            except (folders.FolderError, OSError) as exc:
                raise DocumentError("G2B cannot open this place. Write a whole path such as D:\\Circulars or \\\\server\\share, or an address that starts with http://") from exc
            if Path(address).resolve().is_relative_to(self.folder.resolve()) or self.folder.resolve().is_relative_to(Path(address).resolve()):
                raise DocumentError("This folder holds the archive of G2B itself. Files put there are taken without connecting it")
        try:
            return self.run("INSERT INTO sources (kind, address, minutes) VALUES (?,?,?)", ("url" if web else "folder", address, minutes)).lastrowid
        except sqlite3.IntegrityError as exc:
            raise DocumentError("This place is connected already") from exc

    def look(self, s: dict) -> str:
        """Fetch what is new at one place. -> a short report"""
        try:
            new, bad = (self._web if s["kind"] == "url" else self._folder)(s["address"])
            said = f"{new} new" if new else "Nothing new"
            said += f", {bad} could not be taken" if bad else ""
        except DocumentError as exc:
            said = str(exc)
        self.run("UPDATE sources SET checked=?, next=?, said=? WHERE id=?", (now(), time.time() + 60 * (s["minutes"] or 1), said, s["id"]))
        return said

    def _known(self, key: str) -> str | None:
        r = self.rows("SELECT tag FROM seen WHERE key=?", (key,))
        return r[0]["tag"] if r else None

    def _note(self, key: str, tag: str) -> None:
        self.run("INSERT OR REPLACE INTO seen VALUES (?,?)", (key, tag))

    def _folder(self, address: str) -> tuple[int, int]:
        new = bad = 0
        try:
            top = folders.opened(address)
            found = []
            for p in top.rglob("*"):
                if p.suffix.lower() in ENDINGS and p.is_file() and not p.name.startswith((".", "~")):
                    found.append(p)
                    if len(found) >= MAX_FILES:
                        break
            for p in sorted(found):
                tag = folders.mark([p])
                if self._known(str(p)) == tag or not folders.complete([p]):
                    continue
                try:
                    if p.stat().st_size > MAX_FILE:
                        raise DocumentError("too large")
                    new += self.take(p.name, p.read_bytes(), "folder", str(p), f"{top.name}/{p.parent.relative_to(top).as_posix()}")["new"]  # its folders stay as they are there
                except DocumentError:
                    bad += 1
                self._note(str(p), tag)
        except (folders.FolderError, OSError) as exc:
            raise DocumentError("The folder cannot be opened now") from exc
        return new, bad

    def here(self) -> None:
        """What lies in the archive now: files that Track 1 or a person put there, moved, changed or took away."""
        rows, there = {}, set()
        for d in self.rows("SELECT * FROM documents WHERE state<>'removed' ORDER BY id"):
            rows[d["name"]] = d
        for base, dirs, names in os.walk(self.folder):
            dirs[:] = [x for x in dirs if not x.startswith(".")]
            for n in names:
                p = Path(base) / n
                if p.suffix.lower() not in ENDINGS or n.startswith((".", "~")):
                    continue
                name = p.relative_to(self.folder).as_posix()
                there.add(name)
                try:
                    tag, d = folders.mark([p]), rows.get(name)
                    if (self._known(name) == tag and (not d or d["state"] != "gone")) or not folders.complete([p]):
                        continue
                    data = p.read_bytes() if p.stat().st_size <= MAX_FILE else b""
                except OSError:  # open in another program
                    continue
                if not kind(data):
                    self._note(name, tag)
                    continue
                sha = hashlib.sha256(data).hexdigest()
                moved = next((x for x in rows.values() if x["sha"] == sha and x["state"] != "replaced" and (x["name"] == name or not self.file(x).exists())), None)
                if moved:  # the same file in another folder keeps what is known about it
                    self.run("UPDATE documents SET name=?, state=CASE state WHEN 'gone' THEN 'waiting' ELSE state END WHERE id=?", (name, moved["id"]))
                    rows.pop(moved["name"], None)
                    rows[name] = {**moved, "name": name, "state": "waiting" if moved["state"] == "gone" else moved["state"]}
                    self._note(name, tag)
                    continue
                if d:
                    self.run("UPDATE documents SET state='replaced', said='The file was changed' WHERE id=?", (d["id"],))
                    if self._known(name) == tag:
                        self._note(name, "")
                with self.lock:
                    if self._known(name) != tag:  # take() may have written it down since
                        self.add(p, sha, "trip" if any(p.parent.glob(f"{NOTE}*.json")) else "here")
        for name, d in rows.items():
            if name not in there and d["state"] not in ("gone", "replaced"):
                self.run("UPDATE documents SET state='gone', said='The file is no longer in the archive' WHERE id=?", (d["id"],))

    def _web(self, address: str) -> tuple[int, int]:
        with httpx.Client(timeout=30, follow_redirects=False, headers={"User-Agent": "G2B"}) as c:
            head, data = self._get(c, address, address)
            if data is None:
                return 0, 0
            if kind(data):
                got = self.take(unquote(urlsplit(address).path.rsplit("/", 1)[-1]) or "document", data, "url", address, urlsplit(address).hostname)
                self._note(address, head)
                return int(got["new"]), 0
            p = _Links()
            p.feed(data.decode("utf-8", "replace"))
            base = address if urlsplit(address).path.endswith("/") else address.rsplit("/", 1)[0] + "/" if "." in urlsplit(address).path.rsplit("/", 1)[-1] else address + "/"
            links = [u for u in dict.fromkeys(urljoin(base, x).split("#")[0] for x in p.found)
                     if urlsplit(u)[:2] == urlsplit(address)[:2] and Path(unquote(urlsplit(u).path)).suffix.lower() in ENDINGS][:MAX_FILES]  # only files of the same server
            if not links:
                raise DocumentError("There is no PDF, JPG or PNG at this address, and no list of such files")
            new = bad = 0
            for u in links:
                try:
                    head, data = self._get(c, u, address)
                    if data is not None:
                        new += self.take(unquote(urlsplit(u).path.rsplit("/", 1)[-1]), data, "url", u, urlsplit(u).hostname)["new"]
                        self._note(u, head)
                except DocumentError:
                    bad += 1
            return new, bad

    def _get(self, c: httpx.Client, url: str, top: str) -> tuple[str, bytes | None]:
        """-> what the server says about the version, and the content; None if it has not changed"""
        old = json.loads(self._known(url) or "{}")
        ask = {k: v for k, v in (("If-None-Match", old.get("etag")), ("If-Modified-Since", old.get("changed"))) if v}
        try:
            for _ in range(4):
                with c.stream("GET", url, headers=ask) as r:
                    if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                        url = urljoin(url, r.headers["location"])
                        if urlsplit(url).hostname != urlsplit(top).hostname or urlsplit(url).scheme not in ("http", "https"):
                            raise DocumentError("The address leads to another server. Connect that address itself")
                        continue
                    if r.status_code == 304:
                        return "", None
                    if r.status_code in (401, 403):
                        raise DocumentError("The server wants a login; G2B has none for it")
                    if r.status_code != 200:
                        raise DocumentError(f"The server answers {r.status_code}")
                    data = b""
                    for part in r.iter_bytes():
                        data += part
                        if len(data) > MAX_FILE:
                            raise DocumentError(f"larger than {MAX_FILE // 1_000_000} MB")
                    return json.dumps({"etag": r.headers.get("etag"), "changed": r.headers.get("last-modified")}), data
            raise DocumentError("The address leads in a circle")
        except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
            raise DocumentError("The server does not answer") from exc

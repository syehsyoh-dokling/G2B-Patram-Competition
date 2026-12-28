"""The only place where Track 2 calls Patram. Every raw answer is kept on disk, so scoring never needs the model again.

Prompts marked OFFICIAL are copied word for word from the examples BharatGen publishes with Patram 1.5
(https://bharatgen.com/blogs/introducing-patram-1-5/, read on 23 December 2026). The others were written for this track
and chosen on the development questions only.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import threading
import time
from pathlib import Path

BASE_URL = "https://api-fnvaqy8u.bharatgen.com/v1"

READ = {  # OFFICIAL: one prompt for each output format
    "md": "Parse this document to Markdown.",
    "html": "Parse this document page to semantic HTML. Use only structural tags (headings, paragraphs, lists, tables) and no CSS "
            "or style attributes.",
    "json": "Parse this document page to JSON, keeping its structure.",
}
ELEMENT = {  # OFFICIAL: element parsing, sent with an enlarged crop
    "table": "Parse this table to HTML. Keep merged cells with rowspan and colspan.",
    "chart": "Parse this chart image to JSON.",
}


class NotCached(RuntimeError):
    pass


class Cache:
    """One JSON object per line: key, what was asked, the raw answer, seconds."""

    def __init__(self, path: Path):
        self.path, self.rows, self.lock = Path(path), {}, threading.Lock()
        if self.path.exists():
            for ln in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(ln)
                    self.rows[r["key"]] = r
                except (json.JSONDecodeError, KeyError):
                    continue  # a line cut off by a crash: that question is simply asked again

    def put(self, row: dict) -> dict:
        with self.lock:
            self.rows[row["key"]] = row
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row


def file_id(path: str | Path, _memo={}) -> str:
    p = str(path)
    if p not in _memo:
        _memo[p] = hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
    return _memo[p]


def crop_bytes(path, box, factor=2) -> bytes:
    """Cut a region out of the page and enlarge it."""
    from PIL import Image

    im = Image.open(path).convert("RGB").crop(box)
    factor = min(factor, 2000 / max(im.size))
    im = im.resize((int(im.width * factor), int(im.height * factor)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


class Patram:
    """ask(images, prompt): images are page files, or (page file, box) for an enlarged crop."""

    name = "patram"

    def __init__(self, cache: Cache, online: bool = True, base_url: str = BASE_URL, per_minute: int = 30):
        self.cache, self.online, self.base_url, self.gap = cache, online, base_url, 60 / per_minute
        self.reader, self.lock, self.next_at, self.calls = None, threading.Lock(), 0.0, 0

    def _connect(self):
        with self.lock:
            if self.reader is None:
                from patram_orch.reader import PatramOpenAI

                self.reader = PatramOpenAI(base_url=self.base_url, model_id="auto")
        return self.reader

    def _wait(self):
        with self.lock:
            now = time.time()
            self.next_at = max(self.next_at, now) + self.gap
            wait = self.next_at - self.gap - now
            self.calls += 1
        if wait > 0:
            time.sleep(wait)

    def ask(self, images, prompt: str, max_tokens: int = 1536, note: dict | None = None) -> dict:
        images = [i if isinstance(i, tuple) else (i, None) for i in images]
        what = [file_id(p) + (":" + ",".join(map(str, b)) if b else "") for p, b in images]
        key = hashlib.sha256(json.dumps([what, prompt, max_tokens]).encode()).hexdigest()[:24]
        if key in self.cache.rows:
            return self.cache.rows[key]
        if not self.online:
            raise NotCached(f"no saved answer for {prompt[:80]!r}")
        r = self._connect()
        self._wait()
        content = []
        for p, b in images:
            data = crop_bytes(p, b) if b else Path(p).read_bytes()
            content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(data).decode()}})
        content.append({"type": "text", "text": prompt})
        t = time.time()
        x = r.client.chat.completions.create(model=r.model_id, temperature=0, max_tokens=max_tokens,
                                             messages=[{"role": "user", "content": content}])
        c = x.choices[0]
        return self.cache.put(dict(key=key, images=[[Path(p).stem, b] for p, b in images], prompt=prompt, text=c.message.content or "",
                                   finish=c.finish_reason, seconds=round(time.time() - t, 2), note=note or {}))


class Mock:
    """Plays Patram from the printed text and the gold answers, to test the pipeline. Its scores say nothing about Patram."""

    name = "mock"

    def __init__(self, truth: dict, questions: list[dict]):
        self.truth, self.gold, self.calls = truth, {q["id"]: q for q in questions}, 0

    def ask(self, images, prompt, max_tokens=1536, note=None) -> dict:
        self.calls += 1
        note, kind = note or {}, (note or {}).get("kind")
        pages = [Path(i[0] if isinstance(i, tuple) else i).stem for i in images] or note.get("pages", [])
        if kind == "read":
            text = self.truth[pages[0]]
        elif kind == "keys":
            ls = self.truth[pages[0]].splitlines()
            text = json.dumps({"document_number": ls[2][4:], "date": ls[3][6:], "title": ls[1]})
        elif kind == "answer":
            g = self.gold[note["q"]]
            hit = [n for n, p in enumerate(pages, 1) if p in g["pages"]]
            ok = g["must"] and len(hit) == len(set(g["pages"]))
            text = json.dumps({"answer": " and ".join(m[0] for m in g["must"]) if ok else None, "pages": hit if ok else [],
                               "evidence": " ".join(m[0] for m in g["must"]) if ok else None}, ensure_ascii=False)
        else:
            text = "yes" if kind == "verify" else note.get("mock", "")
        return dict(key="", text=text, seconds=0.0, finish="stop")

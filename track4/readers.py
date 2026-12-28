"""Where Patram's answers come from: saved answers (demo), the hosted API, or your own server.

Every reader offers page(path) -> ask(key, prompt, box) and, after use, ask.sec with the seconds per call.
Answers are cached on disk by image content + question, so a second run costs nothing.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
import threading
import time
from pathlib import Path

import bills
import engine as E

HOSTED = "https://api-fnvaqy8u.bharatgen.com/v1"
MAX_PIXELS = 2_200_000
ZOOM = 3.0  # a part of the page is enlarged at most this much


class NoSavedAnswer(Exception):
    """Demo mode was given a page it has no answers for."""


def prepared(path, box, folder: str) -> str:
    """The picture Patram gets: the page, or an enlarged part of it, never larger than about one A4 page at 150 dpi."""
    from PIL import Image

    src = Path(path)
    if box:
        src = Path(folder) / "part.png"
        E.crop(path, src, box, ZOOM)
    with Image.open(src) as img:
        k = (MAX_PIXELS / (img.width * img.height)) ** 0.5
        if k >= 1:
            return str(src)
        small = img.convert("RGB").resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)
    small.save(Path(folder) / "small.png")
    return str(Path(folder) / "small.png")


def digest(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:20]


def _key(img: str, prompt: str, box) -> str:
    return img + ":" + hashlib.sha256(json.dumps([prompt, box]).encode()).hexdigest()[:12]


def load_answers(path: Path) -> dict:
    if not path.exists():
        return {}
    return {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


class Live:
    """A model behind generate(image, prompt, max_tokens); per_minute limits the calls of all threads together."""

    def __init__(self, generate, cache: Path | None = None, per_minute: float = 0):
        self.generate, self.cache = generate, cache
        self.saved = load_answers(cache) if cache else {}
        self.gap, self.next, self.lock = 60 / per_minute if per_minute else 0, 0.0, threading.Lock()
        self.calls = 0

    def _wait(self):
        with self.lock:
            now = time.time()
            at = max(now, self.next)
            self.next = at + self.gap
        time.sleep(max(0, at - now))

    def page(self, path):
        img = digest(path)

        def ask(k, prompt, box=None):
            i = _key(img, prompt, box)
            if i not in self.saved:
                self._wait()
                with tempfile.TemporaryDirectory() as d:
                    src = prepared(path, box, d)
                    limit = next(n for s, n in bills.TOKENS.items() if k.startswith(s))
                    t = time.time()
                    text = self.generate(src, prompt, limit)
                row = {"id": i, "page": Path(path).name, "k": k, "text": text, "sec": round(time.time() - t, 3)}
                with self.lock:
                    self.calls += 1
                    self.saved[i] = row
                    if self.cache:
                        self.cache.parent.mkdir(parents=True, exist_ok=True)
                        with open(self.cache, "a", encoding="utf-8", newline="\n") as fh:
                            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            ask.sec[k] = self.saved[i]["sec"]
            return self.saved[i]["text"]

        ask.sec = {}
        return ask


class Saved:
    """Answers recorded earlier; no key, no GPU, no network."""

    def __init__(self, path: Path):
        self.saved = load_answers(path)
        self.pages = {i.split(":")[0] for i in self.saved}

    def page(self, path):
        return self.of(digest(path))

    def of(self, img: str):
        if img not in self.pages:
            raise NoSavedAnswer(img)

        def ask(k, prompt, box=None):
            r = self.saved.get(_key(img, prompt, box))
            if r is None:
                raise NoSavedAnswer(k)
            ask.sec[k] = r["sec"]
            ask.chars += len(r["text"])
            return r["text"]

        ask.sec, ask.chars = {}, 0
        return ask


def hosted(cache: Path | None, per_minute: float = 30) -> Live:
    return Live(E.openai_reader(HOSTED), cache, per_minute)


def own_server(base_url: str) -> Live:
    return Live(E.openai_reader(base_url))

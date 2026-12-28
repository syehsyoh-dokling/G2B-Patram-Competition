"""A shelf: any folder of PDFs, scans or photos becomes a library, with English and Hindi pages side by side.

  <folder>/pdf/       the documents (*.pdf, *.jpg, *.png); one file is one document
  <folder>/pages/     one picture for each page, made here. Patram reads the picture; the text layer of the PDF is not used
"""
from __future__ import annotations

import re
import threading
from pathlib import Path

from . import reading
from .answer import _NONE as NONE
from .answer import LOOK, RULE_SUM, agree, check, parse, prompt
from .library import Library
from .model import Cache
from .table_engine import TableAnswerer

TRANSLATE_PAGE = "\n\nTranslate this page to English. Keep every number."
# With the way out "not on this page", Patram took it also when a Hindi page did give the answer. Without it, the two answers must agree.
LOOK_HINDI = "{q}\nAnswer in a few words from this page only."
DPI = 150


def pages_of(folder: Path) -> list[dict]:
    """Draw every page that is not drawn yet, and return the documents."""
    out, target = [], Path(folder) / "pages"
    target.mkdir(parents=True, exist_ok=True)
    for f in sorted((Path(folder) / "pdf").iterdir()):
        if f.suffix.lower() == ".pdf":
            import pypdfium2

            with pypdfium2.PdfDocument(str(f)) as pdf:
                names = [f"{f.stem}-{i + 1}" for i in range(len(pdf))]
                for i, n in enumerate(names):
                    if not (target / f"{n}.jpg").exists():
                        pdf[i].render(scale=DPI / 72).to_pil().convert("RGB").save(target / f"{n}.jpg", quality=88)
        elif f.suffix.lower() in (".jpg", ".jpeg", ".png"):
            from PIL import Image, ImageOps

            names = [f"{f.stem}-1"]
            if not (target / f"{names[0]}.jpg").exists():
                ImageOps.exif_transpose(Image.open(f)).convert("RGB").save(target / f"{names[0]}.jpg", quality=88)
        else:
            continue
        out.append(dict(id=f.stem, pages=names))
    return out


class Shelf(Library):
    """A library whose pages may be Hindi. Patram translates a Hindi page once, and this translation helps to FIND the page. It is never shown
    and never answered from, because numbers can change in it (15 days became 24 in one test)."""

    def __init__(self, docs: list[dict], page_dir: Path, model, cache: Cache, online=True):
        super().__init__(docs, page_dir, model, cache, online)
        self.asked: dict[str, str] = {}
        self.one = threading.Lock()  # DuckDB takes one search at a time

    def hindi(self, page: str) -> bool:
        return len(re.findall("[\u0900-\u097f]", self.read("md", page))) > 200

    def labels(self, page: str, what: str) -> str:
        if what != "translation":
            return super().labels(page, what)
        if not self.hindi(page):
            return ""
        return self.model.ask([], self.read("md", page) + TRANSLATE_PAGE, 2500, note=dict(kind="translation", page=page, mock=""))["text"]

    def english(self, q: dict) -> str:
        en = super().english(q)
        if q.get("lang") == "hi":
            self.asked[en] = q["question"]
        return en

    def search(self, query: str, how: str, chunk: str, title=False, extra=(), k: int = 10) -> list[str]:
        with self.one:
            return super().search(f"{query} {self.asked.get(query, '')}", how, chunk, title, extra, k)


class ShelfAnswerer(TableAnswerer):
    """First the normal way. If its answer does not pass the checks, the best three pages are asked one by one, with the question in the words
    of the person: among several pages Patram lost its way in Hindi, on one page it did not. The same checks decide again."""

    def one(self, q: dict, en: str, ranked: list[str]) -> dict:
        r = super().one(q, en, ranked)
        if r.get("used") and any(self.lib.hindi(p) for p in r["cited"]):  # it made up a formula for a Hindi page (31 days instead of 1)
            r |= dict(held=r["answer"], answer=None, cited=[], why="a calculation from a Hindi page is not trusted")
        if r["answer"] is not None or not ranked:
            return r
        m, secs = self.lib.model, r["seconds"]
        said = q["question"] if q.get("lang") == "hi" else en
        for p in ranked[:self.k]:
            text = {p: "\n".join(reading.plain(h, self.lib.read(h, p)) for h in ("md+el", "html"))}
            x = m.ask([], prompt(said, [reading.unfence(self.lib.read(self.by, p))], 1, RULE_SUM), 400, note=dict(kind="answer", q=q["id"], by="one page", pages=[p]))
            secs += x["seconds"]
            a = parse(x["text"], [p])
            if a["answer"] is None:
                continue
            a["cited"] = [p]
            if check(en, a, text):
                continue
            if a.get("used"):
                continue
            v = m.ask([self.lib.path(p)], (LOOK_HINDI if self.lib.hindi(p) else LOOK).format(q=said), 80, note=dict(kind="look", q=q["id"], mock=a["answer"]))
            secs += v["seconds"]
            if NONE.match(v["text"].strip()) or not agree(a["answer"], v["text"]):
                continue
            return a | dict(why="", shown=[p], seconds=secs)
        return r | dict(seconds=secs)

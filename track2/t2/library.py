"""The library of pages: readings, document cards, search cards, the index, and which circular replaces which."""
from __future__ import annotations

import json
import re
from pathlib import Path

from patram_orch.engines.search import PageIndex

from . import reading
from .words import index_text, unfence

KEYS = ("document_number", "date", "title", "replaces_document_number", "corrects_document_number")
KEYS_PROMPT = ("Give the value of each of these keys: " + ", ".join(KEYS) + ". Return JSON: {" + ", ".join(f'"{k}": "..."' for k in KEYS) + "}. "
               "Use null for anything the page does not give.")  # OFFICIAL pattern for key-value extraction
CARD_PROMPT = ("Write eight short questions that a citizen could ask and that this page answers. Use everyday words, not the words of "
               "the page. Write one question on each line and nothing else.")
HINDI_PROMPT = "List the subjects of this page as search words in Hindi (Devanagari). Write them on one line, separated by commas."
TRANSLATE = "Translate this question to English. Write only the translation.\n"


class Bm25(PageIndex):
    """The shared DuckDB BM25 engine with one bulk insert for each piece, and a fixed order for equal scores."""

    ties_reversed = False

    def add(self, page_id: str, text: str) -> None:
        toks = index_text(text).split()
        self.con.execute("INSERT INTO pages VALUES (?, ?)", [page_id, len(toks)])
        if toks:
            self.con.execute("INSERT INTO postings SELECT ?, unnest(?::VARCHAR[])", [page_id, toks])

    def search(self, query: str, k: int = 3) -> list[tuple[str, float]]:
        """DuckDB adds the parts of a score in any order, so equal scores differ in the last digit and swap places from run to run (an old
        and a new version of a page often score the same). Rounding makes them equal; then the name of the page decides."""
        hits = sorted(super().search(query, 1_000_000), key=lambda h: h[0], reverse=self.ties_reversed)
        return sorted(hits, key=lambda h: -round(h[1], 6))[:k]


def loads(text: str):
    """First JSON object in a raw answer, or None."""
    text = unfence(text)
    for m in re.finditer(r"\{", text):
        try:
            return json.JSONDecoder().raw_decode(text[m.start():])[0]
        except json.JSONDecodeError:
            continue
    return None


def _norm(n) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(n or "").upper())


class Library:
    def __init__(self, docs: list[dict], page_dir: Path, model, cache, online=True):
        self.docs = {d["id"]: d for d in docs}
        self.page_dir, self.model, self.cache, self.online = Path(page_dir), model, cache, online
        self.pages = [p for d in docs for p in d["pages"]]
        self.doc_of = {p: d["id"] for d in docs for p in d["pages"]}
        self._idx, self._cards = {}, None

    def path(self, page: str) -> str:
        return str(self.page_dir / f"{page}.jpg")

    def read(self, how: str, page: str) -> str:
        return reading.read_page(how, self.path(page), self.model, self.cache, self.online)

    # ------------------------------------------------------------ document cards: number, title, what it replaces
    @property
    def cards(self) -> dict[str, dict]:
        if self._cards is None:
            self._cards = {}
            for d in self.docs.values():
                raw = self.model.ask([self.path(d["pages"][0])], KEYS_PROMPT, 300, note=dict(kind="keys", page=d["pages"][0]))["text"]
                o = loads(raw)
                self._cards[d["id"]] = {k: (o or {}).get(k) for k in KEYS}
            self._link()
        return self._cards

    def _link(self) -> None:
        """Turn 'replaces No. X' into links. A link counts only if X is the number of another document in the library."""
        by = {_norm(c["document_number"]): d for d, c in self._cards.items() if _norm(c["document_number"])}
        self.newer, self.fixes = {}, {}
        for d, c in self._cards.items():
            old, fixed = by.get(_norm(c["replaces_document_number"])), by.get(_norm(c["corrects_document_number"]))
            if old and old != d:
                self.newer[old] = d
            elif fixed and fixed != d:
                self.fixes.setdefault(fixed, []).append(d)

    # ------------------------------------------------------------ the index
    def labels(self, page: str, what: str) -> str:
        prompt, kind = (CARD_PROMPT, "card") if what == "questions" else (HINDI_PROMPT, "hindi")
        t = self.model.ask([self.path(page)], prompt, 400 if what == "questions" else 120, note=dict(kind=kind, page=page, mock=""))["text"]
        return "\n".join(dict.fromkeys(ln.strip() for ln in t.splitlines() if ln.strip()))

    def index(self, how: str, chunk: str, title: bool = False, extra: tuple = ()) -> tuple:
        """chunk: 'page' or 'piece'. title: put the title of the document on each piece. extra: 'questions', 'hindi'."""
        key = (how, chunk, title, tuple(extra))
        if key not in self._idx:
            ix, page_of = Bm25(), {}
            for d in self.docs.values():
                head = ""
                if title:
                    # OCR has no idea what a title is, so it uses the top three lines of its own page 1
                    head = " ".join(self.read("ocr", d["pages"][0]).splitlines()[1:3]) if how == "ocr" else str(self.cards[d["id"]]["title"] or "")
                for p in d["pages"]:
                    text = self.read(how, p)
                    parts = [reading.plain(how, text)] if chunk == "page" else reading.pieces(how, text)
                    parts = [f"{head} {t}" for t in parts]
                    for x in extra:
                        lab = self.labels(p, x)
                        if chunk == "page":
                            parts[0] += "\n" + lab
                        else:
                            parts += [f"{head} {ln}" for ln in (lab.splitlines() if x == "questions" else [lab])]
                    for i, t in enumerate(parts):
                        page_of[f"{p}#{i}"] = p
                        ix.add(f"{p}#{i}", t)
            self._idx[key] = (ix, page_of)
        return self._idx[key]

    def search(self, query: str, how: str, chunk: str, title=False, extra=(), k: int = 10) -> list[str]:
        """Pages, best first; a page counts with its best piece."""
        ix, page_of = self.index(how, chunk, title, extra)
        out = dict.fromkeys(page_of[c] for c, _ in ix.search(index_text(query), 200))
        return list(out)[:k]

    def english(self, q: dict) -> str:
        if q.get("lang") != "hi":
            return q["question"]
        return self.model.ask([], TRANSLATE + q["question"], 120, note=dict(kind="translate", q=q["id"], mock=q["question"]))["text"].strip()

    # ------------------------------------------------------------ versions
    def current(self, question: str, ranked: list[str]) -> list[str]:
        """Swap pages of a replaced circular for the same page of the newest one, and put a corrigendum before what it corrects.
        If the question names a circular by its number, that circular comes first and nothing is swapped for it."""
        cards, qn = self.cards, _norm(question)
        named = {d for d, c in cards.items() if len(_norm(c["document_number"])) > 5 and _norm(c["document_number"]) in qn}
        # HALL/04/2025 is also the start of HALL/04/2025-C1: keep only the longest number that matches
        named = {d for d in named if not any(o != d and _norm(cards[d]["document_number"]) in _norm(cards[o]["document_number"]) for o in named)}
        out: list[str] = [p for p in ranked if self.doc_of[p] in named]
        for p in ranked:
            d = self.doc_of[p]
            if d in named:
                continue
            new, seen = d, set()
            while new in self.newer and new not in seen:
                seen.add(new)
                new = self.newer[new]
            if new != d:
                n = min(self.docs[d]["pages"].index(p), len(self.docs[new]["pages"]) - 1)
                p = next((r for r in ranked if self.doc_of[r] == new), self.docs[new]["pages"][n])
            for c in self.fixes.get(new, []):
                out += self.docs[c]["pages"][:1]
            out.append(p)
        return list(dict.fromkeys(out))

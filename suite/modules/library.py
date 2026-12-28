"""Module "library" (Track 2): a question in English or Hindi -> an answer with its page, or "not in the library".

It looks after the archive (suite/archive.py): truck papers that Track 1 filed, contracts, memos, old files. Three things can be done with it:
  find      while a person types, without a model: document, folder, page (suite/quickfind.py)
  ask       a question in words; Patram answers from the best pages. The own documents are asked first, then a few sample circulars
  match     agreed prices in contracts and memos against the invoices of the trips (suite/matching.py)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Literal

from fastapi import FastAPI, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from suite import archive, news, words
from suite.common import ROOT, NotInDemo, Records, data_folder, guard, now, openai_client, patram_text
from suite.documents import MAX_FILE, WAYS, DocumentError, Store

sys.path.insert(0, str(ROOT / "track2"))
import run_track2 as engine  # noqa: E402
from suite import matching, quickfind  # noqa: E402
from t2 import reading  # noqa: E402
from t2.careful import CarefulAnswerer, CarefulShelfAnswerer  # noqa: E402
from t2.library import TRANSLATE  # noqa: E402
from t2.rules import RulesAnswerer, RulesShelfAnswerer  # noqa: E402
from t2.second import SecondAnswerer, SecondShelfAnswerer  # noqa: E402
from t2 import shelf as _shelf  # noqa: E402
from t2.shelf import ShelfAnswerer  # noqa: E402
from t2.table_engine import TableAnswerer  # noqa: E402

LIVE = os.environ.get("SUITE_MODE", "demo") != "demo"
RULINGS = ROOT / "suite" / "rulings"  # rulings of a High Court about wrong truck papers (suite/rulings.py --fetch)
TRUCKS = ROOT / "track2" / "transport"  # real circulars about trucks; their pages stay on this computer (track2/run_transport.py --fetch)
SYSTEM = engine.SYSTEMS[next(n for n in engine.SYSTEMS if n.startswith("K."))]
OWN = {**SYSTEM, "find": {**SYSTEM["find"], "extra": ("translation",)}}
db, lock = Records(data_folder("library")), threading.Lock()
watch = news.Watch(data_folder("library"))
store, wake, stop = Store(data_folder("library"), data_folder("archive")), threading.Event(), threading.Event()
SAMPLES = ROOT / "suite" / "samples" / "archive"
OFFICIAL = ((TRUCKS, "trucks", "General/Rules for trucks"), (RULINGS, "rulings", "General/Court rulings"))
MOST = 25  # so many documents are looked at for one question; the quick search chooses them
_state: dict = {}
_shelves: dict = {}
_match: dict = {"key": None, "found": [], "seen": {}, "papers": None}


class Shelf(_shelf.Shelf):
    """The measured library counts a page as Hindi from 200 letters. A notice of a company is often shorter; without this it had no translation and was not found."""

    def hindi(self, page: str) -> bool:
        t = self.read("md", page)
        n = len(re.findall("[\u0900-\u097f]", t))
        return n > 200 or n >= 40 and n > len(re.findall("[A-Za-z]", t))


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    folder: str = Field("", max_length=300, description="ask only the documents in this folder of the archive")


class Place(BaseModel):
    address: str = Field(min_length=3, max_length=500, pattern=r"^[^\r\n]*$")
    minutes: Literal[0, 1, 15, 60, 1440] = 15


# ---------------------------------------------------------------- the libraries
class Asker:
    """System V answers. The demo, which has only saved answers, falls back to R, M and then L for a question that was saved before these existed."""

    def __init__(self, lib, system: dict, *kinds):
        self.lib, self.system, self.kinds, self.made = lib, system, kinds, {}

    def __call__(self, q: dict) -> dict:
        for kind in self.kinds:
            try:
                if kind not in self.made:
                    self.made[kind] = kind(self.lib, **self.system)
                return self.made[kind](q)
            except engine.NotCached:
                if kind is self.kinds[-1]:
                    raise
        raise engine.NotCached("no saved answer")


def model():
    """New answers go to this module's own file; the measured ones in track2/ are only read."""
    with lock:
        if "model" not in _state:
            cache = engine.Cache(data_folder("library") / "answers.jsonl")
            saved = [engine.DATA / "cache.jsonl", engine.DATA / "cache_tables.jsonl", engine.DATA / "cache_careful.jsonl", TRUCKS / "cache.jsonl", TRUCKS / "cache_careful.jsonl", SAMPLES / "answers.jsonl",
                     *([ROOT / "suite" / "scenarios" / "library_answers.jsonl"] if os.environ.get("SUITE_SCENARIOS") else [])]
            cache.rows = {**{k: v for f in saved for k, v in engine.Cache(f).rows.items()}, **cache.rows}
            m = engine.Patram(cache, online=LIVE, per_minute=600)  # the way to Patram keeps the real limit, for all modules together
            if LIVE:
                m.reader = SimpleNamespace(client=openai_client(), model_id=os.environ.get("PATRAM_MODEL", "patram"))
            _state["model"] = m
        return _state["model"]


def samples():
    m = model()
    with lock:
        if "samples" not in _state:
            _state["samples"] = Asker(engine.Library(engine.load("test")[0], engine.DATA / "pages", m, m.cache, online=LIVE), SYSTEM, SecondAnswerer, RulesAnswerer, CarefulAnswerer, TableAnswerer)
        return _state["samples"]


def own(question: str = "", folder: str = ""):
    """The documents that Patram has read, or None. In a large archive the quick search first chooses the documents that fit the question."""
    m, ready = model(), store.rows("SELECT id, name, pages, way FROM documents WHERE state='ready' ORDER BY id")
    ready = [d for d in ready if (not folder or d["name"].startswith(folder + "/")) and (LIVE or d["way"] != "trip")]  # the demo has no saved answers about the papers of a truck
    if len(ready) > MOST:
        text = question
        if re.search("[\u0900-\u097f]", question):
            text += " " + m.ask([], TRANSLATE + question, 120)["text"]
        best = [h["doc"] for h in quickfind.find(store.rows, text, folder, MOST * 3, any_word=True)["hits"]]
        chosen = [d for i in best for d in ready if d["id"] == i][:MOST]
        ready = sorted(chosen, key=lambda d: d["id"])
    key = tuple(d["id"] for d in ready)
    with lock:
        if key and key not in _shelves:
            while len(_shelves) >= 8:
                _shelves.pop(next(iter(_shelves)))
            docs = [dict(id=f"D{d['id']}", pages=[f"D{d['id']}-{k + 1}" for k in range(d["pages"])]) for d in ready]
            _shelves[key] = Asker(Shelf(docs, store.pages, m, m.cache, online=LIVE), OWN, SecondShelfAnswerer, RulesShelfAnswerer, CarefulShelfAnswerer, ShelfAnswerer)
        return _shelves.get(key)


def read(d: dict) -> None:
    """Patram reads every page once; after that, questions need only the text and one look at the page."""
    if d["way"] == "trip" and (os.environ.get("SUITE_SCENARIOS") or re.search(r"/\d+ Truck\.\w+$", d["name"])):  # as in the demo: what the gate read is enough to find it. A photo of a truck is no paper
        store.run("UPDATE documents SET state='filed', said='' WHERE id=?", (d["id"],))
        return
    try:
        store.run("UPDATE documents SET state='reading', said='' WHERE id=?", (d["id"],))
        names = store.draw(d)
        store.run("UPDATE documents SET pages=? WHERE id=?", (len(names), d["id"]))
        m = model()
        lib = Shelf([dict(id="x", pages=names)], store.pages, m, m.cache, online=LIVE)

        hindi = CarefulShelfAnswerer(lib, **OWN) if LIVE else None

        def one(p: str) -> None:
            for how in ("md+el", "html", "json"):
                lib.read(how, p)
            lib.labels(p, "translation")
            if LIVE:
                hindi.in_hindi(p)  # a page in Hindi helps to find it for a question in Hindi
            store.run("UPDATE documents SET said=CAST(CAST(said AS INTEGER)+1 AS TEXT) WHERE id=? AND state='reading'", (d["id"],))

        with ThreadPoolExecutor(4) as pool:
            list(pool.map(one, names))
        card = lib.cards["x"]
        if d["way"] != "trip":
            terms_of(d["id"], names, lib)
        store.run("UPDATE documents SET state='ready', said='', number=?, title=?, date=? WHERE id=? AND state='reading'", (*(str(card[k])[:300] if card.get(k) else None for k in ("document_number", "title", "date")), d["id"]))
    except Exception as exc:  # the text of an error may hold an address
        print("document not read:", type(exc).__name__, flush=True)
        said = str(exc) if isinstance(exc, DocumentError) else "The demo cannot read new documents. Choose where Patram runs under Settings" if isinstance(exc, engine.NotCached) else "Patram did not answer, or the file is damaged"
        state = "failed"
        if d["way"] == "trip" and isinstance(exc, engine.NotCached):  # what Track 1 read is enough to find it
            state, said = "filed", ""
        store.run("UPDATE documents SET state=?, said=? WHERE id=? AND state='reading'", (state, said, d["id"]))


def terms_of(i: int, names: list[str], lib) -> None:
    """Agreed prices on contracts, price lists and memos: two looks at each page, compared by code."""
    m = lib.model
    got = [matching.read_prices(lambda *q: m.ask(*q)["text"], lib.path(p), lib.read("md+el", p), reading.plain("html", lib.read("html", p))) for p in names]
    store.run("INSERT OR REPLACE INTO terms VALUES (?,?)", (i, json.dumps(got, ensure_ascii=False, default=str)))


def pieces(i: int, names: list[str] = (), lib=None) -> None:
    """Fill the quick search: name and folder, the values of Track 1, and the text of every page in pieces."""
    d = store.rows("SELECT * FROM documents WHERE id=?", (i,))[0]
    folder, _, file = d["name"].rpartition("/")
    out = [(0, "name", f"{Path(file).stem} {folder.replace('/', ' ')} {d['number'] or ''} {d['title'] or ''}")]
    for n in _state.get("notes", {}).get(folder, []):
        papers = n["files"].get(file) or (["Tax invoice"] if n["module"] == "invoices" and not n["files"] else [])
        for k, paper in enumerate(papers, 1):
            v = {**n["values"].get(paper, {})}
            if paper == "Tax invoice":
                v |= {f"article {j}": f"{x.get('description')} HSN {x.get('hsn')}, {x.get('quantity')} at {x.get('rate')}" for j, x in enumerate(n.get("lines") or [], 1)}
            page = k if n["files"] else next((j for m in _state["notes"][folder] for j, x in enumerate(m["files"].get(file) or [], 1) if x == "Tax invoice"), 0)
            if v and page:
                out.append((page, paper, f"{paper}: " + ", ".join(f"{a.replace('_', ' ')} {str(b)[:10] if a.endswith('date') else b}" for a, b in v.items())))
    for k, p in enumerate(names, 1):
        out += quickfind.of_page(k, "text", lib.read("md+el", p)) + quickfind.of_page(k, "translation", lib.labels(p, "translation"))
    quickfind.put(store.run, store.rows, i, out)


def know() -> None:
    """Take in what Track 1 wrote into the archive, and bring the quick search of these trips up to date."""
    notes: dict[str, list] = {}
    for n in archive.notes(store.folder):
        notes.setdefault(n["folder"], []).append(n)
    _state["notes"] = notes
    for d in store.rows("SELECT * FROM documents WHERE state NOT IN ('removed','replaced','gone','reading')"):
        sign = hashlib.sha256(json.dumps([d["name"], d["state"] == "ready", d["title"], notes.get(d["name"].rpartition("/")[0])], default=str).encode()).hexdigest()[:20]
        if d["sign"] == sign:
            continue
        names = [f"D{d['id']}-{k + 1}" for k in range(d["pages"])] if d["state"] == "ready" else []
        m = model()
        pieces(d["id"], names, Shelf([dict(id="x", pages=names)], store.pages, m, m.cache, online=LIVE) if names else None)
        store.run("UPDATE documents SET sign=? WHERE id=?", (sign, d["id"]))


# ---------------------------------------------------------------- do the invoices keep to what was agreed?
def same(a: str, b: str) -> bool | None:
    try:
        said = model().ask([], matching.SAME.format(a=a, b=b), 5)["text"].strip().lower()
    except engine.NotCached:
        return None
    return True if said.startswith("yes") else False if said.startswith("no") else None


def price_papers() -> list[dict]:
    return store.rows("SELECT d.id, d.name, t.data FROM documents d JOIN terms t ON t.doc=d.id WHERE d.state='ready' ORDER BY d.id")


def match() -> None:
    """Compare again when an invoice, a contract or a memo came, changed or went."""
    invoices = matching.invoices_of([n for ns in _state.get("notes", {}).values() for n in ns])
    docs = price_papers()
    key = json.dumps([invoices, docs], default=str, sort_keys=True)
    seen: dict[str, int] = {}
    for n in (n for ns in _state["notes"].values() for n in ns if n["module"] == "invoices"):
        seen[n["txn"]] = max(n["record"], seen.get(n["txn"], 0))
    if key == _match["key"]:
        _match.update(seen=seen, papers=docs)
        return
    terms = [t for d in docs for t in matching.agreed(d, [{**p, **{k: matching.when(p.get(k)) for k in ("document_date", "applies_from", "applies_until")}} for p in json.loads(d["data"])])]
    names, out, ask = {d["id"]: d["name"] for d in docs}, [], patram_text()
    for f in matching.compare(invoices, terms, same):
        if f["state"] == "SAME":
            text, by = " ".join(matching.facts(f)[0]), "engine"
        else:
            try:
                said = matching.tell(ask, f)
            except NotInDemo:
                said = matching.tell(None, f)
            text, by = said.text, said.by
        x = matching.plain({k: f[k] for k in ("key", "state", "stop", "txn", "gap", "total")})
        t, inv, o = f["term"], f["invoice"], f["other"]
        out.append({**x, "text": text, "by": by, "article": f["line"]["article"] if f["line"] else None, "rate": float(f["line"]["rate"]) if f["line"] else None, "price": float(t["price"]) if t else None,
                    "invoice": {"number": inv["number"], "date": inv["date"] and inv["date"].isoformat(), "supplier": archive.company(inv["supplier"]), "folder": inv["folder"]},
                    "paper": {"id": t["doc"], "page": t["page"], "kind": t["kind"], "name": names[t["doc"]]} if t else None, "other": {"txn": o["txn"], "number": o["number"], "folder": o["folder"]} if o else None})
    _match.update(key=key, found=out, seen=seen, papers=docs)


def spot(folder: str) -> dict | None:
    """The page of the tax invoice in the folder of its trip."""
    for n in _state["notes"].get(folder, []):
        for file, papers in n["files"].items():
            if "Tax invoice" in papers and (d := store.rows("SELECT id FROM documents WHERE name=? AND state NOT IN ('removed','replaced','gone')", (f"{folder}/{file}",))):
                return {"id": d[0]["id"], "page": papers.index("Tax invoice") + 1, "name": f"{folder}/{file}"}
    return None


def loop() -> None:
    pause = 3.0
    while not stop.is_set():
        try:
            t = time.time()
            store.here()
            know()
            match()
            pause = min(60.0, max(3.0, 5 * (time.time() - t)))  # a very large archive is looked through less often
            for s in store.rows("SELECT * FROM sources WHERE next<=? AND (minutes>0 OR checked IS NULL)", (time.time(),)):
                store.look(s)
            if d := store.rows("SELECT * FROM documents WHERE state='waiting' ORDER BY way='trip', id LIMIT 1"):  # contracts and memos first
                if d[0]["way"] == "trip":  # the papers of trucks come in numbers: several side by side
                    with ThreadPoolExecutor(6) as pool:
                        list(pool.map(read, store.rows("SELECT * FROM documents WHERE state='waiting' AND way='trip' ORDER BY id LIMIT 6")))
                else:
                    read(d[0])
                continue
        except Exception as exc:
            print("documents:", type(exc).__name__, flush=True)
        wake.wait(pause)
        wake.clear()


@asynccontextmanager
async def life(_):
    stop.clear()
    threading.Thread(target=loop, daemon=True).start()
    yield
    stop.set()
    wake.set()


app = guard(FastAPI(title="Document library", lifespan=life, docs_url=None, redoc_url=None))


@app.get("/health")
def health():
    return {"module": "library", "ok": True}


# ---------------------------------------------------------------- questions
def answer(who, text: str) -> dict:
    with lock:  # the library builds its index on the first question
        r = who(dict(id="ask", question=text, lang="hi" if re.search("[\u0900-\u097f]", text) else "en"))
    lib, sources = who.lib, []
    for p in r["cited"]:
        card = lib.cards[lib.doc_of[p]]
        sources.append({"page_id": p, "page": lib.docs[lib.doc_of[p]]["pages"].index(p) + 1, "number": card.get("document_number"), "title": card.get("title"), "date": card.get("date")} | place(p))
    return {"outcome": "ANSWER" if r["answer"] else "NOT FOUND", "why": [r["why"]] if r["why"] else [], "answer": r["answer"],
            "evidence": r["evidence"], "sources": sources, "calculated": bool(r.get("engine"))}


def place(page_id: str) -> dict:
    """Where the original of this page lies."""
    m = re.fullmatch(r"D(\d+)-(\d+)", page_id)
    d = m and store.rows("SELECT id, name, pages FROM documents WHERE id=?", (int(m[1]),))
    return {"document": d[0]["id"], "file": d[0]["name"], "pages": d[0]["pages"]} if d else {}


WHERE = {"grand_total": ("Tax invoice", "The total of invoice {n} is Rs {v:,.2f}."), "packages": ("Tax invoice", "Invoice {n} has {v:.0f} packages."),
         "vehicle_number": ("Lorry receipt", "The goods of invoice {n} came with vehicle {v}."), "valid_until": ("E-way bill", "The e-way bill of invoice {n} is valid until {v}.")}


def checked(question: str, folder: str) -> dict | None:
    """The total, packages, vehicle or last valid day of one invoice: the gate has read it from the papers three times and compared it, so it is not read again."""
    if not (want := words.one_value(question)):
        return None
    flat = lambda v: re.sub(r"[^A-Z0-9]", "", str(v or "").upper())  # noqa: E731
    (paper, line), found = WHERE[want[1]], []
    for place_, notes in list(_state.get("notes", {}).items()):
        for n in notes if not folder or place_.startswith(folder) else []:
            v = n["values"].get(paper, {})
            if n["module"] == "trucks" and n["outcome"] == "GO" and flat(n["values"].get("Tax invoice", {}).get("invoice_number")) == flat(want[0]) and v.get(want[1]) is not None:
                found.append((v[want[1]], next((f"{place_}/{f}" for f, papers in n["files"].items() if paper in papers), "")))
    if len({str(v) for v, _ in found}) != 1:  # not here, or two trucks with this invoice number and other values: the search shows its pages
        return None
    d = store.rows("SELECT id FROM documents WHERE name=? AND state NOT IN ('removed','replaced','gone')", (found[-1][1],))
    if not d:
        return None
    text = line.format(n=want[0], v=str(found[0][0])[:10] if want[1] == "valid_until" else found[0][0])
    page_id = f"D{d[0]['id']}-1"
    return {"outcome": "ANSWER", "why": [], "answer": text, "evidence": "Not searched: Patram read this value from the papers at the gate, and the papers of this truck agree.", "calculated": True, "sources": [{"page_id": page_id, "page": 1, "number": want[0], "title": paper, "date": None} | place(page_id)]}


MENUS = json.loads((SAMPLES / "menus.json").read_text(encoding="utf-8"))
OF_A_TRUCK = [("Gate Clearance", "Until when is the e-way bill of invoice {n} valid?", "बिल {n} का ई-वे बिल किस तारीख तक मान्य है?"),
              ("Arrival Log", "Which vehicle brought the goods of invoice {n}?", "बिल {n} का माल किस गाड़ी से आया?"),
              ("Invoice Verification", "What is the total of invoice {n}?", "बिल {n} की कुल राशि कितनी है?")]


def spelled(question: str) -> str:
    """The demo knows its questions by their exact words: a missing question mark, another space or a small letter must not matter."""
    flat = lambda s: re.sub(r"[\s?।.]+", " ", s).strip().lower()  # noqa: E731
    known = [x["q"] for m in MENUS for x in m["ask"]] + json.loads((SAMPLES / "questions.json").read_text(encoding="utf-8")) + examples()
    return next((k for k in known if flat(k) == flat(question)), question)


@app.post("/v1/records", status_code=201)
def ask(q: Question):
    said, folder = q.question.strip(), archive.inside(q.folder)
    if not LIVE:
        said = spelled(said)
        if any(x["q"] == said for m in MENUS for x in m["ask"]) and not sampled():  # the example needs the sample archive
            add_samples()
            for _ in range(150):
                time.sleep(0.2)
                if not store.rows("SELECT 1 FROM documents WHERE origin='sample' AND state IN ('waiting','reading') LIMIT 1"):
                    break
    out = checked(said, folder)
    if out:
        i = db.add(said, [])
        db.run("UPDATE records SET state='ready', outcome=?, result=? WHERE id=?", (out["outcome"], json.dumps(out, ensure_ascii=False), i))
        return db.one(i)
    text = said
    if LIVE and words.LETTERS.search(said):  # Gujarati, Bengali, Tamil, Telugu, Kannada and others: asked in English from here on. Hindi and Marathi have their own way
        text = words.english(lambda prompt, n: model().ask([], prompt, n)["text"], said, companies())
    mine = lambda: own(text, folder)  # noqa: E731
    have = bool(store.rows("SELECT 1 FROM documents WHERE state='ready' AND way<>'trip' LIMIT 1"))
    for who in (mine,) if folder or LIVE and have else (mine, samples):  # the sample circulars must not answer for a company that has its own
        try:
            if (w := who()) and (got := answer(w, text)):
                out = got if out is None or got["answer"] else out
        except engine.NotCached:
            continue
        if out and out["answer"]:
            break
    if out is None:
        raise HTTPException(404, "not in the demo")
    i = db.add(said, [])
    db.run("UPDATE records SET state='ready', outcome=?, result=? WHERE id=?", (out["outcome"], json.dumps(out, ensure_ascii=False), i))
    return db.one(i)


@app.get("/v1/records")
def index():
    return db.rows("SELECT * FROM records WHERE state='ready' ORDER BY id DESC LIMIT 50")


@app.get("/v1/records/{i}")
def record(i: int):
    return db.one(i)


@app.get("/v1/pages/{page_id}")
def page(page_id: str):
    if re.fullmatch(r"D\d+-\d+", page_id) and (store.pages / f"{page_id}.jpg").exists():
        return FileResponse(store.pages / f"{page_id}.jpg")
    known = {p for d in engine.load("test")[0] for p in d["pages"]}
    if page_id not in known:
        raise HTTPException(404, "no such page")
    return FileResponse(engine.DATA / "pages" / f"{page_id}.jpg")


def trucks() -> list[dict]:
    """Questions about the circulars for trucks, if those circulars are here."""
    ready = store.rows("SELECT name FROM documents WHERE state='ready'")
    have = {Path(d["name"]).stem for d in ready}
    return [q for f in (RULINGS, TRUCKS) for q in json.loads((f / "examples.json").read_text(encoding="utf-8")) if q["document"] in have]


@app.get("/v1/examples")
def examples():
    """With own documents, questions about trucks; without, questions of every kind about the sample circulars: text, table, chart, a changed fee, Hindi,
    one the library cannot answer, and two that need a calculation. The demo has saved answers for all of them."""
    ids = ('test001', 'test010', 'test064', 'test015', 'test016', 'test037', 'test081')
    sums = ("How many more book racks than notice boards are to be supplied?", "What percentage of all girls trained in athletics?")
    first = [q["question"] for q in trucks()]
    if store.rows("SELECT 1 FROM documents WHERE state='ready' AND origin='sample' LIMIT 1"):
        first = json.loads((SAMPLES / "questions.json").read_text(encoding="utf-8")) + first
    return first + ([] if LIVE and store.rows("SELECT 1 FROM documents WHERE state='ready'") else [q["question"] for q in engine.load("test")[1] if q["id"] in ids] + list(sums))


@app.get("/v1/examples/menus")
def menus():
    """For pages of the menu, one question in English and one in Hindi: about the sample archive (the demo adds it with the first question),
    else about the papers of the newest truck that the gate let go."""
    if not LIVE or sampled():
        return [{"menu": m["menu"], "ask": [x["q"] for x in m["ask"]]} for m in MENUS]
    seen: dict[str, int] = {}
    good = [n["values"] for ns in list(_state.get("notes", {}).values()) for n in ns if n["module"] == "trucks" and n["outcome"] == "GO"]
    for v in good:
        k = str((v.get("Tax invoice") or {}).get("invoice_number"))
        seen[k] = seen.get(k, 0) + 1
    for v in reversed(good):
        n = str((v.get("Tax invoice") or {}).get("invoice_number"))
        if seen[n] == 1 and words.CODE.fullmatch(n) and all((v.get(paper) or {}).get(k) is not None for k, (paper, _) in WHERE.items()):
            return [{"menu": menu, "ask": [en.format(n=n), hi.format(n=n)]} for menu, en, hi in OF_A_TRUCK]
    return []


def sampled() -> bool:
    return bool(store.rows("SELECT 1 FROM documents WHERE state='ready' AND origin='sample' LIMIT 1"))


# ---------------------------------------------------------------- documents
def take(files: list[UploadFile], way: str, origin: str, folder: str) -> list[dict]:
    out = []
    for f in files[:50]:
        name = f.filename or "document"
        try:
            d = store.take(name, f.file.read(MAX_FILE + 1), way, origin, folder)
            out.append({"id": d["id"], "name": d["name"], "state": d["state"], "new": d["new"]})
        except DocumentError as exc:
            out.append({"id": None, "name": name, "state": "refused", "new": False, "why": str(exc)})
    wake.set()
    return out


def shown(d: dict) -> dict:
    folder, _, file = d["name"].rpartition("/")
    return {**{k: d[k] for k in ("id", "origin", "added", "pages", "state", "said", "number", "title", "date")}, "name": file, "folder": folder, "way": WAYS[d["way"]]}


def companies() -> list[str]:
    """The names that a question may mean: suppliers, and the carriers named in the papers about transport."""
    carriers = [re.sub(r"\b(transport|contract|agreement|rates?|\d+)\b", "", Path(d["name"]).stem, flags=re.I) for d in store.rows("SELECT name FROM documents WHERE name LIKE 'General/Freight/%' AND state='ready'")
                if re.search("contract|agreement", d["name"], re.I)]
    return list(dict.fromkeys(" ".join(x.split()) for x in [*(re.sub(r" [0-9A-Z]{15}$", "", s.split("/")[-1]) for s in suppliers()), *carriers] if x.strip()))


def suppliers() -> list[str]:
    top = store.folder / "Suppliers"
    return [f"Suppliers/{p.name}" for p in sorted(top.iterdir()) if p.is_dir()][:200] if top.is_dir() else []


@app.get("/v1/documents")
def documents(folder: str = ""):
    """One folder of the archive: the folders in it with the number of their documents, and its own documents."""
    folder, inner, mine, busy = archive.inside(folder), {}, [], 0
    for d in store.rows("SELECT * FROM documents WHERE state NOT IN ('removed','replaced','gone') ORDER BY name"):
        busy += d["state"] in ("waiting", "reading")
        if folder and not d["name"].startswith(folder + "/"):
            continue
        rest = d["name"][len(folder) + 1 if folder else 0:]
        if "/" in rest:
            inner[rest.split("/")[0]] = inner.get(rest.split("/")[0], 0) + 1
        else:
            mine.append(shown(d))
    return {"documents": mine[:500], "folders": [{"name": k, "count": v} for k, v in inner.items()], "at": folder, "busy": busy, "suggest": [f"{s}/{x}" for s in suppliers() for x in ("Contracts", "Price memos")] + ["General", "Old papers"], "samples": not store.rows("SELECT 1 FROM documents WHERE origin='sample' AND state<>'removed' LIMIT 1"),
            "sources": store.rows("SELECT id, kind, address, minutes, checked, said FROM sources ORDER BY id"), "root": str(store.folder), "live": LIVE,
            "trucks": any((f / "pdf").is_dir() and not store.rows("SELECT 1 FROM documents WHERE origin=? AND state<>'removed'", (o,)) for f, o, _ in OFFICIAL)}


@app.get("/v1/vendor")
def vendor_papers(gstin: str = Query("", max_length=15, pattern=r"^[0-9A-Z]*$"), name: str = Query("", max_length=200)):
    """The folder of a vendor, and its contracts, price memos and other papers. Papers of trips stand on the page of the purchase."""
    top = archive.supplier_folder(store.folder, gstin, name) if gstin else store.folder / "General" / "Freight" / (archive.company(name) or archive.UNKNOWN)
    at = top.relative_to(store.folder).as_posix()
    return {"folder": at, "live": LIVE, "documents": [shown(d) for d in store.rows("SELECT * FROM documents WHERE state NOT IN ('removed','replaced','gone') AND way<>'trip' ORDER BY name") if d["name"].startswith(at + "/")]}


@app.get("/v1/documents/{i}")
def document(i: int):
    d = store.rows("SELECT id, name, state, said, pages, number, title, date, origin FROM documents WHERE id=?", (i,))
    if not d:
        raise HTTPException(404, "no such document")
    return d[0]


@app.get("/v1/documents/{i}/file")
def original(i: int):
    """The file itself, as it came in."""
    d = store.rows("SELECT * FROM documents WHERE id=? AND state NOT IN ('removed','gone','replaced')", (i,))
    if not d or not store.file(d[0]).is_file():
        raise HTTPException(404, "no such document")
    p = store.file(d[0])
    return FileResponse(p, media_type={".pdf": "application/pdf", ".png": "image/png"}.get(p.suffix.lower(), "image/jpeg"), filename=p.name, content_disposition_type="inline")


@app.get("/v1/find")
def find(q: str = Query(max_length=200), folder: str = Query("", max_length=300)):
    """While a person types: which document, in which folder, on which page. No model is asked."""
    t, got = time.perf_counter(), quickfind.find(store.rows, q, archive.inside(folder), 20)
    ids = {h["doc"] for h in got["hits"]}
    docs = {d["id"]: d for d in store.rows(f"SELECT * FROM documents WHERE id IN ({','.join('?' * len(ids))})", tuple(ids))}
    papers = lambda d, page: next((v[page - 1] for n in _state.get("notes", {}).get(d["name"].rpartition("/")[0], []) for f, v in n["files"].items() if f == d["name"].rpartition("/")[2] and 0 < page <= len(v)), None)  # noqa: E731
    return {"hits": [{**shown(docs[h["doc"]]), "page": h["page"], "also": [p for p in h["pages"] if p != h["page"]][:8], "text": h["text"], "head": h["head"], "paper": papers(docs[h["doc"]], h["page"])} for h in got["hits"]], "read_as": got["read_as"], "ms": round(1000 * (time.perf_counter() - t), 1)}


def unread(txn: str) -> list[str]:
    """Contracts and price memos of the vendor of this purchase that Patram could not read: a price in them would be missed."""
    trip = store.rows("SELECT name FROM documents WHERE way='trip' AND name LIKE 'Suppliers/%/Trips/%' AND state NOT IN ('removed','replaced','gone')")
    tops = {d["name"].split("/")[1] for d in trip if d["name"].split("/")[-2].split(" ")[0] == txn}
    return [d["name"].rpartition("/")[2] for d in store.rows("SELECT name FROM documents WHERE state='failed' AND way<>'trip' ORDER BY name") if (p := d["name"].split("/"))[0] == "Suppliers" and len(p) > 3 and p[1] in tops and p[2] in ("Contracts", "Price memos")]


@app.get("/v1/matches")
def matches(txn: str = "", record: int = 0):
    """ready: this record of the invoice check was compared with the price papers as they are now, and none waits to be read."""
    m = dict(_match)  # one picture of the last comparison: taken first, so "ready" never speaks of newer papers than "found"
    ok = {r["key"]: r for r in store.rows("SELECT * FROM accepted")}
    busy = store.rows("SELECT 1 FROM documents WHERE state IN ('waiting','reading') AND way<>'trip' LIMIT 1")
    return {"unread": unread(txn) if txn else [], "found": [{**f, "accepted": ok.get(f["key"]), **{k: f[k] and {**f[k], **(spot(f[k]["folder"]) or {})} for k in ("invoice", "other")}} for f in m["found"] if not txn or f["txn"] == txn], "ready": not busy and price_papers() == m["papers"] and m["seen"].get(txn, 0) >= max(record, 1)}


class Accept(BaseModel):
    key: str = Field(max_length=40)
    note: str = Field(min_length=3, max_length=300)


@app.post("/v1/matches/accept")
def accept(a: Accept):
    """A person looked at both papers and lets the invoice pass, with a reason."""
    if a.key not in {f["key"] for f in _match["found"]}:
        raise HTTPException(404, "no such finding")
    store.run("INSERT OR REPLACE INTO accepted VALUES (?,?,?)", (a.key, a.note.strip(), now()))
    return {"ok": True}


@app.post("/v1/documents", status_code=201)
def upload(files: list[UploadFile], way: Annotated[Literal["upload", "api", "email", "drive", "disk"], Form()] = "upload", origin: Annotated[str, Form(max_length=300)] = "", folder: Annotated[str, Form(max_length=300)] = ""):
    return take(files, way, origin, folder)


class Seen(BaseModel):
    sha: str | None = Field(None, max_length=64)
    text: str = Field("", max_length=2000, description="what is known about the paper: name, sender, words from its page")


class SeenAll(BaseModel):
    papers: list[Seen] = Field(max_length=50)


@app.post("/v1/known")
def known(x: SeenAll):
    """Papers found outside: are they in the archive already, and if not, which folder fits?"""
    out, firms = [], suppliers()
    for p in x.papers:
        d = p.sha and store.rows("SELECT * FROM documents WHERE sha=? AND state NOT IN ('removed','replaced','gone')", (p.sha,))
        out.append({"have": shown(d[0]) if d else None, "folder": archive.fitting(firms, p.text)})
    return out


@app.post("/v1/documents/samples", status_code=201)
def add_samples():
    """An invented supplier with a contract, price memos, rules and old papers, each in its folder."""
    new = sum(store.take(f.name, f.read_bytes(), "upload", "sample", f.parent.relative_to(SAMPLES).as_posix())["new"] for f in sorted(SAMPLES.rglob("*")) if f.suffix.lower() in (".pdf", ".jpg"))
    wake.set()
    return {"new": new}


@app.post("/v1/documents/trucks", status_code=201)
def add_trucks():
    """The real circulars and court rulings about trucks that were fetched before."""
    new = sum(store.take(f.name, f.read_bytes(), "upload", o, to)["new"] for home, o, to in OFFICIAL for f in sorted((home / "pdf").glob("*.pdf")))
    wake.set()
    return {"new": new}


@app.post("/v1/documents/{i}/remove")
def remove(i: int):
    store.remove(i)
    return {"ok": True}


@app.post("/v1/documents/{i}/again")
def read_again(i: int):
    store.run("UPDATE documents SET state='waiting' WHERE id=? AND state='failed'", (i,))
    wake.set()
    return {"ok": True}


# ---------------------------------------------------------------- news from outside about a truck number
class Link(BaseModel):
    url: str = Field(min_length=12, max_length=1000, pattern=r"^\S+$")


class Truck(BaseModel):
    txn: str = Field(pattern=r"^TX-\d+$")
    numbers: list[Annotated[str, Field(max_length=20)]] = Field(max_length=6)


class Looked(BaseModel):
    remark: str = Field(min_length=3, max_length=300)


@app.get("/v1/news")
def news_list(number: str = Query("", max_length=20)):
    """The reports a person gave, and the notes made from them. The court rulings that name a truck are asked too. With a number: also the pages of the archive that print it."""
    out = {"reports": watch.reports(), "rulings": news.of_rulings(), "notes": watch.notes(), "live": LIVE}
    if not number:
        return out
    if not news.NUMBER.fullmatch(news.plain(number)):
        raise HTTPException(422, "this is no truck number")
    look, pages = news.printed(number), {}
    for r in store.rows("SELECT d.id, d.name, p.page, p.text FROM pieces p JOIN documents d ON d.id=p.doc WHERE d.way<>'trip' AND d.state='ready' AND p.text LIKE ? ORDER BY d.id, p.page", (f"%{news.plain(number)[-4:]}%",)):
        if look.search(r["text"]):
            pages.setdefault((r["id"], r["page"]), r["name"])
    return {**out, "endings": news.of_endings(number), "pages": [{"id": i, "page": p, "name": n.rpartition("/")[2]} for (i, p), n in pages.items()][:10]}


@app.post("/v1/news", status_code=201)
def news_add(x: Link):
    if not LIVE:
        raise HTTPException(409, "The demo has no Patram to read a new page. The court rulings are compared here too")
    try:
        return watch.add(patram_text(), x.url, now())
    except news.NewsError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/v1/news/{i}/remove")
def news_remove(i: int):
    """Notes that were made already stay with their trips."""
    watch.run("DELETE FROM reports WHERE id=?", (i,))
    return {"ok": True}


@app.post("/v1/news/compare")
def news_compare(x: Truck):
    def ask(prompt: str, n: int) -> str:
        try:
            return patram_text()(prompt, n)
        except NotInDemo:
            return ""  # then the sentences of the program are the note
    return watch.compare(ask, x.txn, x.numbers, now())


@app.get("/v1/news/notes")
def news_notes(txn: str = ""):
    return watch.notes(txn)


@app.post("/v1/news/notes/{i}/looked")
def news_looked(i: int, x: Looked):
    if not watch.looked(i, x.remark.strip(), now()):
        raise HTTPException(409, "somebody has looked at this note already")
    return {"ok": True}


@app.post("/v1/places", status_code=201)
def connect(p: Place):
    try:
        i = store.connect(p.address, p.minutes)
    except DocumentError as exc:
        raise HTTPException(422, str(exc)) from exc
    return look_now(i)


@app.post("/v1/places/{i}/check")
def look_now(i: int):
    s = store.rows("SELECT * FROM sources WHERE id=?", (i,))
    if not s:
        raise HTTPException(404, "no such place")
    said = store.look(s[0])
    wake.set()
    return {"said": said}


@app.post("/v1/places/{i}/remove")
def disconnect(i: int):
    store.run("DELETE FROM sources WHERE id=?", (i,))
    return {"ok": True}

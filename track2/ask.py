"""Ask a library a question in English or Hindi and get an answer with its page. The system is the one of the application.

  python track2/ask.py "What is the fee for an income certificate now?"                      # the sample library of 29 circulars
  python track2/ask.py --folder D:/circulars "Who pays half of the fee?" "Until when?"       # your own PDFs, scans and photos
  python track2/ask.py --folder D:/circulars                                                 # asks for questions until you press Enter

New pages and new questions need a key (PATRAM_API_KEY, or the file suite/data/keys/PATRAM_API_KEY). Every page is read once and kept in track2/own/.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from run_track2 import DATA, SYSTEMS, load  # noqa: E402
from t2.library import Library  # noqa: E402
from t2.model import Cache, NotCached, Patram  # noqa: E402

SYSTEM = next(v for k, v in SYSTEMS.items() if k.startswith("K."))
PICTURES = (".jpg", ".jpeg", ".png")


def take(folder: Path) -> Path:
    """Copy the documents of a folder to track2/own/, so that nothing is written into the folder itself. Large photos are made smaller."""
    from PIL import Image, ImageOps

    files = [f for f in sorted(folder.iterdir()) if f.suffix.lower() in (".pdf", *PICTURES)]
    if not files:
        sys.exit(f"No PDF, JPG or PNG in {folder}")
    own = HERE / "own" / hashlib.sha256("|".join(f"{f.name} {f.stat().st_size} {f.stat().st_mtime_ns}" for f in files).encode()).hexdigest()[:12]
    (own / "pdf").mkdir(parents=True, exist_ok=True)
    stems = [f.stem for f in files]
    for f in files:
        name = f.stem if stems.count(f.stem) == 1 else f"{f.stem}_{f.suffix[1:]}"
        if f.suffix.lower() == ".pdf":
            shutil.copyfile(f, own / "pdf" / f"{name}.pdf")
        else:
            img = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
            img.thumbnail((2600, 2600))
            img.save(own / "pdf" / f"{name}.jpg", quality=90)
    return own


def answerer(folder: Path | None, online: bool):
    from t2.second import SecondAnswerer, SecondShelfAnswerer
    from t2.shelf import Shelf, pages_of

    saved = [Cache(DATA / n).rows for n in ("cache.jsonl", "cache_tables.jsonl", "cache_hindi.jsonl", "cache_careful.jsonl")]
    if folder is None:
        cache = Cache(HERE / "own" / "samples.jsonl")
        cache.rows = {k: v for s in (*saved, cache.rows) for k, v in s.items()}
        lib = Library(load("test")[0], DATA / "pages", Patram(cache, online=online, per_minute=90), cache, online=online)
        return lib, SecondAnswerer(lib, **SYSTEM)
    own = take(folder)
    cache = Cache(own / "cache.jsonl")
    docs = pages_of(own)
    lib = Shelf(docs, own / "pages", Patram(cache, online=online, per_minute=90), cache, online=online)
    print(f"Reading {len(lib.pages)} pages of {len(docs)} documents (only the first time) ...", file=sys.stderr)
    from concurrent.futures import ThreadPoolExecutor

    def one(p: str) -> None:
        for how in ("md+el", "html", "json"):
            lib.read(how, p)
        lib.labels(p, "translation")
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, lib.pages))
    return lib, SecondShelfAnswerer(lib, **{**SYSTEM, "find": {**SYSTEM["find"], "extra": ("translation",)}})


def tell(lib, r: dict) -> str:
    if r["answer"] is None:
        out = f"Not found in the library. ({r.get('why') or 'no page gives the answer'})"
        return out + (f"\n  please read this rule yourself: \"{r['doubt']}\"" if r.get("doubt") else "")
    out = [r["answer"]]
    for p in dict.fromkeys(r["cited"]):
        d = lib.doc_of[p]
        c = lib.cards[d]
        out.append(f"  source: {c['title'] or d}{', No. ' + str(c['document_number']) if c['document_number'] else ''}, page {lib.docs[d]['pages'].index(p) + 1}  [{lib.path(p)}]")
    return "\n".join([*out, f"  text: {r['evidence']}"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question", nargs="*")
    ap.add_argument("--folder", type=Path, help="a folder with your own PDF, JPG or PNG files")
    ap.add_argument("--from-cache", action="store_true", help="only what was read and asked before; no key needed")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.folder and not a.folder.is_dir():
        sys.exit(f"{a.folder} is not a folder")
    try:
        lib, ask = answerer(a.folder, not a.from_cache)
        for text in a.question or iter(lambda: input("Question: ").strip(), ""):
            r = ask(dict(id="ask", question=text, lang="hi" if re.search("[\u0900-\u097f]", text) else "en"))
            print(f"{text}\n  {tell(lib, r)}\n" if len(a.question) != 1 else tell(lib, r))
    except NotCached:
        sys.exit("This was not read or asked before; run without --from-cache (needs a key).")


if __name__ == "__main__":
    main()

"""The archive: one plain folder on disk. Track 1 files every paper in it, Track 2 finds it again (suite/documents.py, suite/matching.py).

  archive/
    Suppliers/Konkan Supplies 27ZZZFX4208G6ZD/
      Trips/2026-12/TX-000001 SYN_26-27_2938/     the papers as they came in, and _g2b_trucks_1.json with what Track 1 read and decided
      Contracts/  Price memos/  ...               put here by a person, by the page Archive, or by another program
    General/  Old archive/  ...                   any other folder; the names are free

The folder is the only thing the two sides share: no module calls the other, and the archive can be read without this program.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

NOTE = "_g2b_"
GSTIN = re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][0-9A-Z]Z[0-9A-Z]")
UNKNOWN = "Supplier not known"


def part(name: str, most: int = 80) -> str:
    """One name of a folder or file that every system accepts, and that cannot lead out of the archive."""
    s = re.sub(r"[^\w\u0900-\u097F .()&-]+", "_", str(name), flags=re.UNICODE).strip(" ._")[:most].strip(" ._")
    return "file " + s if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)", s.split(".")[0]) else s


def inside(folder: str) -> str:
    """'Suppliers/Konkan/Contracts' -> the same, made safe; '' is the archive itself."""
    return "/".join(p for x in re.split(r"[/\\]", folder or "") if (p := part(x)))


def company(name: str | None) -> str:
    return part(re.sub(r"\((synthetic|sample)[^)]*\)", "", name or "", flags=re.I))


SORTS = (("Contracts", r"contract|agreement|अनुबंध"), ("Price memos", r"price|rate|tariff|memo\b|मूल्य|दर\b|भाड़ा"), ("Old papers", r"invoice|bill\b|receipt|बिल"))


def fitting(suppliers: list[str], text: str) -> str:
    """A folder for a paper that came from outside: that of the supplier whose GSTIN or name stands in the text, and the sort of paper. A person can change it."""
    flat = lambda t: re.sub(r"[\W_]+", "", t).lower()  # noqa: E731
    text_flat, sort = flat(text), next((name for name, words in SORTS if re.search(words, text.replace("_", " "), re.I)), "Other papers")
    for s in sorted(suppliers, key=len, reverse=True):
        firm = s.split("/")[-1]
        gstin = GSTIN.search(firm)
        name = flat(GSTIN.sub("", firm))
        if gstin and gstin[0].lower() in text_flat or len(name) > 5 and name in text_flat:
            return f"{s}/{sort}"
    return f"General/{sort}"


def supplier_folder(root: Path, gstin: str | None, name: str | None) -> Path:
    """Suppliers are told apart by their GSTIN. The name is added as soon as it is known."""
    top = root / "Suppliers"
    if not gstin:
        return top / UNKNOWN
    have = next((p for p in sorted(top.glob(f"*{gstin}")) if p.is_dir()), None) if top.is_dir() else None
    want = top / f"{company(name)} {gstin}".strip()
    if have is None:
        return want
    if have.name == gstin and want.name != gstin:
        try:
            have.rename(want)
            return want
        except OSError:  # a file in it is open now
            pass
    return have


def write(path: Path, data: bytes) -> None:
    if not path.exists() or path.read_bytes() != data:
        new = path.with_name(path.name + ".part")
        new.write_bytes(data)
        os.replace(new, path)


def file_away(root: Path, txn: str, module: str, record: int, *, originals: list[Path], papers: list[str], values: dict[str, dict], supplier: dict, invoice: str | None, day: str, more: dict) -> Path:
    """Put the papers of one record into the folder of its trip and write down what is known about them. May be called again at any time.
    papers: what each page is. An invoice that is page 1 of truck papers filed before is not stored twice; only its values are added."""
    old = next((p for p in root.glob(f"Suppliers/*/Trips/*/{txn}*") if p.is_dir() and re.fullmatch(re.escape(txn) + r"( .*)?", p.name)), None)
    sup = supplier_folder(root, supplier.get("gstin"), supplier.get("name"))
    if old and UNKNOWN not in old.parts and not supplier.get("gstin"):
        sup = old.parents[2]
    place = sup / "Trips" / day[:7] / " ".join(x for x in (txn, part(invoice or "", 40)) if x)
    if old and not old.exists():  # its supplier folder has just got its name
        old = next((p for p in root.glob(f"Suppliers/*/Trips/*/{txn}*") if p.is_dir()), None)
    if old and old != place:
        if invoice is None or place.exists():
            place = old
        else:
            place.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.move(str(old), str(place))
            except OSError:
                place = old
    place.mkdir(parents=True, exist_ok=True)
    trucks = [p for m in {"invoices": ("trucks",), "books": ("trucks", "invoices")}.get(module, ()) for p in place.glob(f"{NOTE}{m}_*.json")]  # the same paper is there already
    files: dict[str, list[str]] = {}
    if not trucks:
        again = "" if not any(place.glob(f"{NOTE}{module}_*.json")) or (place / f"{NOTE}{module}_{record}.json").exists() else f" (record {record})"
        if len(originals) == len(papers):
            for k, (src, what) in enumerate(zip(originals, papers), 1):
                name = f"{k} {what}{again}{src.suffix}" if len(papers) > 1 else f"{what}{again}{src.suffix}"
                files[name] = [what]
                write(place / name, src.read_bytes())
        else:
            for k, src in enumerate(originals, 1):
                name = f"Papers{again}{f' part {k}' if len(originals) > 1 else ''}{src.suffix}"
                files[name] = papers if len(originals) == 1 else []
                write(place / name, src.read_bytes())
    about = {"module": module, "record": record, "txn": txn, "files": files, "supplier": supplier, "invoice": invoice, "day": day, "values": values, **more}
    write(place / f"{NOTE}{module}_{record}.json", json.dumps(about, ensure_ascii=False, indent=1, default=str).encode())
    return place


def notes(root: Path) -> list[dict]:
    """Everything Track 1 wrote down, with the folder it stands in."""
    out = []
    for p in sorted(root.glob(f"Suppliers/*/Trips/*/*/{NOTE}*.json")):
        try:
            out.append({**json.loads(p.read_text(encoding="utf-8")), "folder": p.parent.relative_to(root).as_posix()})
        except (OSError, ValueError):
            continue  # being written now
    return out

"""Check your own GST invoices: every value gets ACCEPT, REVIEW or ABSTAIN, every page APPROVE, FLAG or REVIEW. The steps are the ones of the application.

  python track3/check.py invoice.jpg                      # one page: every value with its status
  python track3/check.py --folder D:/invoices             # all PDF, JPG and PNG files of a folder; also writes a table (CSV)

Reading needs a key (PATRAM_API_KEY, or the file suite/data/keys/PATRAM_API_KEY) or your own server (--base-url http://localhost:8000/v1).
Nothing is written into your folder; answers are kept in track3/own/, so that a page is read only once.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import review  # noqa: E402
import run_trust  # noqa: E402

HOSTED = "https://api-fnvaqy8u.bharatgen.com/v1"
OWN = HERE / "own"


def pages(files: list[Path]) -> list[tuple[str, Path]]:
    """(name, picture) of every page; photos are turned upright and made smaller, a PDF becomes one picture a page."""
    from PIL import Image, ImageOps

    out = []
    for f in files:
        key = hashlib.sha256(f.read_bytes()).hexdigest()[:16]
        if f.suffix.lower() == ".pdf":
            import pypdfium2
            doc = pypdfium2.PdfDocument(str(f))
            pics = [(f"{f.name} p{i}" if len(doc) > 1 else f.name, f"{key}_{i}", lambda i=i: doc[i - 1].render(scale=150 / 72).to_pil()) for i in range(1, len(doc) + 1)]
        else:
            pics = [(f.name, key, lambda f=f: ImageOps.exif_transpose(Image.open(f)))]
        for name, k, make in pics:
            to = OWN / f"{k}.jpg"
            if not to.exists():
                img = make().convert("RGB")
                img.thumbnail((2200, 2200))
                img.save(to, quality=92)
            out.append((name, to))
    return out


def check(page: Path, generate, day: date) -> dict:
    """{"decision", "why", "fields": {name: {"value", "status", "why"}}}"""
    saved_file = page.with_suffix(".json")
    saved = json.loads(saved_file.read_text(encoding="utf-8")) if saved_file.exists() else {}
    with tempfile.TemporaryDirectory() as tmp:
        def ask(k: str, prompt: str, zoom=False) -> str:
            key = hashlib.sha256(f"{k}|{zoom}|{prompt}".encode()).hexdigest()[:24]
            if key not in saved:
                part = Path(tmp) / "part.png"
                if zoom:
                    review.header_image(page, part, *((zoom, 3.0) if isinstance(zoom, tuple) else ()))
                saved[key] = generate(str(part if zoom else page), prompt, next((n for s, n in run_trust.TOKENS.items() if k.startswith(s)), 1536))
            return saved[key]

        a, b = (run_trust.parse(ask(k, run_trust.ref.extract_prompt(k))) for k in ("A", "B"))
        res = review.run(a, b, ask, day)
    saved_file.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8", newline="\n")
    if res["a"] is None or res["b"] is None:
        return {"decision": "REVIEW", "why": ["The page could not be read reliably."], "fields": {}}
    report = review.final_report(res, day)
    return {"decision": report["decision"], "why": report["findings"], "fields": review.judge(res, day)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--folder", type=Path)
    ap.add_argument("--base-url", default=HOSTED)
    ap.add_argument("--today", type=date.fromisoformat, default=date.today(), help="the date the invoice date is compared with")
    ap.add_argument("--csv", type=Path, default=OWN / "result.csv")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    files = [*a.files, *(f for f in sorted(a.folder.iterdir()) if f.suffix.lower() in (".pdf", ".jpg", ".jpeg", ".png"))] if a.folder else a.files
    if not files:
        ap.error("give one or more files, or --folder")
    OWN.mkdir(exist_ok=True)
    reader = []  # made at the first question, so that saved pages need no key

    def generate(*x):
        if not reader:
            from patram_orch.reader import PatramOpenAI
            reader.append(PatramOpenAI(base_url=a.base_url, model_id="auto"))
        return reader[0]._chat(x[0], x[1], schema=False, max_tokens=x[2])

    todo = pages(files)
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda p: check(p[1], generate, a.today), todo))
    with open(a.csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["page", "decision", "value", "read as", "status", "why"])
        for (name, _), r in zip(todo, got):
            w.writerows([name, r["decision"], n, f["value"], f["status"], f["why"]] for n, f in r["fields"].items())
    for (name, _), r in zip(todo, got):
        n = len(r["fields"])
        ok = sum(f["status"] == "ACCEPT" for f in r["fields"].values())
        print(f"\n{r['decision']:8} {name}   {ok} of {n} values accepted")
        for w in r["why"]:
            print(f"         - {w}")
        if len(todo) == 1:
            print("\n".join(f"  {f['status']:8} {k:28} {f['value']}   {f['why']}" for k, f in r["fields"].items()))
    print(f"\n{len(todo)} pages; every value is in {a.csv}")


if __name__ == "__main__":
    main()

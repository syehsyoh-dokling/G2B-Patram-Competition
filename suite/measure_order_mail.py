"""Does the inbox tell a purchase order from an invoice? Patram answers the two questions of the inbox (`mail_in.py`) about pages drawn for other tests.

  python suite/measure_order_mail.py                 # from the saved answers, no key
  python suite/measure_order_mail.py --ask FOLDER    # asks the hosted Patram for what is missing; FOLDER: pages of `measure_orders.py --draw`

40 purchase orders and contracts must go to the page POs & Contracts; 60 tax invoices and 14 circular pages must not. All pages except the circulars are invented.
"""
from __future__ import annotations

import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "suite")]
from suite import mail_in  # noqa: E402

SAVED = ROOT / "suite" / "order_cases" / "answers_mail.jsonl"
PER_MINUTE = 60


def pages(folder: Path | None) -> list[tuple[str, str, object]]:
    """-> (name, what it is, how to get the picture)"""
    from measure_orders import cases

    out = [(c["id"], {"po": "ORDER", "contract": "CONTRACT"}[c["kind"]], (lambda c=c: (folder / f"test_{c['id']}.jpg").read_bytes())) for c in cases("test")]

    def first(pdf: Path):
        def get() -> bytes:
            import pypdfium2 as pdfium

            buf = io.BytesIO()
            with pdfium.PdfDocument(pdf) as d:
                d[0].render(scale=150 / 72).to_pil().convert("RGB").save(buf, "JPEG", quality=90)
            return buf.getvalue()

        return get

    out += [(f"layouts2_{p.stem}", "INVOICE", first(p)) for p in sorted((ROOT / "track1/dispatch/layouts2").rglob("*.pdf"))[:60]]
    out += [(f"circular_{p.stem}", "OTHER", p.read_bytes) for p in sorted((ROOT / "track2/data/pages").glob("*-1.jpg"))[:14]]
    return out


def main() -> None:
    folder = Path(sys.argv[sys.argv.index("--ask") + 1]) if "--ask" in sys.argv else None
    have = {(r["page"], r["ask"]): r["raw"] for r in map(json.loads, SAVED.read_text(encoding="utf-8").splitlines())} if SAVED.exists() else {}
    lock, turn, model = Lock(), [0.0], None
    if folder:
        from patram_orch.reader import PatramOpenAI

        model = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto")

    def ask(name: str, which: str, get) -> str:
        if (name, which) in have:
            return have[name, which]
        if model is None:
            raise SystemExit(f"no saved answer for {name}")
        path = folder / f"mail_{name}.jpg"
        if not path.exists():
            path.write_bytes(get())
        with lock:
            at = max(time.time(), turn[0])
            turn[0] = at + 60 / PER_MINUTE
        time.sleep(max(0.0, at - time.time()))
        raw = model._chat(str(path), mail_in.QUESTION if which == "kind" else mail_in.ORDER_QUESTION, False, max_tokens=12)
        with lock, open(SAVED, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"page": name, "ask": which, "raw": raw}) + "\n")
        return raw

    def one(x) -> tuple:
        name, truth, get = x
        first = mail_in.kind_of(ask(name, "kind", get))
        second = mail_in.order_of(ask(name, "order", get)) if first in ("INVOICE", "OTHER", None) else None
        return name, truth, first, second

    with ThreadPoolExecutor(12) as pool:
        got = list(pool.map(one, pages(folder)))
    orders, rest = [g for g in got if g[1] in mail_in.ORDERS], [g for g in got if g[1] not in mail_in.ORDERS]
    print(f"{sum(bool(g[3]) for g in orders)} of {len(orders)} orders and contracts found; {sum(g[3] == g[1] for g in orders)} with the right one of the two names")
    print(f"without the second question {sum(g[2] == 'INVOICE' for g in orders)} of them would have gone to the invoice check")
    for what in ("INVOICE", "OTHER"):
        mine = [g for g in rest if g[1] == what]
        print(f"{sum(bool(g[3]) for g in mine)} of {len(mine)} pages of the kind {what} taken for an order")
    for g in got:
        if (g[3] != g[1]) if g[1] in mail_in.ORDERS else g[3]:
            print("  ", *g)


if __name__ == "__main__":
    main()

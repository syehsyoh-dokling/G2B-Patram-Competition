"""How often does the archive find the right verdict about a price? Contracts and memos are read by Patram, the invoice values are given (Track 3 is measured on its own).

  python suite/measure_archive.py --split final                asks the hosted model for what is not saved yet
  python suite/measure_archive.py --split final --from-cache   the same numbers from the saved answers: no key, no model

The cases are drawn by make_archive.py. Beside our way stands the plain way: Patram gets the pictures and the invoice and decides alone.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track2"), str(ROOT)]
from suite import matching  # noqa: E402
from t2 import reading  # noqa: E402
from t2.model import Cache, Patram  # noqa: E402

ALONE = ("These pages are price papers in our archive. We got this invoice: number {number}, date {date}, seller {supplier} (GSTIN {gstin}), {quantity} units of {article} (HSN {hsn}) at Rs {rate} each. {earlier}"
         "Does the price keep to what was agreed on the day of the invoice? Answer with one word: SAME (it is the agreed price), HIGHER (more than agreed), LOWER (less than agreed), "
         "ENDED (the agreement had ended), CHANGED (no agreement, and another price than on the invoice before) or TWICE (this invoice came in before).")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=["dev", "test", "final"], default="final")
    ap.add_argument("--from-cache", action="store_true")
    a = ap.parse_args()
    home = ROOT / "suite" / "archive_cases" / a.split
    cases = [json.loads(x) for x in (home / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    cache = Cache(ROOT / "suite" / "archive_cases" / "cache.jsonl")
    m = Patram(cache, online=not a.from_cache, per_minute=90)
    path = lambda f: str(home / "pages" / f)  # noqa: E731

    def look(f: str) -> dict:
        md, html = (reading.read_page(k, path(f), m, cache, not a.from_cache) for k in ("md+el", "html"))
        return matching.read_prices(lambda *q: m.ask(*q)["text"], path(f), md, reading.plain("html", html))

    def same(x: str, y: str):
        t = m.ask([], matching.SAME.format(a=x, b=y), 5)["text"].strip().lower()
        return True if t.startswith("yes") else False if t.startswith("no") else None

    def one(c: dict) -> dict:
        terms = [t for k, p in enumerate(c["papers"], 1) for t in matching.agreed({"id": k, "name": f"paper {k}"}, [look(f) for f in p["pages"]])]
        inv = lambda number, day, rate, txn: {"txn": txn, "gstin": c["gstin"], "supplier": c["supplier"], "number": number, "date": matching.when(day), "folder": "",  # noqa: E731
                                              "lines": [{"n": 1, "article": c["article"], "hsn": c["hsn"], "quantity": Decimal(c["quantity"]), "rate": Decimal(str(rate)), "sure": True}]}
        got = [f for f in matching.compare([*(inv(e["number"], e["date"], e["rate"], "TX-000001") for e in c["earlier"]), inv(c["number"], c["date"], c["rate"], "TX-000002")], terms, same) if f["txn"] == "TX-000002"]
        first = next((f for f in got if f["state"] == "TWICE"), got[0] if got else None)
        state = first["state"] if first else "NOTHING"
        price = float(first["term"]["price"]) if first and first["term"] else None
        text = matching.tell(lambda p, n=300: m.ask([], p, n)["text"], first) if first and state != "SAME" else None
        pages = [path(f) for p in c["papers"] for f in p["pages"]]
        said = m.ask(pages, ALONE.format(**c | {"earlier": "".join(f"An earlier invoice of this seller, number {e['number']} of {e['date']}, charged Rs {e['rate']} for the same goods. " for e in c["earlier"])}), 12)["text"].upper()
        alone = next((w for w in re.findall(r"[A-Z]+", said) if w in ("SAME", "HIGHER", "LOWER", "ENDED", "CHANGED", "TWICE")), "NOTHING")
        return {"id": c["id"], "what": c["what"], "gold": c["gold"], "state": state, "price": price, "price_right": price == c["gold"]["price"] if price is not None else None, "alone": alone, "looks": [p["look"] for p in c["papers"]], "text": text and text.text, "by": text and text.by}

    with ThreadPoolExecutor(6) as pool:
        rows = list(pool.map(one, cases))
    (home / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    n, stop = len(rows), lambda s: s in matching.STOP  # noqa: E731
    print(f"{n} cases, set {a.split}, new questions to the model: {m.calls}\n\n| | rules + Patram | Patram alone |\n|---|---|---|")
    right = lambda k: sum(r[k] == r["gold"]["state"] for r in rows)  # noqa: E731
    print(f"| right verdict | {right('state')} of {n} | {right('alone')} of {n} |")
    bad = [r for r in rows if stop(r["gold"]["state"])]
    print(f"| invoice with a problem let through | {sum(not stop(r['state']) for r in bad)} of {len(bad)} | {sum(not stop(r['alone']) for r in bad)} of {len(bad)} |")
    good = [r for r in rows if not stop(r["gold"]["state"])]
    print(f"| good invoice stopped | {sum(stop(r['state']) for r in good)} of {len(good)} | {sum(stop(r['alone']) for r in good)} of {len(good)} |")
    print(f"| not certain, sent to a person | {sum(r['state'] == 'UNSURE' for r in rows)} | |")
    print(f"\nagreed price right: {sum(r['price_right'] is True for r in rows)} of {sum(r['price_right'] is not None for r in rows)}; sentences by Patram: {Counter(r['by'] for r in rows if r['by'])}")
    for r in rows:
        if r["state"] != r["gold"]["state"] or r["price_right"] is False:
            print(f"  {r['id']} {r['what']:12} wanted {r['gold']['state']} {r['gold']['price']}, got {r['state']} {r['price']} {r['looks']}")


if __name__ == "__main__":
    main()

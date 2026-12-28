"""How often does Patram name the right kind of page? The inbox needs this to sort what suppliers send.

  python suite/measure_kinds.py            # score the saved answers, no key
  python suite/measure_kinds.py --go dev   # ask the hosted Patram for the pages without an answer (dev or test)

dev was used to try the question; test was asked once after it.
"""
import argparse
import json
import os
import random
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import mail_in, placement  # noqa: E402

SAVED = ROOT / "suite" / "kinds.jsonl"
FROM = {"INVOICE": ["track3/fresh4/pages/*.jpg", "track1/dispatch/final/pages/*_invoice.jpg"], "EWAY": ["track1/dispatch/final/pages/*_eway_bill.jpg"], "LORRY": ["track1/dispatch/final/pages/*_lorry_receipt.jpg"],
        "TRUCK": ["suite/flow/final/pages/*_truck.jpg"], "OTHER": ["track2/data/pages/*.jpg", "suite/passbooks/*.jpg"]}


def pages(which: str) -> list[tuple[str, str]]:
    out = []
    for kind, globs in FROM.items():
        for g in globs:
            files = sorted(str(p.relative_to(ROOT)).replace("\\", "/") for p in ROOT.glob(g))
            random.Random(26).shuffle(files)
            n, share = (4, 0) if which == "dev" else (24 // len(globs), 4)
            out += [(f, kind) for f in files[share:share + n]]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", choices=["dev", "test"])
    a = ap.parse_args()
    saved = {r["page"]: r["answer"] for r in map(json.loads, SAVED.read_text(encoding="utf-8").splitlines())} if SAVED.exists() else {}
    if a.go:
        os.environ["PATRAM_BASE_URL"] = placement.HOSTED
        from suite.common import patram

        ask, todo = patram(), [p for p, _ in pages(a.go) if p not in saved]

        def one(x):
            time.sleep(x[0] % 8 * 0.3)
            return x[1], ask(ROOT / x[1], mail_in.QUESTION, 12)

        with ThreadPoolExecutor(8) as pool, open(SAVED, "a", encoding="utf-8", newline="\n") as fh:
            for p, text in pool.map(one, enumerate(todo)):
                saved[p] = text
                fh.write(json.dumps({"page": p, "answer": text}, ensure_ascii=False) + "\n")
    for which in ("dev", "test"):
        rows = [(p, k, mail_in.kind_of(saved[p])) for p, k in pages(which) if p in saved]
        print(which, f"{sum(k == g for _, k, g in rows)} of {len(rows)} right;", dict(Counter(k for _, k, g in rows if k == g)))
        for p, k, g in rows:
            if k != g:
                print("  wrong:", p, k, "->", g, repr(saved[p]))


if __name__ == "__main__":
    main()

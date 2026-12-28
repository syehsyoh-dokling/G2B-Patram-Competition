"""Asks every address of a running G2B once, and shows those that do not work.

  python suite/run.py --no-login --port 8600 --data FOLDER      # in another window; use a copy of your data
  python suite/endpoints.py --port 8600

GET: with the numbers that the lists show, up to three of each. POST: with an empty body; a working address answers that something is missing. The few that need
no body act (close, remove, put aside), so use a copy of your data.
Wrong is only: no answer, an error of the program (5xx), or an address that the page does not know.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

UI = Path(__file__).resolve().parent / "modules" / "ui.py"
MODULES = ("trucks", "invoices", "library", "transactions", "payments", "inbox", "camera", "passes", "ledger", "freight", "billing", "orders")
SKIP = re.compile(r"/api/(logout|demo|setup|arrive|company)$|v1/(use|samples|sample|sample-order|documents/samples|documents/trucks|known|news/compare|brief)$|/check$|/api/model(/test)?$")  # these need no body and would do something


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8600)
    a = ap.parse_args()
    c = httpx.Client(base_url=f"http://127.0.0.1:{a.port}", timeout=60, headers={"x-suite": "1", "x-bills": "1"})
    todo = [(m.upper(), p) for m, p in re.findall(r'@app\.(get|post)\("(/[^"]*)"', UI.read_text(encoding="utf-8"))]
    for m in MODULES:
        for p, ways in c.get(f"/api/{m}/openapi.json").raise_for_status().json()["paths"].items():
            if p.startswith("/v1/"):
                todo += [(w.upper(), f"/api/{m}{p}") for w in ways]
    trips = [t["txn_id"] for t in c.get("/api/transactions/v1/transactions").json()][:3] or ["TX-000001"]

    def numbers(path: str) -> list[str]:
        """The path with real numbers: of the list one level above, else 1 to 3."""
        if "{" not in path:
            return [path]
        above = path.split("/{")[0]
        r = c.get(above) if above.count("/") > 2 else None
        x = r.json() if r is not None and r.status_code == 200 and "json" in r.headers.get("content-type", "") else []
        x = next((v for v in x.values() if isinstance(v, list)), []) if isinstance(x, dict) else x
        ids = [str(y["id"]) for y in x if isinstance(y, dict) and "id" in y][:3] or ["1", "2", "3"]
        fill = {"txn": trips, "txn_id": trips, "k": ["1"], "place": ["1"], "what": ["frame", "plate"], "name": ["purchase_order.pdf", "truck_1.pdf"], "case": ["T01"], "page": ["1"], "track": ["track1"], "key": ["balance", "trial"], "page_id": ["1"]}
        out = [path]
        for n in re.findall(r"\{(\w+)(?::\w+)?\}", path):
            out = [re.sub(r"\{" + n + r"(:\w+)?\}", v, q) for q in out for v in fill.get(n, ids)]
        return out[:6]

    def one(job: tuple) -> tuple:
        way, path = job
        try:
            r = c.get(path) if way == "GET" else c.post(path, json={})
            return way, path, r.status_code, r.text[:160] if r.status_code >= 500 or r.status_code in (404, 405) else ""
        except httpx.HTTPError as exc:
            return way, path, 0, type(exc).__name__

    jobs = [(w, q) for w, p in todo if "{path" not in p and not (w == "POST" and SKIP.search(p)) for q in numbers(p)]
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(one, jobs))
    bad = [g for g in got if g[2] == 0 or g[2] >= 500 or g[2] == 405 or g[2] == 404 and re.search(r'"Not Found"|no such module', g[3])]
    print(f"{len(todo)} addresses, {len(got)} calls:", ", ".join(f"{n} x {s}" for s, n in sorted(Counter(g[2] for g in got).items())))
    for g in bad:
        print("  NOT WORKING", *g)
    print(f"{len(bad)} not working; left out because they would write without a body: {sum(1 for w, p in todo if w == 'POST' and SKIP.search(p))}")
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()

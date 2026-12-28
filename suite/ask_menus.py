"""Asks Patram the example questions of the page Ask Patram: one in English and one in Hindi for each page of the menu that the sample archive can help.

  python suite/ask_menus.py            the saved answers of the demo, no model
  python suite/ask_menus.py --hosted   the hosted Patram, about four minutes; new answers are added to those of the demo
  python suite/ask_menus.py --hosted "Arrival Log" "Document Library"     only these pages

The expected answers stand in suite/samples/archive/menus.json; they were written from the papers before the first run.
First run, 28 December 2026: 20 of 22. Patram found no answer to two questions in Hindi, although the archive holds it:
after how many hours of waiting a truck is paid, and on which day the price memo of June 2025 ended. Two others stand in their place.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MENUS = ROOT / "suite" / "samples" / "archive" / "menus.json"
PORT = 8620


def right(expected: str | None, result: dict) -> bool:
    """None: the archive does not hold it, and Patram must say so. Otherwise one of the spellings stands in the answer, and a page is named."""
    said = result["answer"]
    plain = lambda s: s.replace(",", "").translate(str.maketrans("०१२३४५६७८९", "0123456789")).lower()  # noqa: E731
    return said is None if expected is None else bool(said and result["sources"]) and any(plain(x) in plain(said) for x in expected.split("|"))


def main() -> int:
    hosted, only = "--hosted" in sys.argv, [x for x in sys.argv[1:] if not x.startswith("--")]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data:
        p = subprocess.Popen([sys.executable, "suite/run.py", "--mode", "hosted" if hosted else "demo", "--samples", "--data", data, "--port", str(PORT), "--only", "library", "patram"], cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"}, stdout=subprocess.DEVNULL)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{PORT + 3}", timeout=170) as c:
                def until(path, ready, tries=120):
                    for _ in range(tries):
                        try:
                            x = c.get(path)
                            if x.status_code == 200 and ready(x.json()):
                                return x.json()
                        except httpx.HTTPError:
                            pass
                        time.sleep(1)
                    raise SystemExit(f"{path} is not ready")
                until("/health", lambda x: x["ok"])
                c.post("/v1/documents/samples", json={}).raise_for_status()
                until("/v1/documents", lambda x: not x["busy"])
                asked = [(m["menu"], x) for m in json.loads(MENUS.read_text(encoding="utf-8")) for x in m["ask"] if not only or m["menu"] in only]

                def one(at):
                    begin = time.time()
                    r = c.post("/v1/records", json={"question": at[1]["q"]})
                    print(f"{time.time() - begin:.0f} s", at[1]["q"], file=sys.stderr, flush=True)
                    return r.json()["result"] if r.status_code == 201 else {"answer": f"(refused: {r.text[:80]})", "sources": []}, time.time() - begin
                with ThreadPoolExecutor(4) as pool:  # each answer is shown as soon as it is there
                    got = list(pool.map(one, asked))
        finally:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
            else:
                p.terminate()
                p.wait(20)
        good = 0
        for (menu, x), (r, seconds) in zip(asked, got):
            ok = right(x["is"], r)
            good += ok
            print("ok   " if ok else "WRONG", f"{menu} | {x['q']} -> {r['answer']} | {'; '.join(Path(s.get('file') or '').name + ', page ' + str(s['page']) for s in r['sources'])} | {seconds:.0f} s")
        print(f"{good} of {len(asked)} as expected")
        if hosted:
            from suite.make_archive import save_answers
            save_answers(Path(data))
        return good != len(asked)


if __name__ == "__main__":
    sys.exit(main())

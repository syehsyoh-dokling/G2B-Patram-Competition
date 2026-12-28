"""Save Patram's answers for the demo: the example questions on the sample bills, and the messages about sample bills on hold.

  python track4/make_demo_texts.py     # about 60 calls to the hosted Patram; only the synthetic sample bills are used

Writes demo/texts.jsonl (answers) and demo/orders.json (question -> order, so an example also works on another set of bills).
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from fastapi.testclient import TestClient  # noqa: E402

import app as track4  # noqa: E402
import ask_books  # noqa: E402
import readers  # noqa: E402
from engines.patram import Text  # noqa: E402

QUESTIONS = ["How much input tax credit is on hold in total?", "Which supplier did we buy the most from?", "How many bills are above 20,000 rupees?",
             "What is the average bill total?", "What did we sell last month?", "कुल कितना इनपुट टैक्स क्रेडिट रुका हुआ है?", "सबसे बड़ा बिल किस सप्लायर का है?"]
H = {"x-bills": "1"}


def main() -> None:
    ask, orders = Text(track4.DEMO / "texts.jsonl", base_url=readers.HOSTED, per_minute=20), {}
    real = ask_books.answer

    def keep(f, question, bills):
        r = real(f, question, bills)
        orders[question] = r["orders"][-1]["order"] if r["orders"] else {"op": None}
        return r

    ask_books.answer = keep
    for day in (track4.DEMO_DAY, date(2026, 12, 18)):  # the day of this app and of the joined application (suite/)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            with TestClient(track4.create_app(Path(folder), readers.Saved(track4.DEMO / "answers.jsonl"), today=lambda d=day: d, ask=ask)) as c:
                n = len(c.post("/api/demo", headers=H).json()["ids"])
                while sum(b["state"] not in ("queued", "reading") for b in c.get("/api/state").json()["bills"]) < n:
                    time.sleep(0.2)
                held = [b["id"] for b in c.get("/api/state").json()["bills"] if b.get("itc") == "blocked" and not b["doubt"]]
                for i in held:
                    r = c.post(f"/api/bills/{i}/note", headers=H).json()
                    print(day, i, r.get("to"), r.get("by"), "|", r.get("text"), "\n   facts:", r.get("facts"), flush=True)
                for step in ("as read", "with the bills on hold"):
                    for q in QUESTIONS:
                        r = c.post("/api/ask", headers=H, json={"question": q}).json()
                        print(day, step, "|", q, "->", r.get("by"), r.get("text"), flush=True)
                    for i in held:
                        c.post(f"/api/bills/{i}/done", headers=H)
    (track4.DEMO / "orders.json").write_text(json.dumps(orders, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

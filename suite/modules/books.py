"""Module "books" (Track 4): the purchase register of track4/, unchanged, with its own page, API and database."""
from __future__ import annotations

import os
import sys

from typing import Annotated
from urllib.parse import urlparse

from fastapi import Body, HTTPException

from suite import archive
from suite.common import NotInDemo, ROOT, data_folder, guard, patram, patram_text, today

sys.path.insert(0, str(ROOT / "track4"))
import app as track4  # noqa: E402
import readers  # noqa: E402

FOLDER = data_folder("books")
MODE = os.environ.get("SUITE_MODE", "demo")


class Reader:
    """Saved answers for the sample bills first; every other page goes to Patram."""

    def __init__(self):
        self.saved, self.live = readers.Saved(track4.DEMO / "answers.jsonl"), None

    def page(self, path):
        if self.live is None:
            self.live = readers.Live(patram(), data_folder("books") / "answers.jsonl")
        ask_live = self.live.page(path)
        img = readers.digest(path)
        ask_saved = self.saved.of(img) if img in self.saved.pages else None

        def ask(k, prompt, box=None):
            if ask_saved:
                try:
                    return ask_saved(k, prompt, box)
                except readers.NoSavedAnswer:
                    pass
            try:
                return ask_live(k, prompt, box)
            except NotInDemo as exc:
                raise readers.NoSavedAnswer(k) from exc

        ask.sec = {}
        return ask


app = guard(track4.create_app(data_folder("books"), Reader(), MODE, urlparse(os.environ.get("PATRAM_UPSTREAM", "")).hostname or "", workers=1, today=today,
                              ask=None if MODE == "demo" else patram_text(), locked=True))


@app.post("/v1/bills/{i}/archive")
def to_archive(i: int, txn: Annotated[str, Body(embed=True, pattern=r"^TX-\d+$")]):
    """File the photo of a bill under the ID of its transaction, in the folder of its supplier, with what is known about it."""
    b = app.state.store.bill(i)
    if not b or b["state"] not in ("review", "done", "failed"):
        raise HTTPException(409, "there is no result yet")
    v = {n: f["value"] for n, f in (b["fields"] or {}).items()}
    sure = {n for n, f in (b["fields"] or {}).items() if f["status"] not in ("check", "unread")}
    gstin = v.get("supplier_gstin") if "supplier_gstin" in sure else None
    place = archive.file_away(data_folder("archive"), txn, "books", i, originals=[FOLDER / "images" / b["file"]], papers=["Supplier bill"], values={"Supplier bill": v}, supplier={"gstin": gstin, "name": v.get("supplier_name") if gstin else None},
                              invoice=v.get("invoice_number") if "invoice_number" in sure else None, day=(v.get("invoice_date") if "invoice_date" in sure else None) or b["created"][:10], more={"state": b["state"]})
    return {"folder": place.relative_to(data_folder("archive")).as_posix()}


@app.get("/health")
def health():
    return {"module": "books", "ok": True}

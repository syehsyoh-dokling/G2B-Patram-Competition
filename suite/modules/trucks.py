"""Module "trucks" (Track 1): tax invoice + e-way bill + lorry receipt -> GO, HOLD or PERSON.

The truck stands at the buyer's gate. The papers are checked as in the workflow for the Patram Playground, track1/dispatch/workflow6.json (the submitted workflow7.json adds a look at a fourth page): the same 12 questions
and the same rules (track1/dispatch/any_layout.py). A value that the looks leave open, or that would stop the truck, is asked for again by itself (track1/dispatch/third.py);
suite/arrival.py adds the day of arrival. Then the repair engine (Z3) finds the cheapest repair of the papers, and Patram writes the
note for the gate.

The papers may also be checked before the truck drives (arrived = "ahead"): then the question is the one of the workflow itself, "may the truck leave?".
When the gate has seen the truck, POST /v1/records/{i}/arrival judges the same values again with its number plate and its day. Nothing is read twice.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from suite import arrival, payable, rulings, truck_status
from suite import plate as gate
from suite.common import AHEAD, MAX_BYTES, ROOT, NotInDemo, most, paper_module, patram, patram_text, to_pages

sys.path.insert(0, str(ROOT / "track1" / "dispatch"))
import any_layout  # noqa: E402
import explain  # noqa: E402
import playground  # noqa: E402
import repair  # noqa: E402
import run_cases as engine  # noqa: E402
import third  # noqa: E402
from engines.say import say  # noqa: E402

BLOCKS = any_layout.TWO  # two readings of every value: this is what the page shows and a person corrects
PAPERS = {"1": "Tax invoice", "2": "E-way bill", "3": "Lorry receipt"}
_generate = None


def note(values: dict, checks: dict, arrived: date | None) -> dict:
    try:
        if arrived is None:
            said, facts, fixes = explain.note(patram_text(), values, checks)
            return {"text": said.text, "by": said.by, "facts": facts, "repairs": len(fixes)}
        said, facts, fixes = arrival.note(patram_text(), values, checks, arrived)
        return {"text": said.text, "by": said.by, "facts": facts, "repairs": fixes}
    except NotInDemo:  # the decision and the repair do not need the model
        facts, _, fixes, ended = (*explain.facts(values, checks), False) if arrived is None else arrival.facts(values, checks, arrived)
        return {"text": " ".join(facts), "by": "engine", "facts": facts, "repairs": len(fixes) + ended}


def judge(values: dict, plate: dict | None, arrived: date | None, asked=(), by: str = "patram", more=()) -> dict:
    """The rules, the day of arrival and the number plate decide; then the note. Everything needed to judge again is kept in the result.
    more: the pages behind the three papers, [{"page": 4, "kind": "SLIP"}]"""
    checks = any_layout.behind(any_layout.checks(values), more)
    if arrived is not None:
        checks = arrival.check(values, checks, arrived, plate)
    fields = [{"key": f"{b['id']}.{f['key']}", "paper": PAPERS[b["pages"]["list"]], "field": f["key"], "value": values[f"{b['id']}.{f['key']}"], "again": f"{b['id']}.{f['key']}" in asked,
               "doubt": values[f"{b['id']}.{f['key']}"] != values[f"{third.PAIR[b['id']]}.{f['key']}"] or values[f"{b['id']}.{f['key']}"] is None}
              for b in BLOCKS[:3] for f in b["fields"] if f["key"] != "document_title"]
    if plate:
        fields.append({"key": "plate", "paper": "Truck", "field": "number_plate", "value": plate["value"], "again": len(plate["looks"]) > 2, "doubt": plate["state"] != "sure"})
    return {"outcome": checks["outcome"], "why": checks["failed"] or checks["flagged"], "failed": checks["failed"], "flagged": checks["flagged"], "fields": fields,
            "note": note(values, checks, arrived), "read": values, "plate": plate, "by": by, "more": list(more)}


def work(pages: list, arrived: date | None, more=()) -> dict:
    """pages: the three papers, and as a fourth picture the truck itself if there is one. more: pages behind the papers; Patram says what each is."""
    global _generate
    _generate = _generate or patram()
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(6) as pool:
        truck = pool.submit(gate.read, _generate, Path(pages[3]), Path(folder)) if len(pages) > 3 else None
        kinds = pool.map(lambda p: any_layout.which(_generate(p, any_layout.WHICH, 12)), more)
        raw = pool.map(lambda b: _generate(pages[int(b["pages"]["list"]) - 1], playground.question(b), 500), any_layout.BLOCKS)
        looks = any_layout.look_values({b["id"]: text for b, text in zip(any_layout.BLOCKS, raw)})

        def look(paper: str, key: str, n: int) -> str:
            page = Path(pages[int(paper[1]) - 1])
            return _generate(page if n == 1 else third.larger(page, Path(folder) / page.name), any_layout.ask_for(paper, key, n), any_layout.room(key))

        values, _, asked = any_layout.decide(looks, look)
        return judge(values, truck.result() if truck else None, arrived, asked, more=[{"page": k, "kind": kind} for k, kind in enumerate(kinds, 4)])


def kept(result: dict) -> dict:
    """The values of a saved result, as the rules want them."""
    if "read" not in result:
        raise ValueError("this record is from an older version; send the papers again")
    kinds = {f"{b['id']}.{f['key']}": f["kind"] for b in BLOCKS for f in b["fields"]}
    return {k: engine.clean(v, kinds[k]) for k, v in result["read"].items()}


def revise(result: dict, given: dict, arrived: date | None) -> tuple[dict, list]:
    """The person's values replace both looks, and nothing on the papers counts as hidden any more. A wrong paper stays wrong, and an empty value stays open."""
    kinds = {f"{b['id']}.{f['key']}": f["kind"] for b in BLOCKS for f in b["fields"]}
    values, plate, changed = kept(result), result["plate"], []
    shown = [f["key"] for f in result["fields"]]
    if set(given) != set(shown):
        raise ValueError("send every value of the papers")
    for k in shown:
        text = (given[k] or "").strip()
        if k == "plate":
            old, new = plate["value"], gate.value(text)
            if text and not third.PLATE.fullmatch(new or ""):
                raise ValueError("this is not a whole vehicle number")
            plate = {**plate, "state": "sure" if new else "doubt", "value": new, "by": "person"}
        else:
            old, new = values[k], engine.clean(text, kinds[k])
            if text and new is None:
                raise ValueError(f"{k.split('.')[1].replace('_', ' ')}: this value cannot be used")
            values[k] = values[f"{third.PAIR[k[:2]]}{k[2:]}"] = new
        if old != new:
            changed.append({"field": k, "from": old, "to": new})
    for s in third.PAIR.values():
        values[f"{s}.altered"] = False
    return judge(values, plate, arrived, by="person", more=result.get("more") or ()), changed


def about(r: dict) -> dict:
    """For the archive: what each page is, and its values if both looks agree."""
    x, papers = r["result"] or {}, [*PAPERS.values(), "Truck"][:r["pages"]]
    values: dict[str, dict] = {}
    for f in x.get("fields", []):
        if f["value"] is not None:
            values.setdefault(f["paper"], {})[f["field"]] = f["value"]
    sure = {f["key"]: f["value"] for f in x.get("fields", []) if "key" in f and not f.get("doubt", r["outcome"] != "GO")}  # records of older versions do not name the doubt
    return {"papers": papers, "values": values, "supplier": {"gstin": sure.get("e1.seller_gstin"), "name": None}, "invoice": sure.get("e1.invoice_number"), "day": str(sure.get("e1.invoice_date") or r["created"])[:10],
            "more": {"outcome": r["decision"] or r["outcome"] or "NOT READ", "why": x.get("why", []), "note": (x.get("note") or {}).get("text", ""), "arrived": r["arrived"], "decided": r["note"]}}


def used(i: int, got: dict) -> dict:
    """One e-way bill is for one trip. If these papers let a truck through before, a person has to look: the rules on the papers alone cannot see it."""
    flat = lambda x: re.sub(r"[^A-Z0-9]", "", str(x or "").upper())  # noqa: E731

    def numbers(result: dict) -> tuple[str, str, str]:
        v = explain.trusted(kept(result))
        return flat(v["e2.bill_number"]), flat(v["e1.invoice_number"]), flat(v.get("e1.seller_gstin"))

    bill, invoice, seller = numbers(got)
    for r in db.rows("SELECT id, created, decided, result FROM records WHERE id<>? AND state='ready' AND COALESCE(decision, outcome)='GO' ORDER BY id", (i,)) if bill or invoice and seller else []:
        if "read" not in r["result"]:
            continue
        b, n, s = numbers(r["result"])
        if bill and b == bill or invoice and seller and (n, s) == (invoice, seller):
            what = f"e-way bill {bill}" if bill and b == bill else f"invoice {got['read']['e1.invoice_number']} of this supplier"
            text = f"These papers were used before: {what} let a truck through already (check {r['id']}, {payable.day(date.fromisoformat((r['decided'] or r['created'])[:10]))})."
            if text in got["why"]:
                return got
            old = got["note"]
            note = {"text": text + " Ask why they came again, before the truck goes on.", "by": "engine", "facts": [text], "repairs": 0} if got["outcome"] == "GO" else {**old, "text": f"{old['text']} {text}", "facts": [*old["facts"], text]}
            return {**got, "outcome": "PERSON" if got["outcome"] == "GO" else got["outcome"], "why": [*got["why"], text], "flagged": [*got["flagged"], text], "note": note}
    return got


app = paper_module("trucks", "Truck papers at the receiving gate", work, {"GO": "goods may be received", "HOLD": "truck must wait"}, pages_needed=3, workers=3, pages_most=4, arrival=True, revise=revise, about=about, beside=used)
db = app.state.records


# ---------------------------------------------------------------- the truck of these papers has come
@app.post("/v1/records/{i}/arrival")
def arrive(i: int, picture: UploadFile, plate: Annotated[str, Form()], at: Annotated[str, Form()]):
    """The gate saw the truck. plate: what suite/plate.py read on its picture; at: day and time. The same values are judged again, now with both.
    A decision of a person stays, unless the arrival brought a new fault."""
    r = db.one(i)
    if r["state"] != "ready" or r["arrived"] != AHEAD:
        raise HTTPException(409, "these papers do not wait for a truck")
    try:
        when, number = datetime.fromisoformat(at), json.loads(plate)
        if not {"state", "value", "looks"} <= set(number):
            raise ValueError
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, "the time or the number plate is not right") from exc
    page = to_pages([("the truck", picture.file.read(MAX_BYTES + 1))])
    old = r["result"]
    got = used(i, judge(kept(old), number, when.date(), [f["key"] for f in old["fields"] if f["again"]], old["by"], old.get("more") or ()))
    new = [x for x in got["why"] if x not in old["why"]]
    stays = r["decision"] and not new
    got |= {"seconds": old.get("seconds"), "edits": old.get("edits"), "at": when.isoformat(timespec="seconds"),
            "before": {"outcome": old["outcome"], "why": old["why"], "note": old["note"], "decision": r["decision"], "decided": r["decided"], "remark": r["note"]}}
    db.page(i, 4).write_bytes(page[0])
    if not db.run("UPDATE records SET outcome=?, result=?, arrived=?, pages=4, decision=?, note=?, decided=? WHERE id=? AND arrived=? AND result=? AND decision IS ?",
                  (got["outcome"], json.dumps(got, ensure_ascii=False, default=str), when.date().isoformat(), *((r["decision"], r["note"], r["decided"]) if stays else (None, None, None)), i, AHEAD,
                   json.dumps(old, ensure_ascii=False, default=str), r["decision"])).rowcount:
        raise HTTPException(409, "somebody else changed this record; try again")
    return db.one(i)


@app.get("/v1/records/{i}/public")
def public(i: int):
    """What an official circular and court rulings say about a mistake like this one, and where a person can look the numbers up. It decides nothing."""
    r = db.one(i)
    if r["state"] != "ready":
        raise HTTPException(409, "these papers are not read yet")
    return rulings.for_truck(r["result"])


@app.get("/v1/gate")
def gate_list(limit: int = 300, record: int | None = None):
    """In short, for the go-ahead and for the log of arrivals: which truck, which papers, and what was decided."""
    out = []
    for r in db.rows("SELECT * FROM records WHERE state='ready' AND (? IS NULL OR id=?) ORDER BY id DESC LIMIT ?", (record, record, most(limit))):
        x = r["result"]
        if "read" not in x:  # a record of an older version must not stop the list for all others
            continue
        v, day = kept(x), lambda d: d.isoformat()[:10] if d else None
        sure = explain.trusted(v)
        numbers = {n for k in ("e2", "e3", "e5", "e6") if isinstance(n := third.plate(v.get(f"{k}.vehicle_number")), str) and third.PLATE.fullmatch(n)}
        out.append({"id": r["id"], "ahead": r["arrived"] == AHEAD, "early": r["arrived"] == AHEAD or bool(x.get("before")), "arrived": None if r["arrived"] == AHEAD else x.get("at") or r["arrived"],
                    "outcome": r["decision"] or r["outcome"], "person": bool(r["decision"]), "why": x["why"], "note": x["note"]["text"], "vehicles": sorted(numbers),
                    "vehicle": sure["e2.vehicle_number"], "seller": sure.get("e1.seller_gstin"), "invoice": sure["e1.invoice_number"], "bill": sure["e2.bill_number"], "made": day(sure["e2.generated_date"]), "until": day(sure["e2.valid_until"]),
                    "packages": sure["e1.packages"], "before": (x.get("before") or {}).get("decision") or (x.get("before") or {}).get("outcome")})
    return out


# ---------------------------------------------------------------- the report about the arrivals
class Facts(BaseModel):
    facts: list[str] = Field(min_length=1, max_length=14)
    must: list[str] = Field([], max_length=8)
    about: Literal["arrivals", "truck"] = "arrivals"


TASKS = {"arrivals": "Write a short report for the manager of the warehouse, in full sentences: how many trucks came, how many were in order, and each truck that was not, with its number and the reason.",
         "truck": "Somebody asks how things stand with this one truck. Answer in full sentences, from these facts only. Do not guess where the truck is, and add no conclusion."}


@app.post("/v1/report")
def report(f: Facts):
    """The log is counted by the program; Patram puts it into words, and every number is checked."""
    try:
        said = say(patram_text(), TASKS[f.about], f.facts, f.must, most_words=130, forbid=truck_status.not_said(f.facts) if f.about == "truck" else ())
        return {"text": said.text, "by": said.by}
    except Exception as exc:  # the demo, or Patram did not answer: the facts of the program stand for themselves
        if not isinstance(exc, NotInDemo):
            print("report failed:", type(exc).__name__, flush=True)
        return {"text": " ".join(f.facts), "by": "engine"}

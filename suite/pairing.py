"""The waiting room: papers may come before the truck, the truck before the papers, or both at once. They wait for each other and are joined by the vehicle number.

  Patram   copies the vehicle number from the e-way bill and the lorry receipt (the same two questions as at the gate, so nothing is asked twice)
  rules    one truck and one set of papers with the same number -> together; more than one possibility, or a doubtful number -> a person chooses

Being joined decides nothing about the goods: the gate still compares everything. The day of arrival is the day on which the camera saw the truck.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta

from suite.common import ROOT

sys.path.insert(0, str(ROOT / "track1" / "dispatch"))
import run_cases as engine  # noqa: E402
import realform  # noqa: E402
import third  # noqa: E402

BLOCKS = {b["id"]: b for b in json.loads((ROOT / "track1" / "dispatch" / "workflow.json").read_text(encoding="utf-8"))["blocks"] if b["type"] == "extract"}
EARLY = timedelta(hours=12)  # a truck that came longer ago than this before the papers belongs to another trip
LONG = timedelta(days=30)    # and papers do not wait longer than this


def read(ask, bill, receipt) -> dict:
    """ask(page, prompt, max_tokens) -> text. -> {"vehicles": whole numbers on the papers, "sure": both looks agree on both papers, "until": last day of the e-way bill}"""
    looks = {k: engine.parse(ask(page, engine.prompt(BLOCKS[k]), 500)) for k, page in (("e2", bill), ("e5", bill), ("e3", receipt), ("e6", receipt))}
    number = {k: third.plate(realform.one("vehicle_number", engine.clean(v.get("vehicle_number"), "code"))) for k, v in looks.items()}
    whole = [n for n in number.values() if isinstance(n, str) and third.PLATE.fullmatch(n)]
    days = {str(engine.clean(looks[k].get("valid_until"), "date") or "")[:10] for k in ("e2", "e5")}
    until = days.pop() if len(days) == 1 else ""
    return {"vehicles": sorted(set(whole)), "sure": len(whole) == 4 and number["e2"] == number["e5"] and number["e3"] == number["e6"], "until": until or None}


def almost(a: str, b: str) -> bool:
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1


def room(items: list[dict], seen: list[dict], now: datetime, minutes: int = 30, days: int = 7) -> dict:
    """items: of the inbox; seen: pictures of the gate camera. Who is here, who waits, who is late, and where a person has to choose."""
    when = datetime.fromisoformat
    papers = [x for x in items if x["state"] == "ready" and x["module"] == "trucks" and len(x.get("order") or range(x["pages"])) == 3]
    trucks = [s for s in seen if s["state"] == "truck"]
    sure = lambda s: s["plate"] and s["plate"]["state"] == "sure"  # noqa: E731

    def fits(p: dict, s: dict) -> bool:
        return when(p["received"]) - EARLY <= when(s["at"]) <= when(p["received"]) + LONG

    could = {p["id"]: [s for s in trucks if sure(s) and s["plate"]["value"] in (p["vehicles"] or []) and fits(p, s)] for p in papers}
    out = {"papers": [], "trucks": []}
    for p in papers:
        mine = could[p["id"]]
        near = [s["id"] for s in trucks if sure(s) and not s["txn"] and s not in mine and fits(p, s) and any(almost(s["plate"]["value"], v) for v in p["vehicles"] or [])]
        alone = len(mine) == 1 and not mine[0]["txn"] and sum(mine[0] in c for c in could.values()) == 1
        if p["vehicles"] is None:
            state = "reading"
        elif mine:
            state = "here" if alone else "choose"
        elif (p["until"] and now.date().isoformat() > p["until"]) or (not p["until"] and now - when(p["received"]) > timedelta(days=days)):
            state = "late"
        else:
            state = "waiting"
        out["papers"].append({"id": p["id"], "name": p["name"] or p["sender"], "known": p["known"], "received": p["received"], "vehicles": p["vehicles"] or [], "until": p["until"],
                              "state": state, "trucks": [{"id": s["id"], "at": s["at"], "txn": s["txn"]} for s in mine], "near": near, "alone": alone and bool(p["sure"])})
    for s in trucks:
        if s["txn"]:
            continue
        mine = [p["id"] for p in papers if s in could[p["id"]]]
        waits = now - when(s["at"])
        state = ("here" if any(p["id"] in mine and p["state"] == "here" for p in out["papers"]) else "choose") if mine else "late" if waits > timedelta(minutes=minutes) else "waiting"
        out["trucks"].append({"id": s["id"], "plate": s["plate"]["value"] if sure(s) else None, "source": s["source"], "at": s["at"], "minutes": max(0, int(waits.total_seconds() // 60)),
                              "state": state, "papers": mine, "near": [p["id"] for p in out["papers"] if s["id"] in p["near"]]})
    return out

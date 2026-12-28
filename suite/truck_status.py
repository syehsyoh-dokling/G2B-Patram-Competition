"""Where is this truck? The answer comes from the records of G2B; for a truck without any record it says so, and names the public places where a person can look.

  question -> a truck number and a word about its state -> purchases, gate pictures, rulings and reports with this number -> plain facts -> Patram writes them as one answer

G2B knows a truck from its papers and from the gate camera. It does not follow a truck on the road, and nothing is sent outside: the searches of the web are links
that a person opens.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import quote

from suite.pairing import almost

NUMBER = re.compile(r"(?<![A-Z0-9/-])([A-Z]{2})[ -]?(\d{1,2})[ -]?([A-Z]{1,3})[ -]?(\d{4})(?![A-Z0-9/-])", re.I)
STATE = re.compile(r"\b(status|where|track|history|known|know|arriv\w*|come|came|enter\w*|left|stopped|stop|held|hold|waiting|late|paid|news|report\w*|been here)\b|कहाँ|कहां|स्थिति|स्टेटस|इतिहास|पहुँच|पहुंच|आया|रोका|भुगतान|खबर|ख़बर", re.I)
STAND = {"you": "a person has to look at it", "next": "it is ready for the next step", "running": "it is being worked on", "held": "it is on hold", "transport": "the goods are paid, the transport is not", "done": "it is finished"}


def plain(number: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(number or "").upper())


def asked(question: str) -> str | None:
    """The truck number, if the question is about the state of one truck; None sends the question to the archive."""
    found = {plain(m[0]): m[0] for m in NUMBER.finditer(question)}
    if len(found) != 1:
        return None
    number, printed = next(iter(found.items()))
    rest = re.sub(r"\b(truck|lorry|vehicle|number|no)\b|ट्रक|गाड़ी|[\W_]+", " ", question.replace(printed, " "), flags=re.I).strip()
    return number if not rest or STATE.search(question) else None


STATES = ("on hold", "stopped", "rejected", "in order", "ready for", "finished", "paid", "safe", "stolen", "fake", "suspicious", "therefore")


def not_said(facts: list[str]) -> tuple:
    """Words about the state of a truck that the facts do not hold: an answer with one of them is refused."""
    known = " ".join(facts).lower()
    return tuple((rf"\b{w}\b", f"'{w}' is not in the facts") for w in STATES if w not in known)


def day(d: str) -> str:
    x = datetime.fromisoformat(d) if len(d) > 10 else date.fromisoformat(d)
    return f"{x.day} {x:%B %Y}" + (f" at {x:%H:%M}" if len(d) > 10 else "")


def on(row: dict) -> list[str]:
    """Every truck number that was read on the papers of a purchase, also the one that does not agree with the others."""
    return [plain(x) for x in dict.fromkeys((*row["vehicle"].split(" or "), *row.get("numbers", ()))) if x]


def look(number: str, purchases: list[dict], gate: list[dict], rulings: list[dict] | None, reports: list[dict], endings: list[dict] = (), pages: list[dict] = ()) -> dict:
    """purchases: rows of suite/report.py; gate: rows of the arrival log; rulings and reports: public texts with their truck numbers, None if they could not be asked;
    endings: rulings that print only the last four digits; pages: other pages of the archive that print the number"""
    mine = sorted((r for r in purchases if number in on(r)), key=lambda r: (r["started"], r["txn"]), reverse=True)
    seen = sorted((g for g in gate if g["plate"] and plain(g["plate"]) == number), key=lambda g: g["at"], reverse=True)
    public = [{"title": x["title"], "site": x["site"], "date": x.get("date"), "url": x["url"], "text": x.get("said") or x.get("sentence") or ""} for x in (*(rulings or ()), *reports) if x["number"] == number]
    near = sorted({plain(x) for r in purchases for x in on(r) if almost(x, number)} | {plain(g["plate"]) for g in gate if g["plate"] and almost(plain(g["plate"]), number)})
    facts = []
    if mine:
        r = mine[0]
        facts.append(f"Truck {number} stands on the papers of {len(mine)} purchase{'s' * (len(mine) != 1)} in G2B.")
        facts.append(f"The newest is {r['txn']}" + (f", tax invoice {r['invoice']}" if r["invoice"] else "") + f"; entered in G2B on {day(r['started'])}. {STAND[r['state']].capitalize()}.")
        if len(on(r)) > 1:
            facts.append(f"Different truck numbers were read on its papers: {' and '.join(on(r))}.")
        if (r["trucks"] or {}).get("text"):
            facts.append(f"Gate: {r['trucks']['text'].rstrip('.')}.")
    if seen:
        facts.append(f"The gate camera saw truck {number} last on {day(seen[0]['at'][:16])}. Result: {seen[0]['result']}.")
    elif mine:
        facts.append("The gate camera has no picture of it" + (f"; the papers give {day(mine[0]['arrived'])} as its arrival." if re.match(r"\d{4}-", mine[0]["arrived"]) else "."))
    if not mine and not seen:
        facts.append(f"Truck {number} has no history in G2B: no paper names it, and the gate camera has not seen it.")
    if public:
        facts.append(f"{len(public)} public text{'s' * (len(public) != 1)} in G2B name{'s' * (len(public) == 1)} this number. That alone says nothing about the truck of today.")
    if pages:
        where = [f"{p['name']}, page {p['page']}" for p in pages[:3]]
        facts.append(f"The number is also printed in the archive: {'; '.join(where)}.")
    if endings and not mine:
        facts.append(f"A court ruling prints only the last four digits {number[-4:]}; it may be about this truck or another one.")
    if rulings is None:
        facts.append("The rulings and reports could not be asked just now.")
    elif not (public or pages or endings or mine or seen):
        facts.append("The number was not found in the documents, rulings and reports that G2B has read.")
    if near and not mine:
        facts.append(f"A number that differs in one character is known: {', '.join(near[:3])}.")
    spaced = " ".join(NUMBER.fullmatch(number).groups())
    q = quote(f'"{spaced}" OR "{number}"')
    must = [number, *(["camera"] if seen else []), *(on(mine[0])[:3] if mine and len(on(mine[0])) > 1 else []), *([] if mine or seen else ["no history"])]  # what the answer may not leave out
    return {"number": number, "known": bool(mine or seen), "facts": facts, "must": list(dict.fromkeys(must)), "public": public + [{k: x[k] for k in ("title", "site", "date", "url")} | {"text": x["said"]} for x in endings], "pages": list(pages), "gate": [{"at": g["at"][:16], "result": g["result"], "source": g["source"]} for g in seen[:10]],
            "purchases": [{k: r[k] for k in ("txn", "started", "vendor", "gstin", "invoice", "state", "amount", "paid", "freight")} | {"stand": STAND[r["state"]]} for r in mine[:10]],
            "links": [{"what": "Owner, permit and insurance (VAHAN)", "url": "https://vahan.parivahan.gov.in/nrservices/"}, {"what": "E-way bill", "url": "https://ewaybillgst.gov.in"},
                      {"what": "News with this number", "url": f"https://news.google.com/search?q={q}&hl=en-IN&gl=IN"}, {"what": "Court rulings with this number", "url": f"https://indiankanoon.org/search/?formInput={quote(chr(34) + spaced + chr(34))}"}]}

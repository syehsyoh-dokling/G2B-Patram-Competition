"""Module "passes": the go-ahead. The papers of a truck agree -> everybody who has to know gets a mail: truck owner, driver, gate, purchase desk.

  rules    a mail leaves only for papers that were passed (GO), once, before the truck has come, and not after the last day of the e-way bill
  Patram   words the mail; every number in it is checked by the program, and the exact values stand below the text
  rules    if the papers are no longer passed later, the same people are told that the go-ahead is withdrawn

The same mail account also carries a purchase order to its vendor (POST /v1/letters, from the UI server only, after a person said so).

The people and the mail account are kept under Settings. In the demo, and without a mail account, every mail stays in the outbox and nothing is sent.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
import threading
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Literal

from fastapi import FastAPI, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from engines.say import say
from suite import mail_out
from suite.common import MAX_BYTES, NotInDemo, data_folder, guard, masked, now, patram_text, today

ROLES = {"owner": "Truck owner", "driver": "Truck driver", "guard": "Gate guard", "purchase": "Purchase desk", "other": "Other"}
TASK = ("Write the text of a short email to the truck driver, the truck owner, the gate guard and the purchase desk: this truck has the go-ahead. Name the vehicle, the tax invoice and the last valid "
        "day of the e-way bill. Full sentences, no greeting, no signature, no subject line.")
WRONG = ((r"\bhold\b|(must|may|can) ?not (leave|drive|go|depart)|\bnot (valid|allowed)\b", "it contradicts the go-ahead"), (r"\b(dear|regards|subject:)", "it has a greeting or a signature"))
DEMO = os.environ.get("SUITE_MODE", "demo") == "demo"
lock, wake, stop = threading.RLock(), threading.Event(), threading.Event()
db = sqlite3.connect(data_folder("passes") / "passes.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS people (id INTEGER PRIMARY KEY, role TEXT, name TEXT, email TEXT, vehicle TEXT);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS passes (txn TEXT PRIMARY KEY, record INTEGER, facts TEXT, outcome TEXT, arrived TEXT, told TEXT, text TEXT, written TEXT, said TEXT, created TEXT, changed TEXT);
CREATE TABLE IF NOT EXISTS mails (id INTEGER PRIMARY KEY, txn TEXT, kind TEXT, role TEXT, name TEXT, email TEXT, subject TEXT, body TEXT, state TEXT, why TEXT, at TEXT, batch TEXT);
UPDATE mails SET state='failed', why='The program was closed while this mail was being sent. Look into the sent mails before you send it again' WHERE state='sending';
""")
if "file" not in {r["name"] for r in db.execute("PRAGMA table_info(mails)")}:  # since a mail may carry a purchase order
    db.execute("ALTER TABLE mails ADD COLUMN file TEXT")
if DEMO or os.environ.get("SUITE_SAMPLES"):
    if not db.execute("SELECT 1 FROM settings WHERE name='sample'").fetchone():  # once: a person may remove them. Addresses under .example belong to nobody
        db.executemany("INSERT INTO people (role, name, email, vehicle) VALUES (?,?,?,'')", [("owner", "Sahyadri Roadlines", "fleet@sahyadri-roadlines.example"), ("driver", "Driver on duty", "driver@sahyadri-roadlines.example"),
                                                                                       ("guard", "Gate 1", "gate@tapti-wholesale.example"), ("purchase", "Purchase desk", "purchase@tapti-wholesale.example")])
        db.execute("INSERT INTO settings VALUES ('sample','added')")
db.commit()


class Person(BaseModel):
    role: Literal["owner", "driver", "guard", "purchase", "other"]
    name: str = Field(min_length=1, max_length=80, pattern=r"^[^\r\n]*$")
    email: str = Field(max_length=200, pattern=r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")
    vehicle: str = Field("", max_length=20, description="only for this truck; empty = for every truck")


class Account(BaseModel):
    on: bool = True
    provider: Literal["gmail", "zoho", "yahoo", "cloudflare", "ses", "other"] = "gmail"
    host: str = Field("", max_length=200, pattern=r"^[A-Za-z0-9.-]*$")
    port: int = Field(587, ge=1, le=65535)
    address: str = Field("", max_length=200, pattern=r"^([^@\s,;<>]+@[^@\s,;<>]+)?$")
    user: str = Field("", max_length=200, pattern=r"^[^\s]*$", description="user name at the mail server; empty = the address")
    name: str = Field("G2B", max_length=80, pattern=r"^[^\r\n]*$")
    secret: str = Field("", max_length=500, description="app password; written, never shown. Empty = keep the one that is saved")


class Pass(BaseModel):
    txn: str = Field(pattern=r"^TX-\d+$")
    record: int
    outcome: Literal["GO", "HOLD", "PERSON"]
    arrived: str | None = None
    company: str = Field("", max_length=80)
    vehicle: str | None = None
    invoice: str | None = None
    bill: str | None = None
    until: str | None = None
    packages: float | None = None


def run(sql: str, args=()) -> sqlite3.Cursor:
    with lock, db:
        return db.execute(sql, args)


def rows(sql: str, args=()) -> list[dict]:
    with lock:
        return [dict(r) for r in db.execute(sql, args)]


def account() -> dict:
    r = rows("SELECT value FROM settings WHERE name='account'")
    return {**Account().model_dump(), **(json.loads(r[0]["value"]) if r else {})}


def number(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def day(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.day} {x:%B %Y}"


# ---------------------------------------------------------------- what the mail says
def sentences(p: dict) -> tuple[list[str], list[str]]:
    f = json.loads(p["facts"])
    out = [f"Decision: go-ahead. The three papers of this truck agree, and it may drive{' to ' + f['company'] if f.get('company') else ''}.", f"Vehicle: {f['vehicle']}.", f"Tax invoice: {f['invoice']}."]
    if f.get("until"):
        out.append(f"The e-way bill is valid until {day(f['until'])}.")
    return [*out, "At the gate the number plate is compared with these papers."], [f["vehicle"], f["invoice"], *([day(f["until"])] if f.get("until") else [])]


def values(p: dict) -> str:
    f = json.loads(p["facts"])
    lines = [("Trip", p["txn"]), ("Vehicle", f["vehicle"]), ("Tax invoice", f["invoice"]), ("E-way bill", f.get("bill")), ("Valid until", day(f["until"]) if f.get("until") else None),
             ("Packages", f"{f['packages']:g}" if f.get("packages") is not None else None), ("Deliver to", f.get("company"))]
    return "\n".join(f"{k + ':':14}{v}" for k, v in lines if v)


def compose(p: dict) -> tuple[str, str]:
    facts, must = sentences(p)
    try:
        said = say(patram_text(), TASK, facts, must, forbid=WRONG, most_words=80, fallback=" ".join(facts[0:1]).removeprefix("Decision: go-ahead. ") + " " + " ".join(facts[1:]))
        return said.text, said.by
    except NotInDemo:
        return " ".join(facts).removeprefix("Decision: go-ahead. "), "engine"


def people_for(vehicle: str) -> list[dict]:
    got, seen = [], set()
    for x in rows("SELECT * FROM people ORDER BY id"):
        if (not x["vehicle"] or x["vehicle"] == number(vehicle)) and x["email"].lower() not in seen:
            seen.add(x["email"].lower())
            got.append(x)
    return got


def post(p: dict, kind: str, people: list[dict], text: str) -> int:
    f = json.loads(p["facts"])
    what, batch = {"go": "Go-ahead", "withdrawn": "WITHDRAWN: go-ahead"}[kind], secrets.token_hex(6)
    for x in people:
        run("INSERT INTO mails (txn, kind, role, name, email, subject, body, state, at, batch) VALUES (?,?,?,?,?,?,?,'queued',?,?)",
            (p["txn"], kind, x["role"], x["name"], x["email"], f"{what} for truck {f['vehicle']} ({p['txn']})", f"To: {x['name']} ({ROLES[x['role']]})\n\n{text}\n\n{values(p)}\n\nThis mail was sent by G2B by itself.\n", now(), batch))
    return len(people)


# ---------------------------------------------------------------- the rules: who is told what, and when
def tell(p: dict) -> None:
    f, told, said = json.loads(p["facts"]), p["told"], None
    if p["arrived"]:
        return
    if p["outcome"] == "GO" and told != "go":
        if not account()["on"]:
            said = "Go-ahead mails are switched off"
        elif not f.get("vehicle") or not f.get("invoice"):
            told, said = "go", "A person let these papers pass, but the vehicle or the invoice number is not certain. Tell the driver yourself"
        elif f.get("until") and today().isoformat() > f["until"]:
            told, said = "go", f"No mail: the e-way bill ended on {day(f['until'])}"
        else:
            text, by = (p["text"], p["written"]) if p["text"] and p["told"] is None else compose(p)
            people = people_for(f["vehicle"])
            with lock:
                now_ = rows("SELECT outcome, arrived, facts FROM passes WHERE txn=?", (p["txn"],))[0]
                if now_ != {k: p[k] for k in now_}:  # something changed while Patram was writing: look again
                    return
                n = post(p, "go", people, text)
                run("UPDATE passes SET text=?, written=? WHERE txn=?", (text, by, p["txn"]))
            told, said = "go", "" if n else "Nobody is on the list for this truck"
    elif p["outcome"] != "GO" and told in ("go", "changed"):
        first = {m["email"]: m for m in rows("SELECT role, name, email FROM mails WHERE txn=? AND kind='go' AND state<>'stopped'", (p["txn"],))}
        run("UPDATE mails SET state='stopped', why='The papers are no longer passed' WHERE txn=? AND kind='go' AND state='queued'", (p["txn"],))
        n = post(p, "withdrawn", list(first.values()), "The go-ahead for this truck is withdrawn. Do not drive with these papers. A new mail follows when they are in order.")
        told, said = "withdrawn", "The go-ahead was withdrawn" if n else ""
    if (told, said) != (p["told"], p["said"]) and said is not None:
        run("UPDATE passes SET told=?, said=? WHERE txn=?", (told, said, p["txn"]))


def deliver() -> None:
    queue = rows("SELECT * FROM mails WHERE state='queued' ORDER BY id LIMIT 50")
    if not queue:
        return
    a, line = account(), None
    if DEMO or not a["address"]:
        for m in queue:
            run("UPDATE mails SET state='kept', why=? WHERE id=? AND state='queued'", ("The demo sends nothing" if DEMO else "No mail account is connected", m["id"]))
        return
    try:
        line = mail_out.connect(a, a["secret"])
        for m in queue:
            if not run("UPDATE mails SET state='sending' WHERE id=? AND state='queued'", (m["id"],)).rowcount:
                continue
            try:
                mail_out.send(line, mail_out.letter(a["address"], a["name"], m["email"], m["name"], m["subject"], m["body"], (m["file"], paper(m["id"]).read_bytes()) if m["file"] else None))
                run("UPDATE mails SET state='sent', why='', at=? WHERE id=?", (now(), m["id"]))
            except mail_out.SendError as exc:
                run("UPDATE mails SET state='failed', why=? WHERE id=?", (str(exc), m["id"]))
    except mail_out.SendError as exc:
        for m in queue:
            run("UPDATE mails SET state='failed', why=? WHERE id=? AND state='queued'", (str(exc), m["id"]))
    finally:
        if line:
            mail_out.close(line)


def loop() -> None:
    while not stop.is_set():
        try:
            for p in rows("SELECT * FROM passes WHERE arrived IS NULL AND ((outcome='GO' AND told IS NOT 'go') OR (outcome<>'GO' AND told IN ('go','changed'))) ORDER BY created"):
                tell(p)
            deliver()
        except Exception as exc:  # the text of an error may hold an address
            print("passes:", type(exc).__name__, flush=True)
        wake.wait(2)
        wake.clear()


@asynccontextmanager
async def life(_):
    threading.Thread(target=loop, daemon=True).start()
    yield
    stop.set()
    wake.set()


app = guard(FastAPI(title="Go-ahead mails", lifespan=life, docs_url=None, redoc_url=None))


@app.get("/health")
def health():
    return {"module": "passes", "ok": True}


# ---------------------------------------------------------------- passes
def shown(p: dict) -> dict:
    return {**{k: p[k] for k in ("txn", "record", "outcome", "arrived", "told", "text", "written", "said", "created", "changed")}, **json.loads(p["facts"]),
            "mails": rows("SELECT id, kind, role, name, email, subject, state, why, at, batch FROM mails WHERE txn=? ORDER BY id", (p["txn"],))}


@app.get("/v1/passes")
def passes(limit: int = 200):
    return [shown(p) for p in rows("SELECT * FROM passes ORDER BY created DESC, txn DESC LIMIT ?", (max(1, min(limit, 500)),))]


@app.post("/v1/passes")
def put(x: Pass):
    """The newest state of the papers of one trip. The same state again changes nothing."""
    facts = json.dumps(x.model_dump(include={"company", "vehicle", "invoice", "bill", "until", "packages"}))
    with lock:
        old = rows("SELECT * FROM passes WHERE txn=?", (x.txn,))
        if not old:
            run("INSERT INTO passes (txn, record, facts, outcome, arrived, created, changed) VALUES (?,?,?,?,?,?,?)", (x.txn, x.record, facts, x.outcome, x.arrived, now(), now()))
        elif (old[0]["record"], old[0]["facts"], old[0]["outcome"], old[0]["arrived"]) != (x.record, facts, x.outcome, x.arrived):
            # other values after the mail went out: the first mail is wrong now, so the new one has to go out too
            again = old[0]["told"] == "go" and x.outcome == "GO" and old[0]["facts"] != facts and not x.arrived
            run("UPDATE passes SET record=?, facts=?, outcome=?, arrived=?, changed=?, told=CASE WHEN ? THEN 'changed' ELSE told END WHERE txn=?", (x.record, facts, x.outcome, x.arrived, now(), again, x.txn))
    wake.set()
    return shown(rows("SELECT * FROM passes WHERE txn=?", (x.txn,))[0])


@app.post("/v1/passes/{txn}/send")
def send_again(txn: str):
    """A person asks: mail to everybody on the list as it is now."""
    p = rows("SELECT * FROM passes WHERE txn=?", (txn,))
    if not p:
        raise HTTPException(404, "no such trip")
    p, f = p[0], json.loads(p[0]["facts"])
    if p["outcome"] != "GO" or p["arrived"] or (f.get("until") and today().isoformat() > f["until"]):
        raise HTTPException(409, "there is no go-ahead for this trip now")
    if not f.get("vehicle") or not f.get("invoice"):
        raise HTTPException(409, "the vehicle or the invoice number is not certain")
    if rows("SELECT 1 FROM mails WHERE txn=? AND state IN ('queued','sending')", (txn,)):
        raise HTTPException(409, "the mails are being sent now")
    text, by = (p["text"], p["written"]) if p["text"] else compose(p)
    if not post(p, "go", people_for(f["vehicle"]), text):
        raise HTTPException(409, "nobody is on the list for this truck")
    run("UPDATE passes SET told='go', said='', text=?, written=? WHERE txn=?", (text, by, txn))
    wake.set()
    return {"ok": True}


@app.get("/v1/mails/{i}")
def mail(i: int):
    m = rows("SELECT * FROM mails WHERE id=?", (i,))
    if not m:
        raise HTTPException(404, "no such mail")
    return m[0]


# ---------------------------------------------------------------- a purchase order for its vendor
def paper(i: int):
    return data_folder("passes") / f"mail_{i:06d}.pdf"


@app.post("/v1/letters", status_code=201)
def write(email: Annotated[str, Form(max_length=200, pattern=r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")], name: Annotated[str, Form(max_length=200, pattern=r"^[^\r\n]*$")],
          subject: Annotated[str, Form(max_length=200, pattern=r"^[^\r\n]*$")], body: Annotated[str, Form(max_length=20_000)], file: UploadFile):
    """One mail with one PDF. In the demo, and without a mail account, it stays in the outbox like every other mail."""
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or data[:5] != b"%PDF-":
        raise HTTPException(415, "the paper must be a PDF of at most 20 MB")
    with lock:
        i = run("INSERT INTO mails (txn, kind, role, name, email, subject, body, state, at, batch, file) VALUES ('','order','other',?,?,?,?,'new',?,?,?)", (name, email, subject, body, now(), secrets.token_hex(6), file.filename or "order.pdf")).lastrowid
        paper(i).write_bytes(data)
        run("UPDATE mails SET state='queued' WHERE id=?", (i,))
    wake.set()
    return mail(i)


# ---------------------------------------------------------------- settings
@app.get("/v1/people")
def people():
    return {"people": rows("SELECT * FROM people ORDER BY id"), "roles": ROLES}


@app.post("/v1/people", status_code=201)
def add(x: Person):
    v = number(x.vehicle)
    if x.vehicle.strip() and not 6 <= len(v) <= 11:
        raise HTTPException(422, "this is not a vehicle number")
    if rows("SELECT 1 FROM people WHERE LOWER(email)=? AND vehicle=?", (x.email.lower(), v)):
        raise HTTPException(409, "this address is on the list already")
    run("INSERT INTO people (role, name, email, vehicle) VALUES (?,?,?,?)", (x.role, x.name.strip(), x.email.strip(), v))
    return people()


@app.post("/v1/people/{i}")
def change(i: int, x: Person):
    v = number(x.vehicle)
    if x.vehicle.strip() and not 6 <= len(v) <= 11:
        raise HTTPException(422, "this is not a vehicle number")
    if rows("SELECT 1 FROM people WHERE LOWER(email)=? AND vehicle=? AND id<>?", (x.email.strip().lower(), v, i)):
        raise HTTPException(409, "this address is on the list already")
    if not run("UPDATE people SET role=?, name=?, email=?, vehicle=? WHERE id=?", (x.role, x.name.strip(), x.email.strip(), v, i)).rowcount:
        raise HTTPException(404, "not on the list")
    return people()


@app.post("/v1/people/{i}/remove")
def remove(i: int):
    if not run("DELETE FROM people WHERE id=?", (i,)).rowcount:
        raise HTTPException(404, "not on the list")
    return people()


@app.get("/v1/account")
def get_account():
    a = account()
    return {**{k: v for k, v in a.items() if k != "secret"}, "secret_set": bool(a["secret"]), "secret_end": masked(a["secret"]), "providers": mail_out.PROVIDERS, "demo": DEMO}


@app.post("/v1/account")
def set_account(x: Account):
    """An account that does not work is not kept. The test only logs in; no mail is sent."""
    old, new = account(), x.model_dump()
    if x.provider == "ses" and x.address and not x.user:
        raise HTTPException(422, "Amazon SES needs the user name of its SMTP credentials")
    same = (old["provider"], old["host"], old["port"], old["user"] or old["address"]) == (x.provider, x.host, x.port, x.user or x.address)
    new["secret"] = x.secret.strip() or (old["secret"] if same else "")  # a saved password never goes to another server
    if x.address and not DEMO:
        try:
            mail_out.close(mail_out.connect(new, new["secret"]))
        except mail_out.SendError as exc:
            raise HTTPException(422, str(exc)) from exc
    run("INSERT OR REPLACE INTO settings VALUES ('account',?)", (json.dumps(new),))
    return get_account()

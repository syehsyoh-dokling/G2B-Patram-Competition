"""Who may open the application: the company, its people, what each of them may see, and their sessions. Used by the UI server only.

The accounts form a tree. At its top stands the root account: it sees and does everything, and only it makes other accounts. Below it stand accounts for one or
more parts of the company (PARTS). Such an account sees the pages and the entries of its parts, and releases payments only if root allowed it.
What an address needs is written in may(): whatever is not named there is for root only.
A new person gets a code that works once, for one day, and chooses the password alone.

Passwords are kept as scrypt hashes, sessions as SHA-256 of a random cookie. A phone never gets a password: it is joined with a code that works once,
for ten minutes, and may then only do what its role allows: a phone of the transport side hands over truck papers and pictures of trucks and may ask for one truck by its number, a phone of the staff sees all trucks, a phone of the shop
hands over bills and enters sales and expenses. SUITE_LOGIN=off (run.py --no-login) switches the login off,
for scripts such as flow_test.py on this computer.
"""
from __future__ import annotations

import ipaddress
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from suite.common import data_folder, now

ON = os.environ.get("SUITE_LOGIN", "on") != "off"
HOURS = 12
SAMPLE = {"name": "Tapti Wholesale", "about": "Hardware and steel fasteners for shops and workshops", "city": "Surat, Gujarat", "gstin": "24ZZZFJ9904E4ZQ", "contact": "Receiving gate open 7 am to 8 pm"}
PARTS = {"transport": "Truck company", "goods": "Distributor and warehouse", "office": "Operations"}
VISITOR = "visitor"  # of the open demo; may release a payment there, which goes to the bank of the demo on the same computer
DEMO = "demo"  # the account of the demo has no password and exists in demo mode only

lock = threading.RLock()
db = sqlite3.connect(data_folder("ui") / "accounts.db", check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS company (id INTEGER PRIMARY KEY CHECK (id=1), name TEXT, about TEXT, city TEXT, gstin TEXT, contact TEXT);
CREATE TABLE IF NOT EXISTS people (email TEXT PRIMARY KEY, name TEXT, salt BLOB, hash BLOB, created TEXT);
CREATE TABLE IF NOT EXISTS sessions (key TEXT PRIMARY KEY, email TEXT, name TEXT, until REAL);
CREATE TABLE IF NOT EXISTS programs (id INTEGER PRIMARY KEY, name TEXT, key TEXT, created TEXT, seen TEXT);
CREATE TABLE IF NOT EXISTS phones (id INTEGER PRIMARY KEY, name TEXT, key TEXT, created TEXT, seen TEXT);
""")
if "role" not in {r["name"] for r in db.execute("PRAGMA table_info(phones)")}:  # since there are two kinds of phones
    db.execute("ALTER TABLE phones ADD COLUMN role TEXT NOT NULL DEFAULT 'transport'")
    db.commit()
if "parts" not in {r["name"] for r in db.execute("PRAGMA table_info(people)")}:  # since there is more than one kind of account; whoever was there before is root
    db.executescript("ALTER TABLE people ADD COLUMN parts TEXT NOT NULL DEFAULT '*'; ALTER TABLE people ADD COLUMN pays INTEGER NOT NULL DEFAULT 1; ALTER TABLE people ADD COLUMN code BLOB; ALTER TABLE people ADD COLUMN until REAL;"
                     "ALTER TABLE sessions ADD COLUMN parts TEXT NOT NULL DEFAULT '*';")
if "job" not in {r["name"] for r in db.execute("PRAGMA table_info(people)")}:  # since there are roles
    db.execute("ALTER TABLE people ADD COLUMN job TEXT NOT NULL DEFAULT ''")
    db.commit()
GATE_WORK = {"trucks", "truck", "transactions", "inbox", "camera", "passes", "start", "waiting", "arrive", "arrivals", "arrivals.csv"}
GATE_INBOX = re.compile(r"/api/inbox/v1/(items|manual|phone|rule|sources)(/|$)")  # not the search in the mailbox, and not the papers that others uploaded
# role -> its name, what it does, the parts it sees, whether it releases payments; opens: only these addresses; pages: only these pages of the menu; reads: changes nothing
JOBS = {
    "gate": {"name": "Gate guard", "does": "Papers and trucks at the gate, no books and no payments", "parts": ["goods"], "pays": False, "opens": GATE_WORK, "pages": ["inbox", "gate", "passes", "arrivals", "camera"]},
    "store": {"name": "Warehouse supervisor", "does": "The gate, and which orders are still open", "parts": ["goods"], "pays": False, "opens": GATE_WORK | {"orders", "po", "library"}, "pages": ["po", "inbox", "gate", "passes", "arrivals", "camera", "archive", "library"]},
    "purchase": {"name": "Purchase desk", "does": "Orders, vendors, invoices; prepares payments", "parts": ["goods"], "pays": False},
    "accounts": {"name": "Accountant", "does": "Books and running costs; prepares payments", "parts": ["goods", "office"], "pays": False},
    "finance": {"name": "Finance manager", "does": "The same, and releases payments", "parts": ["goods", "office"], "pays": True},
    "fleet": {"name": "Transport manager", "does": "The truck company: trips, bills to customers, costs", "parts": ["transport"], "pays": False},
    "audit": {"name": "Auditor", "does": "Sees all parts and changes nothing", "parts": list(PARTS), "pays": False, "reads": True},
}
missed: dict[str, list[float]] = {}


class Company(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    about: str = Field("", max_length=160)
    city: str = Field("", max_length=80)
    gstin: str = Field("", max_length=15, pattern=r"^([0-9A-Z]{15})?$")
    contact: str = Field("", max_length=120)


class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class Setup(BaseModel):
    company: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+$")
    password: str = Field(min_length=10, max_length=200)
    start: str = Field("", max_length=100, description="only on a server: the start code")


class Password(BaseModel):
    old: str = Field(max_length=200)
    new: str = Field(min_length=10, max_length=200)


def demo() -> bool:
    return os.environ.get("SUITE_MODE", "demo") == "demo"


def scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def company() -> dict | None:
    with lock:
        r = db.execute("SELECT name, about, city, gstin, contact FROM company").fetchone()
    return dict(r) if r else (SAMPLE if demo() else None)


def save_company(c: Company) -> dict:
    with lock, db:
        db.execute("INSERT OR REPLACE INTO company VALUES (1,?,?,?,?,?)", (c.name.strip(), c.about.strip(), c.city.strip(), c.gstin, c.contact.strip()))
    return company()


def empty() -> bool:
    with lock:
        return db.execute("SELECT 1 FROM people").fetchone() is None


def session(email: str, name: str, parts: str) -> str:
    key = secrets.token_urlsafe(32)
    with lock, db:
        db.execute("DELETE FROM sessions WHERE until < ?", (time.time(),))
        db.execute("INSERT INTO sessions (key, email, name, until, parts) VALUES (?,?,?,?,?)", (hashlib.sha256(key.encode()).hexdigest(), email, name, time.time() + HOURS * 3600, parts))
    return key


def who(key: str | None) -> dict | None:
    """The person of this cookie. A demo session ends when the application leaves the demo."""
    if not ON:
        return {"email": "", "name": "Local user", "root": True, "parts": list(PARTS), "pays": True}
    if not key:
        return None
    with lock:
        r = db.execute("SELECT s.email, s.name, COALESCE(p.parts, s.parts) AS parts, COALESCE(p.pays, s.parts='*' OR s.email='visitor') AS pays, COALESCE(p.job,'') AS job, p.email IS NOT NULL AS known FROM sessions s LEFT JOIN people p ON p.email=s.email WHERE s.key=? AND s.until>?",
                       (hashlib.sha256(key.encode()).hexdigest(), time.time())).fetchone()  # what a person may do is looked up each time, so a change counts at once
    if r and not r["known"] and not (r["email"] in (DEMO, VISITOR) and demo()):  # root removed this account, perhaps while it was logging in, or the demo is over
        return None
    return {"email": r["email"], "name": r["name"], "root": r["parts"] == "*", "parts": list(PARTS) if r["parts"] == "*" else r["parts"].split(","), "pays": bool(r["pays"]),
            **({"job": r["job"], "job_name": JOBS[r["job"]]["name"], "pages": JOBS[r["job"]].get("pages")} if r["job"] in JOBS and r["parts"] != "*" else {}),
            "looks": r["email"] == VISITOR and demo()} if r else None  # looks: may open every page of the open demo, and changes no setting


def leave(key: str | None) -> None:
    with lock, db:
        db.execute("DELETE FROM sessions WHERE key=?", (hashlib.sha256((key or "").encode()).hexdigest(),))


def setup(s: Setup) -> str:
    """The first account. Later ones are not possible this way."""
    salt = secrets.token_bytes(16)
    with lock:
        if not empty():
            raise HTTPException(409, "there is an account already: log in")
        with db:
            db.execute("INSERT INTO people (email, name, salt, hash, created) VALUES (?,?,?,?,?)", (s.email.strip().lower(), s.name.strip(), salt, scrypt(s.password, salt), now()))
        save_company(Company(**{**(company() or {}), "name": s.company}) if demo() else Company(name=s.company))
    return session(s.email.strip().lower(), s.name.strip(), "*")


def login(x: Login) -> str:
    email = x.email.strip().lower()
    with lock:
        late = [t for t in missed.get(email, []) if t > time.time() - 300]
        if len(late) >= 5:
            raise HTTPException(429, "Too many tries. Wait five minutes")
        r = db.execute("SELECT * FROM people WHERE email=?", (email,)).fetchone()
    known = bool(r and r["hash"])  # an account that was never opened has no password yet
    good = hmac.compare_digest(scrypt(x.password, r["salt"] if known else b"0" * 16), r["hash"] if known else b"")
    if not good:
        with lock:
            if len(missed) > 1000:
                missed.clear()
            missed[email] = [*late, time.time()]
        raise HTTPException(401, "The email or the password is not right")
    missed.pop(email, None)
    return session(email, r["name"], r["parts"])


def enter_demo(part: str = "") -> str:
    """The demo opens as root, or as the account of one part, to show what that one sees."""
    if not demo():
        raise HTTPException(403, "there is no demo account in this mode")
    if part == "visitor":  # from the internet (suite/visitors.py): sees every page, but is no root and changes no setting
        return session(VISITOR, "Demo visitor", ",".join(PARTS))
    return session(DEMO, f"Demo, {PARTS[part]}" if part else "Demo user, root", part or "*")


def change(email: str, p: Password) -> None:
    with lock:
        r = db.execute("SELECT * FROM people WHERE email=?", (email,)).fetchone()
        if not r:
            raise HTTPException(409, "the demo account has no password")
        if not hmac.compare_digest(scrypt(p.old, r["salt"]), r["hash"]):
            raise HTTPException(403, "The old password is not right")
        salt = secrets.token_bytes(16)
        with db:
            db.execute("UPDATE people SET salt=?, hash=? WHERE email=?", (salt, scrypt(p.new, salt), email))
            db.execute("DELETE FROM sessions WHERE email=?", (email,))


# ---------------------------------------------------------------- the people below root
class Demo(BaseModel):
    part: Literal["", "transport", "goods", "office", "visitor"] = ""
    start: str = Field("", max_length=100)


class Person(BaseModel):
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+$")
    name: str = Field(min_length=1, max_length=80, pattern=r"^[^\r\n]*$")
    root: bool = False
    parts: list[Literal["transport", "goods", "office"]] = []
    pays: bool = False
    job: Literal["", "gate", "store", "purchase", "accounts", "finance", "fleet", "audit"] = Field("", description="a role: it decides the parts and the payments")


class Invited(BaseModel):
    email: str = Field(max_length=200)
    code: str = Field(max_length=40)
    password: str = Field(min_length=10, max_length=200)


def people() -> list[dict]:
    with lock:
        rows = db.execute("SELECT email, name, parts, pays, job, created, hash IS NOT NULL AS opened, until FROM people ORDER BY parts<>'*', created").fetchall()
    return [{"email": r["email"], "name": r["name"], "root": r["parts"] == "*", "parts": list(PARTS) if r["parts"] == "*" else r["parts"].split(","), "pays": bool(r["pays"]), "job": r["job"], "created": r["created"],
             "state": "open" if r["opened"] else "invited" if (r["until"] or 0) > time.time() else "code ended"} for r in rows]


def roots(but: str) -> int:
    return db.execute("SELECT COUNT(*) FROM people WHERE parts='*' AND hash IS NOT NULL AND email<>?", (but,)).fetchone()[0]


def save_person(x: Person) -> dict:
    """A new person, or other rights for one who is there. -> {"code"} for a new one"""
    if x.job and not x.root:
        x = x.model_copy(update={"parts": JOBS[x.job]["parts"], "pays": JOBS[x.job]["pays"]})
    job = "" if x.root else x.job
    email, parts = x.email.strip().lower(), "*" if x.root else ",".join(p for p in PARTS if p in x.parts)
    if not parts:
        raise HTTPException(422, "Choose at least one part of the company")
    with lock:
        old = db.execute("SELECT parts FROM people WHERE email=?", (email,)).fetchone()
        if old and old["parts"] == "*" and not x.root and not roots(email):
            raise HTTPException(409, "This is the only root account. Make another one first")
        with db:
            if old:
                db.execute("UPDATE people SET name=?, parts=?, pays=?, job=? WHERE email=?", (x.name.strip(), parts, x.root or x.pays, job, email))
                return {}
            db.execute("INSERT INTO people (email, name, created, parts, pays, job) VALUES (?,?,?,?,?,?)", (email, x.name.strip(), now(), parts, x.root or x.pays, job))
    return invite(email)


def invite(email: str) -> dict:
    """A code to choose a password: for a new person, or for one who forgot it. The old password works until the code is used."""
    code = secrets.token_hex(6)
    with lock, db:
        if not db.execute("UPDATE people SET code=?, until=? WHERE email=?", (hashlib.sha256(code.encode()).digest(), time.time() + 86400, email.strip().lower())).rowcount:
            raise HTTPException(404, "There is no such account")
    return {"code": "-".join(code[k:k + 4] for k in (0, 4, 8)), "hours": 24}


def remove_person(email: str, me: str) -> None:
    email = email.strip().lower()
    with lock:
        if email == me:
            raise HTTPException(409, "You cannot remove your own account")
        r = db.execute("SELECT parts FROM people WHERE email=?", (email,)).fetchone()
        if r and r["parts"] == "*" and not roots(email):
            raise HTTPException(409, "This is the only root account. Make another one first")
        with db:
            db.execute("DELETE FROM sessions WHERE email=?", (email,))
            db.execute("DELETE FROM people WHERE email=?", (email,))


def join(x: Invited) -> str:
    """The first login of an invited person: the code, and a password of their own."""
    email, given = x.email.strip().lower(), re.sub(r"[^0-9a-f]", "", x.code.lower())
    with lock:
        late = [t for t in missed.get(email, []) if t > time.time() - 300]
        if len(late) >= 5:
            raise HTTPException(429, "Too many tries. Wait five minutes")
        r = db.execute("SELECT * FROM people WHERE email=?", (email,)).fetchone()
        if not r or not r["code"] or (r["until"] or 0) < time.time() or not hmac.compare_digest(hashlib.sha256(given.encode()).digest(), r["code"]):
            if len(missed) > 1000:
                missed.clear()
            missed[email] = [*late, time.time()]
            raise HTTPException(403, "The email or the code is not right, or the code has ended")
        missed.pop(email, None)
        salt = secrets.token_bytes(16)
        with db:
            db.execute("UPDATE people SET salt=?, hash=?, code=NULL, until=NULL WHERE email=?", (salt, scrypt(x.password, salt), email))
            db.execute("DELETE FROM sessions WHERE email=?", (email,))
    return session(email, r["name"], r["parts"])


# ---------------------------------------------------------------- what an account may open
EVERYBODY = {"front", "logout", "password", "health", "samples", "simulations", "evidence"}
EACH_PART = {"ledger", "billing"}  # these modules get the parts of the person and show nothing else
BUYING = {"trucks", "truck", "invoices", "library", "transactions", "inbox", "camera", "passes", "payments", "freight", "start", "waiting", "arrive", "arrivals", "arrivals.csv", "freight-pay", "orders", "po", "outside", "report", "report.csv"}
LOOKED_AT = {"people", "phones", "programs", "model"}  # the settings that a visitor of the open demo sees; it has no key, no mailbox and no folder of anybody
BANK_KEYS = re.compile(r"/api/payments/v1/bank(/|$)")  # not even to look at
SETTING = re.compile(r"/api/(orders/v1/must|inbox/v1/(anything|sources(?!/\d+/check$)|rule|google)|payments/v1/auto|passes/v1/(people|account)|camera/v1/(cameras|folders|links)|library/v1/places)(/|$)")
RELEASE = re.compile(r"/api/(payments/v1/(records/\d+/(approve|pay|paid|account|reject)|vendors/\d+/account)|orders/v1/deliveries/TX-\d+/accept|library/v1/matches/accept)$")


def may(who: dict, method: str, path: str) -> str:
    """-> why this account may not do this, or nothing"""
    if who["root"]:
        return ""
    first = path.split("/")[2] if path.startswith("/api/") else ""
    if path == "/" or path.startswith("/static/") or first in EVERYBODY:
        return ""
    job = JOBS.get(who.get("job") or "", {})
    if job.get("opens") and first not in job["opens"]:
        return f"This does not belong to the role {job['name']}"
    if job.get("opens") and (first == "inbox" and not GATE_INBOX.match(path) or method not in ("GET", "HEAD") and first not in GATE_WORK):
        return f"This does not belong to the role {job['name']}"
    if job.get("reads") and method not in ("GET", "HEAD") and path != "/api/transactions/v1/status":  # the page writes there how far a purchase is, whoever looks at it
        return "This role looks at everything and changes nothing"
    if first in EACH_PART:
        return ""
    if who.get("looks") and method == "GET" and (first in LOOKED_AT or BANK_KEYS.match(path)):
        return ""
    if "goods" not in who["parts"] or not (path.startswith("/books/") or first in BUYING):
        return "This belongs to another account. Ask the root account of your company"
    if BANK_KEYS.match(path) or method != "GET" and SETTING.match(path) and not (demo() and path.startswith("/api/inbox/v1/anything")):
        return "Only the root account changes the settings"
    if method != "GET" and RELEASE.match(path) and not who["pays"]:
        return "Your account prepares payments. Root, or a person whom root allowed it, releases them"
    return ""


# ---------------------------------------------------------------- phones with the G2B app
class Joining(BaseModel):
    code: str = Field(default="", max_length=20)
    name: str = Field(min_length=1, max_length=60, pattern=r"^[^\r\n]*$")
    role: Literal["transport", "staff", "shop"] = "staff"  # counts only without a code, see open_phone()


joining: dict = {}  # the one open code: {"hash", "until", "tries"}


class Code(BaseModel):
    role: Literal["transport", "staff", "shop"] = "transport"


def phone_code(role: str = "transport") -> dict:
    code = f"{secrets.randbelow(10**8):08d}"
    with lock:
        joining.clear()
        joining.update(hash=hashlib.sha256(code.encode()).hexdigest(), until=time.time() + 600, tries=0, role=role)
    return {"code": f"{code[:4]} {code[4:]}", "minutes": 10, "role": role}


def join_phone(x: Joining) -> tuple[str, str]:
    given = "".join(c for c in x.code if c.isdigit())
    with lock:
        if not joining or joining["until"] < time.time() or joining["tries"] >= 5:
            joining.clear()
            raise HTTPException(403, "There is no open code. Make a new one in G2B under User Management, Mobile Devices")
        joining["tries"] += 1
        if not hmac.compare_digest(hashlib.sha256(given.encode()).hexdigest(), joining["hash"]):
            raise HTTPException(403, "The code is not right")
        role = joining["role"]
        joining.clear()
    return new_phone(x.name, role), role


def new_phone(name: str, role: str) -> str:
    key = secrets.token_urlsafe(32)
    with lock, db:
        db.execute("INSERT INTO phones (name, key, created, role) VALUES (?,?,?,?)", (name.strip(), hashlib.sha256(key.encode()).hexdigest(), now(), role))
    return key


def open_phone(x: Joining, host: str) -> tuple[str, str]:
    """A phone without a code, for a test at home: only after a start with --phone-open, and only from the own network."""
    try:
        near = ipaddress.ip_address(host).is_private
    except ValueError:
        near = False
    if os.environ.get("SUITE_PHONE_OPEN") != "1" or not near:
        raise HTTPException(403, "This G2B asks for a code. Make one under User Management, Mobile Devices")
    return new_phone(x.name, x.role), x.role


def phone(header: str) -> dict | None:
    """The phone of this Authorization header."""
    if not header.startswith("Bearer "):
        return None
    with lock, db:
        r = db.execute("SELECT id, name, role FROM phones WHERE key=?", (hashlib.sha256(header[7:].encode()).hexdigest(),)).fetchone()
        if r:
            db.execute("UPDATE phones SET seen=? WHERE id=?", (now(), r["id"]))
    return dict(r) if r else None


def phones() -> list[dict]:
    with lock:
        return [dict(r) for r in db.execute("SELECT id, name, role, created, seen FROM phones ORDER BY id")]


def forget_phone(i: int) -> None:
    with lock, db:
        db.execute("DELETE FROM phones WHERE id=?", (i,))


# ---------------------------------------------------------------- other programs, which may hand over documents
class Program(BaseModel):
    name: str = Field(min_length=1, max_length=60, pattern=r"^[^\r\n]*$")


def add_program(x: Program) -> str:
    key = "g2b_" + secrets.token_urlsafe(32)
    with lock, db:
        db.execute("INSERT INTO programs (name, key, created) VALUES (?,?,?)", (x.name.strip(), hashlib.sha256(key.encode()).hexdigest(), now()))
    return key


def program(header: str) -> dict | None:
    """The program of this Authorization header."""
    if not header.startswith("Bearer g2b_"):
        return None
    with lock, db:
        r = db.execute("SELECT id, name FROM programs WHERE key=?", (hashlib.sha256(header[7:].encode()).hexdigest(),)).fetchone()
        if r:
            db.execute("UPDATE programs SET seen=? WHERE id=?", (now(), r["id"]))
    return dict(r) if r else None


def programs() -> list[dict]:
    with lock:
        return [dict(r) for r in db.execute("SELECT id, name, created, seen FROM programs ORDER BY id")]


def forget_program(i: int) -> None:
    with lock, db:
        db.execute("DELETE FROM programs WHERE id=?", (i,))

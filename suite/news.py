"""News from outside about a truck number: a person gives the link of a report, Patram reads it, and every truck with that number gets a note for a person.

  link  ->  the page is fetched  ->  code finds the truck numbers  ->  Patram says, for each number, what the page reports (two looks)
        ->  code keeps it only if the sentence is printed there and names the number  ->  papers with the same number: a note, which a person has to look at

The court rulings of suite/rulings.py that name a truck are asked as well. A note never changes GO, HOLD or PERSON: a number that somebody copied belongs to an honest
truck too, and a court may have taken the order back. There is no feed: a page is read because a person gave its link. Its text stays on this computer.

  python suite/news.py --read     fetches the pages in news_cases/sources.json and lets the hosted Patram read them (key as for track1/dispatch/run_cases.py)
  python suite/news.py --count    holds the saved readings against news_cases/expected.json, which was written before Patram read them; no key
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import re
import socket
import sqlite3
import sys
import threading
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent),) if p not in sys.path]
from engines.say import Said, say  # noqa: E402
from suite import rulings  # noqa: E402

CASES = HERE / "news_cases"
MAX_PAGE, MOST_NUMBERS = 4_000_000, 12
NUMBER = re.compile(r"\b([A-Z]{2})[ -]?(\d{1,2})[ -]?([A-Z]{1,3})[ -]?(\d{4})\b")
KINDS = {"TWO TRUCKS": "two trucks carried the same number", "WRONG PLATE": "a truck carried a plate that belongs to another vehicle", "WRONG PAPER": "the number was written wrongly on the papers of a truck",
         "OTHER TROUBLE": "a truck with this number was stopped or reported for another reason", "NO TROUBLE": "nothing wrong is reported about it"}
ASK = {1: """

The text above is a part of a public report. It names the vehicle number {number}. What does it report about the vehicles with this number? Answer with JSON only:
{{"kind": one of
   "TWO TRUCKS" (two vehicles were found with this same number),
   "WRONG PLATE" (this number plate was on a vehicle it does not belong to, or plates were swapped or false),
   "WRONG PAPER" (the number was written wrongly in an e-way bill or another paper),
   "OTHER TROUBLE" (the vehicle was stopped, fined or seized for another reason only),
   "NO TROUBLE" (nothing wrong is reported about it),
 "sentence": one sentence of the text that names {number}, copied word for word}}""", 2: """

Read the text above. One question about the vehicle number {number}: which line fits best to what is reported?
A  nothing wrong is reported about it
B  the vehicle was stopped, fined or seized, but its number was right
C  the number was written wrongly in an e-way bill or another paper
D  the number plate was on a vehicle it does not belong to, or plates were swapped or false
E  two vehicles were found with this same number
Answer with the letter only."""}
LETTER = dict(zip("ABCDE", ("NO TROUBLE", "OTHER TROUBLE", "WRONG PAPER", "WRONG PLATE", "TWO TRUCKS")))
CLAIMS = ((r"\b(guilty|criminal|stolen|illegal|proves?|proof that|must not leave|may not leave|is fake|is false|is cloned)\b", "it says more than the report does"),)


class NewsError(RuntimeError):
    """Its text is shown to the person."""


def plain(number) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(number or "").upper())


# ---------------------------------------------------------------- the page
def public(url: str) -> None:
    """Only addresses of the open internet: a link must not lead into the network of the company."""
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.port not in (None, 443):
        raise NewsError("Give the whole link of the report; it starts with https://")
    try:
        there = {x[4][0] for x in socket.getaddrinfo(u.hostname, 443, proto=socket.IPPROTO_TCP)}
    except (OSError, UnicodeError) as exc:
        raise NewsError("This site was not found") from exc
    if not there or any(not ipaddress.ip_address(a.split("%")[0]).is_global for a in there):
        raise NewsError("This link does not lead to a public site")


class _Text(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "td", "article", "section", "blockquote", "figcaption", "title", "ul", "header", "footer"}
    AWAY = {"script", "style", "noscript", "svg", "nav", "form", "button", "template", "iframe"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.title, self.when, self.off, self.in_title = [], "", "", 0, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            what, text = a.get("property") or a.get("name") or "", a.get("content") or ""
            self.title = text if what == "og:title" else self.title
            self.when = self.when or (text if what in ("article:published_time", "datePublished", "publish-date") else "")
        self.off += tag in self.AWAY
        self.in_title = tag == "title"
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        self.off = max(0, self.off - (tag in self.AWAY))
        self.in_title = False
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self.in_title and not self.title:
            self.title = data.strip()
        if not self.off:
            self.out.append(data)


def page(html: str) -> dict:
    """-> title, day and text of a page"""
    t = _Text()
    t.feed(html)
    said = re.search(r'"datePublished"\s*:\s*"(\d{4}-\d\d-\d\d)', html) or re.match(r"(\d{4}-\d\d-\d\d)", t.when)
    try:
        day = date.fromisoformat(said[1]).isoformat() if said else None
    except ValueError:
        day = None
    lines = (re.sub(r"\s+", " ", x).strip() for x in "".join(t.out).split("\n"))
    return {"title": re.sub(r"\s+", " ", t.title).strip()[:200], "date": day, "text": "\n".join(dict.fromkeys(x for x in lines if x))}


def fetch(url: str, http: httpx.Client | None = None, check=public) -> dict:
    """The page as anybody sees it. A site that refuses programs is not asked again."""
    c = http or httpx.Client(timeout=30, follow_redirects=False, headers={"User-Agent": "G2B"})
    try:
        for _ in range(5):
            check(url)
            with c.stream("GET", url) as r:
                if r.is_redirect:
                    url = urljoin(url, r.headers.get("location", ""))
                    continue
                if r.status_code != 200:
                    raise NewsError(f"The site did not give the page to a program (answer {r.status_code}). Save it as a PDF and put it into the archive")
                if "html" not in r.headers.get("content-type", ""):
                    raise NewsError("This is no web page. Put a PDF or a picture into the archive instead")
                data = b""
                for piece in r.iter_bytes():
                    data += piece
                    if len(data) > MAX_PAGE:
                        raise NewsError("This page is too large")
                return {"url": url, "site": urlsplit(url).hostname.removeprefix("www."), **page(data.decode(r.encoding or "utf-8", "replace"))}
        raise NewsError("The site sends the program from page to page")
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise NewsError("The site does not answer") from exc
    finally:
        if http is None:
            c.close()


# ---------------------------------------------------------------- what is reported about each number
def named(text: str) -> dict[str, str]:
    """The truck numbers of a page: plain -> as printed first"""
    out: dict[str, str] = {}
    for m in NUMBER.finditer(text):
        out.setdefault(plain(m[0]), m[0])
    return out


def around(text: str, number: str, wide: int = 1800) -> str:
    """The lines about this number and what stands beside them."""
    spots = [m.start() for m in NUMBER.finditer(text) if plain(m[0]) == number]
    a, b = max(0, spots[0] - wide), min(len(text), spots[-1] + wide)
    return text[a:b] if b - a < 9000 else text[a:a + 9000]


def words(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def judge(first: str, second: str, text: str, number: str) -> dict:
    """Both looks have to say the same, and the sentence has to stand on the page with the number in it."""
    m = re.search(r"\{.*\}", first, re.S)
    try:
        got = json.loads(m[0]) if m else {}
    except ValueError:
        got = {}
    a, b = got.get("kind") if isinstance(got, dict) else None, LETTER.get(second.strip()[:1].upper())
    s = str(got.get("sentence") or "") if isinstance(got, dict) else ""
    ok = bool(words(s)) and f" {words(s)} " in f" {words(text)} " and number in {plain(x[0]) for x in NUMBER.finditer(s)}
    if not ok:  # then the line of the page itself
        s = next((x for x in re.split(r"(?<=[.!?])\s+|\n", text) if number in {plain(y[0]) for y in NUMBER.finditer(x)}), "")
    return {"kind": a if a in KINDS and a == b else None, "looks": [a, b], "sentence": s[:500], "copied": ok}


def read(ask, report: dict) -> list[dict]:
    """ask(prompt, max_tokens) -> text"""
    out = []
    for number, printed in list(named(report["text"]).items())[:MOST_NUMBERS]:
        part = f"{report['title']}\n\n{around(report['text'], number)}"
        out.append({"number": number, "printed": printed, **judge(ask(part + ASK[1].format(number=printed), 400), ask(part + ASK[2].format(number=printed), 5), report["text"], number)})
    return out


# ---------------------------------------------------------------- the note
def day(d: str | None) -> str:
    return f"{date.fromisoformat(d).day} {date.fromisoformat(d):%B %Y}" if d else ""


def facts(number: str, n: dict) -> list[str]:
    where = n["site"] + (f", {day(n['date'])}" if n.get("date") else "")
    out = [f"Vehicle number on these papers: {number}.", f"A public report names the same number ({where})."]
    out.append(n["said"] if n.get("said") else f"What it reports: {KINDS[n['kind']]}." if n["kind"] else "What it reports about this number is not certain, so a person has to read it.")
    if n.get("result"):
        out.append(f"How it ended: {n['result']}.")
    out.append("The mistake stood on the papers and not on the truck, so the truck itself may be in order." if n["kind"] == "WRONG PAPER" else "The report says nothing about the truck of today. A copied number also belongs to an honest truck.")
    return [*out, "To do: a person reads the report and compares the chassis number with the registration certificate."]


def note(ask, number: str, n: dict) -> Said:
    f = facts(number, n)
    return say(ask, "Write a short note for the person who checks this truck: what was reported, that the report alone decides nothing, and what to do now.", f, [number, "report", *(["right"] if n.get("said") else [])], forbid=CLAIMS, most_words=90, fallback=" ".join(f))


def of_rulings() -> list[dict]:
    """The court rulings that name a whole truck number."""
    out = []
    for r in rulings.known():
        for k, other in (("written", "right"), ("right", "written")):
            if r["kind"] == "VEHICLE" and NUMBER.fullmatch(str(r[k] or "").upper()):
                out.append({"number": plain(r[k]), "printed": r[k], "kind": "WRONG PAPER", "sentence": r["reason"] or "", "url": r["url"], "title": f"{r['case']}, {r['number']}", "site": r["court"], "date": r["decided"], "result": rulings.RESULTS[r["result"]],
                            "said": f"In that case the e-way bill showed the wrong number {r[k]}; the right one was {r[other]}." if k == "written" else f"In that case this was the right number of the truck; the e-way bill showed {r[other]} by mistake."})
    return out


def of_endings(number: str) -> list[dict]:
    """Rulings that print only the last four digits of a truck: they may mean this truck, or another one with the same ending."""
    return [{"digits": r[k], "url": r["url"], "title": f"{r['case']}, {r['number']}", "site": r["court"], "date": r["decided"],
             "said": f"The ruling prints only the last four digits, {r[k]}, so it may be another truck." + (f" The e-way bill showed {r['written']} instead of {r['right']}." if r["written"] and r["right"] else "")}
            for r in rulings.known() for k in ("written", "right") if r["kind"] == "VEHICLE" and re.fullmatch(r"\d{4}", str(r[k] or "")) and plain(number).endswith(r[k])]


def printed(number: str) -> re.Pattern:
    """One truck number, however a page writes it: DL1AA5332, DL-01 AA 5332."""
    state, office, letters, digits = NUMBER.fullmatch(plain(number)).groups()
    return re.compile(rf"(?<![A-Z0-9]){state}[\s./-]*0?{int(office)}[\s./-]*{letters}[\s./-]*{digits}(?!\d)", re.I)


class Watch:
    """The reports and the notes, beside the archive."""

    def __init__(self, folder: Path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(folder / "news.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY, url TEXT UNIQUE, site TEXT, title TEXT, date TEXT, added TEXT, numbers TEXT);
CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, txn TEXT, number TEXT, url TEXT, title TEXT, site TEXT, date TEXT, kind TEXT, sentence TEXT, text TEXT, by TEXT, made TEXT, remark TEXT, looked TEXT, UNIQUE (txn, number, url));
""")

    def rows(self, sql: str, args=()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    def run(self, sql: str, args=()) -> sqlite3.Cursor:
        with self.lock, self.db:
            return self.db.execute(sql, args)

    def reports(self) -> list[dict]:
        return [{**r, "numbers": json.loads(r["numbers"])} for r in self.rows("SELECT * FROM reports ORDER BY id DESC")]

    def add(self, ask, url: str, now: str, get=fetch) -> dict:
        r = get(url)
        if not (got := read(ask, r)):
            raise NewsError("No truck number is printed on this page, so no truck can be compared with it")
        self.run("INSERT INTO reports (url, site, title, date, added, numbers) VALUES (?,?,?,?,?,?) ON CONFLICT (url) DO UPDATE SET title=excluded.title, date=excluded.date, added=excluded.added, numbers=excluded.numbers",
                 (r["url"], r["site"], r["title"], r["date"], now, json.dumps(got, ensure_ascii=False)))
        return next(x for x in self.reports() if x["url"] == r["url"])

    def known(self) -> list[dict]:
        return of_rulings() + [{**n, **{k: r[k] for k in ("url", "title", "site", "date")}} for r in self.reports() for n in r["numbers"] if n["kind"] != "NO TROUBLE"]

    def compare(self, ask, txn: str, numbers: list[str], now: str) -> list[dict]:
        """-> the new notes of this trip. Only the same whole number counts; a number that is merely alike says nothing."""
        mine, new = {plain(x) for x in numbers}, []
        for n in self.known():
            if n["number"] in mine and not self.rows("SELECT 1 FROM notes WHERE txn=? AND number=? AND url=?", (txn, n["number"], n["url"])):
                said = note(ask, n["number"], n)
                i = self.run("INSERT OR IGNORE INTO notes (txn, number, url, title, site, date, kind, sentence, text, by, made) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                             (txn, n["number"], n["url"], n["title"], n["site"], n["date"], n["kind"], n["sentence"], said.text, said.by, now)).lastrowid
                new += self.rows("SELECT * FROM notes WHERE id=?", (i,))
        return new

    def notes(self, txn: str = "") -> list[dict]:
        return self.rows("SELECT * FROM notes WHERE txn=? OR ?='' ORDER BY id DESC", (txn, txn))

    def looked(self, i: int, remark: str, now: str) -> bool:
        return bool(self.run("UPDATE notes SET remark=?, looked=? WHERE id=? AND looked IS NULL", (remark, now, i)).rowcount)


# ---------------------------------------------------------------- the measured cases
def count() -> tuple[int, int]:
    truth, right, all_ = json.loads((CASES / "expected.json").read_text(encoding="utf-8")), 0, 0
    got = {(r["id"], n["number"]): n for r in json.loads((CASES / "read.json").read_text(encoding="utf-8")) for n in r["numbers"]}
    for t in truth:
        n = got.pop((t["id"], t["number"]), None)
        all_, ok = all_ + 1, bool(n) and n["kind"] == t["kind"]
        right += ok
        print("right" if ok else "WRONG", t["id"], t["number"], n and n["looks"], "sentence copied" if n and n["copied"] else "sentence taken by the program")
    print(f"{right} of {all_} numbers right; numbers that nobody expected: {sorted(got)}")
    return right, all_


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--read", action="store_true")
    p.add_argument("--count", action="store_true")
    a = p.parse_args()
    if a.read:
        from patram_orch.reader import PatramOpenAI

        r = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto")
        ask = lambda prompt, n: r.client.chat.completions.create(model=r.model_id, temperature=0, max_tokens=n, messages=[{"role": "user", "content": prompt}]).choices[0].message.content or ""  # noqa: E731
        out = []
        for s in json.loads((CASES / "sources.json").read_text(encoding="utf-8")):
            x = fetch(s["url"])
            out.append({"id": s["id"], **{k: x[k] for k in ("url", "site", "title", "date")}, "numbers": [{**n, "sentence": " ".join(n["sentence"].split()[:14])} for n in read(ask, x)]})  # of the page itself only the beginning of one sentence is kept
        (CASES / "read.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if a.count or a.read:
        count()


if __name__ == "__main__":
    main()

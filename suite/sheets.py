"""Reads the first sheet of a CSV or Excel file that a person uploads: its heads, its rows, its days and amounts. No formula runs and nothing is guessed: what cannot be read is None."""
from __future__ import annotations

import csv
import io
import re
import zipfile
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
MAX_XML, MAX_ROWS = 40_000_000, 5000


def excel(data: bytes) -> list[list[str]]:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
        if sum(i.file_size for i in z.infolist()) > MAX_XML:
            raise ValueError("The table is too large")

        def part(name: str):
            raw = z.read(name)
            if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:  # never part of a real Excel file
                raise ValueError("This file is not an Excel table that can be read")
            return ElementTree.fromstring(raw)

        shared = ["".join(t.text or "" for t in s.iter(NS + "t")) for s in part("xl/sharedStrings.xml")] if "xl/sharedStrings.xml" in names else []
        first = min((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=lambda n: int(re.search(r"\d+", n)[0]))
        out = []
        for r in part(first).iter(NS + "row"):
            line: list[str] = []
            for c in r.iter(NS + "c"):
                at = 0
                for ch in re.match(r"[A-Z]*", c.get("r") or "")[0]:
                    at = at * 26 + ord(ch) - 64
                at = at or len(line) + 1
                if at > 200:
                    break
                line += [""] * (at - len(line))
                v = c.find(NS + "v")
                text = v.text or "" if v is not None else ""
                line[at - 1] = shared[int(text)] if c.get("t") == "s" and text else "".join(t.text or "" for t in c.iter(NS + "t")) if c.get("t") == "inlineStr" else text
            out.append(line)
            if len(out) > MAX_ROWS:
                raise ValueError("The table is too long")
        return out
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, IndexError, RuntimeError) as exc:
        raise ValueError("This file is not an Excel table that can be read") from exc


def lines(name: str, data: bytes) -> list[list[str]]:
    if len(data) > 20_000_000:
        raise ValueError("The table is too large")
    if data[:2] == b"PK":
        return excel(data)
    if data[:4] == b"\xd0\xcf\x11\xe0" or name.lower().endswith((".xls", ".pdf")):
        raise ValueError("Save this table as .xlsx or .csv first")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", "replace")
    if "\0" in text:
        raise ValueError("This file is not a table that can be read")
    top = "\n".join(text.splitlines()[:20])
    try:
        out = list(csv.reader(io.StringIO(text), delimiter=max(",;\t", key=top.count)))
    except csv.Error as exc:
        raise ValueError("This file is not a table that can be read") from exc
    if len(out) > MAX_ROWS:
        raise ValueError("The table is too long")
    return out


def table(name: str, data: bytes, heads: dict[str, tuple]) -> tuple[list[str], list[tuple[int, dict]]]:
    """heads: {key: names a column may have} -> the keys that were found, and (row number, {key: text}). The heads may stand below a title, within the first 20 rows."""
    rows = lines(name, data)
    plain = lambda x: re.sub(r"\s*\(.*?\)", "", re.sub(r"[\s_]+", " ", x)).strip(" .:*").lower()  # noqa: E731
    best, at = {}, 0
    for n, r in enumerate(rows[:20]):
        found: dict[str, int] = {}
        for k, cell in enumerate(map(plain, r)):
            key = next((h for h, words in heads.items() if cell in words), None)
            if key and key not in found:
                found[key] = k
        if len(found) > len(best):
            best, at = found, n
    return list(best), [(n, {k: r[c].strip() if c < len(r) else "" for k, c in best.items()}) for n, r in enumerate(rows[at + 1:], at + 2) if any(x.strip() for x in r)]


def amount(x: str | None) -> Decimal | None:
    x = re.sub(r"^(rs\.?|inr|₹)\s*|\s*(/-)?$", "", (x or "").strip().lower()).replace(" ", "")
    if "," in x and not re.fullmatch(r"\d{1,3}(,\d{2,3})*,\d{3}(\.\d+)?", x):  # 1,25,000.50 or 125,000.50; anything else is not known
        return None
    x = x.replace(",", "")
    try:
        v = Decimal(x) if re.fullmatch(r"\d+(\.\d+)?(e[+-]?\d{1,2})?", x) else None
    except InvalidOperation:
        return None
    return None if v is None or v > 10**10 else v.quantize(Decimal("0.01"))


def day(x: str | None) -> date | None:
    """Days are written as in India: day, month, year."""
    x = (x or "").strip()
    if re.fullmatch(r"\d{5}(\.\d+)?", x):  # Excel counts the days since 1900
        return date(1899, 12, 30) + timedelta(days=int(float(x)))
    x = re.sub(r"[T ]\d\d:\d\d(:\d\d(\.\d+)?)?$", "", x)
    for f in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%y", "%d/%m/%y", "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%b-%y"):
        try:
            return datetime.strptime(x, f).date()
        except ValueError:
            continue
    return None

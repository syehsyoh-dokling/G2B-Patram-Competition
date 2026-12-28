"""Turn page images into text in several ways, and cut the text into pieces for the index.

ocr    classical OCR (RapidOCR: PP-OCR models on the CPU), the baseline
md     Patram, page to Markdown
html   Patram, page to semantic HTML
json   Patram, page to JSON
md+el  md plus every table and chart cut out, enlarged and parsed alone by Patram
"""
from __future__ import annotations

import json
import logging
import re
import time
from html.parser import HTMLParser
from pathlib import Path

from .model import ELEMENT, READ, NotCached, file_id
from .words import no_style, strip_tags, unfence

READINGS = ("ocr", "md", "html", "json", "md+el")


# ---------------------------------------------------------------- classical OCR and element finding (no model of ours)
_engine = None


def ocr_page(path) -> str:
    global _engine
    if _engine is None:
        from rapidocr import RapidOCR

        logging.disable(logging.INFO)
        _engine = RapidOCR()
    r = _engine(str(path))
    if r.boxes is None:
        return ""
    items = sorted(((b[:, 1].mean(), b[:, 0].min(), b[:, 1].max() - b[:, 1].min(), t) for b, t in zip(r.boxes, r.txts)))
    lines: list[list] = []
    for y, x, hgt, t in items:  # pieces at the same height form one line, read from left to right
        if lines and abs(lines[-1][0] - y) < 0.5 * hgt:
            lines[-1][1].append((x, t))
        else:
            lines.append([y, [(x, t)]])
    return "\n".join("  ".join(t for _, t in sorted(p)) for _, p in lines)


def find_elements(path) -> list[dict]:
    """Regions with ruled lines: three or more tall lines = table; a frame with filled bars or with only its two sides = chart."""
    import cv2
    import numpy as np

    g = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    ink = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 12)
    hor = cv2.dilate(cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, 70), np.uint8)), np.ones((5, 9), np.uint8))
    ver = cv2.dilate(cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((26, 1), np.uint8)), np.ones((9, 5), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(cv2.bitwise_or(hor, ver), np.ones((9, 9), np.uint8)))
    found = []
    for x, y, w, hh, _ in stats[1:n]:
        if w < 350 or hh < 90:
            continue
        part = g[y:y + hh, x:x + w]
        filled = cv2.erode((part < 0.75 * np.median(part)).astype(np.uint8), np.ones((15, 15), np.uint8)).mean()  # bars
        # columns of the region that are ruled over most of the height; neighbours belong to one line
        tall = (cv2.dilate(ver[y:y + hh, x:x + w], np.ones((1, 15), np.uint8)) > 0).mean(axis=0) > 0.7
        lines = int(np.sum(np.diff(np.concatenate([[0], tall.astype(int)])) == 1))
        kind = "chart" if filled > 0.01 or lines < 3 else "table"
        if kind == "chart" and hh < 220:
            continue
        # a chart needs its title, axis labels and legend; a table its caption
        l, t, rr, b = (110, 60, 40, 60) if kind == "chart" else (15, 50, 15, 15)
        found.append(dict(kind=kind, box=[max(0, int(x - l)), max(0, int(y - t)), min(g.shape[1], int(x + w + rr)), min(g.shape[0], int(y + hh + b))]))
    return sorted(found, key=lambda e: e["box"][1])


def local(cache, name, path, fn, online=True):
    """Keep the result of a local step in the same store as the model's answers."""
    key = f"{name}:{file_id(path)}"
    if key not in cache.rows:
        if not online:
            raise NotCached(f"{key} is not saved")
        t = time.time()
        out = fn(path)
        cache.put(dict(key=key, images=[[Path(path).stem, None]], text=out, seconds=round(time.time() - t, 2)))
    return cache.rows[key]


# ---------------------------------------------------------------- cutting the text into pieces
class _Html(HTMLParser):
    """Headings, text blocks and table rows, with row and column spans written out in every row they cover."""

    def __init__(self):
        super().__init__()
        self.blocks, self.buf, self.rows, self.row, self.cell, self.level = [], [], None, None, None, 0

    def _flush(self, kind="p"):
        t = " ".join("".join(self.buf).split())
        self.buf = []
        if t:
            self.blocks.append((kind, t))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table" and self.rows is None:
            self._flush()
            self.rows, self.open = [], {}
        elif self.rows is not None and tag == "tr":
            self.row = []
        elif self.rows is not None and tag in ("td", "th"):
            num = lambda k: int(a[k]) if str(a.get(k, "")).isdigit() else 1
            self.cell = [[], num("rowspan"), num("colspan")]
        elif self.rows is None and re.fullmatch(r"h\d|p|li|div|section|header|footer|caption|br", tag):
            self._flush()

    def handle_data(self, data):
        if self.rows is None:
            self.buf.append(data)
        elif self.cell is not None:
            self.cell[0].append(data)
        elif data.strip():
            self.buf.append(data)  # a caption inside the table

    def handle_endtag(self, tag):
        if self.rows is None:
            if re.fullmatch(r"h\d", tag):
                self._flush("h")
            elif re.fullmatch(r"p|li|div|section|header|footer|caption", tag):
                self._flush()
            return
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append((" ".join("".join(self.cell[0]).split()), self.cell[1], self.cell[2]))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        elif tag == "table":
            cap = " ".join("".join(self.buf).split())
            self.buf = []
            self.blocks.append(("t", cap, spread(self.rows)))
            self.rows = None


def spread(rows) -> list[list[str]]:
    """Write a cell with rowspan/colspan into every position it covers."""
    grid: dict = {}
    for r, row in enumerate(rows):
        c = 0
        for text, rs, cs in row:
            while (r, c) in grid:
                c += 1
            for a in range(min(rs, len(rows) - r)):
                for b in range(cs):
                    grid[r + a, c + b] = text
            c += cs
    width = max((c for _, c in grid), default=-1) + 1
    return [[grid.get((r, c), "") for c in range(width)] for r in range(len(rows))]


def table_pieces(caption: str, rows: list[list[str]]) -> list[str]:
    """One piece for each row, with the column heads in front of the values: 'Hall: Lotus Hall; Weekday: 5,500'."""
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 2:
        return [" ".join([caption] + [c for r in rows for c in r])]
    numeric = lambda r: sum(bool(re.search(r"\d", c)) for c in r[1:])
    n = 1
    while n < len(rows) - 1 and n < 3 and not numeric(rows[n]) and len(set(rows[n - 1])) < len(rows[n - 1]):
        n += 1  # a second line of heads below a head that spans columns
    if len(rows) > 2 and n == 1 and rows[0][0] == rows[1][0] and not numeric(rows[1]):
        n = 2
    head = [" ".join(dict.fromkeys(rows[i][c] for i in range(n) if c < len(rows[i]) and rows[i][c])) for c in range(len(rows[0]))]
    return [f"{caption} " + "; ".join(f"{a}: {b}" if a else b for a, b in zip(head, r) if b) for r in rows[n:]]


def blocks_md(t: str) -> list[tuple]:
    out, rows, para = [], [], []

    def close():
        if para:
            out.append(("p", " ".join(para)))
            para.clear()
        if rows:
            out.append(("t", "", [list(r) for r in rows]))
            rows.clear()

    if re.search(r"<table", t, re.I):  # Markdown may carry HTML tables
        parts = re.split(r"(?is)(<table.*?(?:</table>|\Z))", t)  # a long table can be cut off before its end
        for part in parts:
            out += blocks_html(part) if part.lower().startswith("<table") else blocks_md(part)
        return out
    for ln in t.splitlines():
        s = ln.strip()
        if s.startswith("|"):
            if para:
                close()
            cells = [c.strip().strip("*") for c in s.strip("|").split("|")]
            if not all(re.fullmatch(r":?-*:?", c) for c in cells):
                rows.append(cells)
            continue
        if rows:
            close()
        if re.match(r"#{1,6}\s|\*\*[^*]+\*\*$", s):
            close()
            out.append(("h", s.strip("#* ")))
        elif not s:
            close()
        else:
            para.append(s)
    close()
    return out


def blocks_html(t: str) -> list[tuple]:
    p = _Html()
    p.feed(t)
    p.close()
    if p.rows:  # cut off in the middle of a table
        p.blocks.append(("t", "", spread(p.rows)))
    p.rows = None
    p._flush()
    return p.blocks


def blocks_json(t: str) -> list[tuple]:
    try:
        o = json.loads(t)
    except json.JSONDecodeError:
        return [("p", ln) for ln in t.splitlines() if ln.strip()]
    out = []

    def leaf(v):
        if isinstance(v, dict):
            return "; ".join(f"{k}: {leaf(x)}" for k, x in v.items())
        return ", ".join(map(leaf, v)) if isinstance(v, list) else str(v)

    def walk(v, path):
        if isinstance(v, dict):
            flat = {k: x for k, x in v.items() if not isinstance(x, (dict, list))}
            if flat:
                out.append(("p", " ".join(path) + " " + leaf(flat)))
            for k, x in v.items():
                if isinstance(x, (dict, list)):
                    walk(x, path + [str(k)])
        elif isinstance(v, list):
            for x in v:
                if isinstance(x, (dict, list)):
                    walk(x, path)
                else:
                    out.append(("p", " ".join(path) + " " + str(x)))
        else:
            out.append(("p", str(v)))

    walk(o, [])
    return out


def pieces(reading: str, text: str) -> list[str]:
    """Pieces that follow headings and table rows. OCR text has neither, so it is cut every six lines, two lines shared."""
    if reading == "ocr":
        ls = [x for x in text.splitlines() if x.strip()]
        return [" ".join(ls[i:i + 6]) for i in range(0, max(1, len(ls) - 2), 4)]
    blocks = {"html": blocks_html, "json": blocks_json}.get(reading, blocks_md)(text)
    out, head, body = [], "", []
    for b in blocks:
        if b[0] == "h":
            if body:
                out.append(f"{head} {' '.join(body)}".strip())
            head, body = b[1], []
        elif b[0] == "t":
            out += [f"{head} {x}".strip() for x in table_pieces(b[1] or (body[-1] if body and len(body[-1]) < 90 else ""), b[2])]
        elif reading == "json":
            out.append(b[1])
        else:
            body.append(b[1])
    if body or (head and not out):
        out.append(f"{head} {' '.join(body)}".strip())
    return out or [text]


# ---------------------------------------------------------------- reading a page
def read_page(kind: str, path, model, cache, online=True) -> str:
    pid = Path(path).stem
    if kind == "ocr":
        return local(cache, "ocr", path, ocr_page, online)["text"]
    if kind in READ:
        t = unfence(model.ask([path], READ[kind], 3000, note=dict(kind="read", how=kind, page=pid))["text"])
        return no_style(t) if kind == "html" else t
    if kind == "md+el":
        parts = [read_page("md", path, model, cache, online)]
        for e in local(cache, "elements", path, find_elements, online)["text"]:
            t = model.ask([(str(path), tuple(e["box"]))], ELEMENT[e["kind"]], 2000, note=dict(kind="read", how=e["kind"], page=pid))["text"]
            t = unfence(t)
            if e["kind"] == "chart":
                t = "\n".join(f"- {b[1]}" for b in blocks_json(t))
            parts.append(f"\n## {e['kind'].capitalize()} read again from an enlarged cut-out\n\n{t}")
        return "\n".join(parts)
    raise ValueError(kind)


def plain(reading: str, text: str) -> str:
    return strip_tags(text) if reading == "html" or "<t" in text else text

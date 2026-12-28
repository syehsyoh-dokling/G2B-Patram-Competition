"""A purchase order that was written in the form, as a PDF: the attachment of the mail to the vendor, and the pages that the order keeps.

The page in the browser prints the same values as text (static/orders.js). The font here is the one inside the picture library, so it works on every computer; it has Latin letters only.
"""
from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageFont

from suite.common import PDF
from suite.orders import COLUMNS, FIELDS, LABEL, MONEY, total, when
from suite.payable import day

W, H, EDGE, INK, SOFT, LINE = 1240, 1754, 80, (16, 35, 27), (72, 96, 79), (150, 170, 160)
WIDE = {"description": 0, "hsn": 105, "quantity": 100, "unit": 75, "rate": 125, "discount": 95, "gst": 75, "amount": 150}
SHORT = {"description": "Description", "hsn": "HSN/SAC", "quantity": "Quantity", "unit": "Unit", "rate": "Rate", "discount": "Disc. %", "gst": "GST %", "amount": "Amount"}


def plain_letters(values: dict, lines: list[dict]) -> bool:
    """Can this font write everything that stands on the order?"""
    return all(ord(ch) < 0x250 or ch in "–—‘’“”•₹\u200b" for v in (*values.values(), *(x for ln in lines for x in ln.values() if isinstance(x, str))) if isinstance(v, str) for ch in v)


def indian(x) -> str:
    from suite.payable import rupees

    n = float(x or 0)
    return ("-" if n < 0 else "") + rupees(abs(n))[3:]


class Paper:
    def __init__(self):
        self.pages: list[Image.Image] = []
        self.new()

    def new(self) -> None:
        self.pages.append(Image.new("RGB", (W, H), "white"))
        self.d, self.y = ImageDraw.Draw(self.pages[-1]), EDGE

    def room(self, height: int) -> bool:
        if self.y + height <= H - EDGE:
            return False
        self.new()
        return True

    def width(self, text: str, size: int) -> float:
        return self.d.textlength(text, font=ImageFont.load_default(size))

    def write(self, x: float, y: float, text: str, size: int = 21, bold: bool = False, fill=INK, right: bool = False) -> None:
        text = text.replace("₹", "Rs ")
        self.d.text((x - self.width(text, size) if right else x, y), text, font=ImageFont.load_default(size), fill=fill, stroke_width=0.6 if bold else 0, stroke_fill=fill)

    def wrap(self, text: str, size: int, wide: float) -> list[str]:
        out = []
        for part in str(text).split("\n"):
            line = ""
            for w in part.split():
                while self.width(w, size) > wide:  # one long word, such as an address without spaces
                    k = next(k for k in range(len(w), 0, -1) if self.width(w[:k], size) <= wide)
                    out += [line] if line else []
                    out.append(w[:k])
                    line, w = "", w[k:]
                if line and self.width(f"{line} {w}", size) > wide:
                    out.append(line)
                    line = w
                else:
                    line = f"{line} {w}".strip()
            out.append(line)
        return out or [""]


def draw(values: dict, lines: list[dict], shape: dict | None = None) -> list[Image.Image]:
    v, shape = values, shape or {}
    label = lambda k: (shape.get("labels") or {}).get(k) or LABEL[k]  # noqa: E731
    show = lambda k: day(when(v[k])) if k.endswith(("_date", "_until")) and when(v[k]) else str(v[k])  # noqa: E731
    p, t = Paper(), total(v, lines)
    p.write(EDGE, p.y, (shape.get("title") or "PURCHASE ORDER").upper(), 40, True)
    p.y += 62
    p.d.line((EDGE, p.y, W - EDGE, p.y), fill=INK, width=4)
    p.y += 18

    def pairs(keys: list[str], x: float, y: float, wide: float) -> float:
        for k in keys:
            if v.get(k):
                rows = p.wrap(show(k), 21, wide - 215)
                for n, part in enumerate(p.wrap(label(k), 18, 200)):
                    p.write(x, y + 2 + 22 * n, part, 18, fill=SOFT)
                for n, row in enumerate(rows):
                    p.write(x + 215, y + 28 * n, row, 21, k.endswith(("_number", "_name")))
                y += 28 * max(len(rows), 1) + 8
        return y

    half, keys = (W - 2 * EDGE - 40) / 2, {g: [k for k, _, _ in f] for g, f in FIELDS.items()}
    order = keys["Order"]
    p.y = max(pairs(order[::2], EDGE, p.y, half), pairs(order[1::2], EDGE + half + 40, p.y, half)) + 12
    top = p.y
    for n, g in enumerate(("Buyer (bill to)", "Vendor")):
        x = EDGE + n * (half + 40)
        p.write(x, top, g, 24, True)
        p.y = max(p.y, pairs(keys[g], x, top + 38, half))
    p.y += 14

    cols = [c for c, _, _ in COLUMNS if c in ("description", "quantity", "rate", "amount") or any(ln.get(c) for ln in lines)]
    free = W - 2 * EDGE - 50 - sum(WIDE[c] for c in cols)
    wide = {**WIDE, "description": free}
    names = {**SHORT, **(shape.get("columns") or {})}

    def head() -> None:
        x = EDGE + 50
        rows = {c: p.wrap(names[c], 18, wide[c] - 12) for c in cols}
        high = 22 * max(map(len, rows.values())) + 14
        p.d.rectangle((EDGE, p.y, W - EDGE, p.y + high), fill=(227, 238, 232))
        p.write(EDGE + 8, p.y + 7, "No.", 18, True)
        for c in cols:
            for n, r in enumerate(rows[c]):
                p.write(x + (wide[c] - 8 if c not in ("description", "hsn", "unit") else 4), p.y + 7 + 22 * n, r, 18, True, right=c not in ("description", "hsn", "unit"))
            x += wide[c]
        p.y += high

    head()
    for n, ln in enumerate(lines, 1):
        text = p.wrap(ln["description"], 21, free - 12)
        if p.room(27 * len(text) + 14):
            head()
        x = EDGE + 50
        p.write(EDGE + 8, p.y + 7, str(n), 21)
        for c in cols:
            if c == "description":
                for k, r in enumerate(text):
                    p.write(x + 4, p.y + 7 + 27 * k, r)
            else:
                s = t["lines"][n - 1] if c == "amount" else ln.get(c)
                s = indian(s) if c in ("rate", "amount") and s else s or ""
                p.write(x + (4 if c in ("hsn", "unit") else wide[c] - 8), p.y + 7, s, 21, right=c not in ("hsn", "unit"))
            x += wide[c]
        p.y += 27 * len(text) + 14
        p.d.line((EDGE, p.y, W - EDGE, p.y), fill=LINE)
    sums = [("Total before tax", t["taxable"]), *((k.upper(), t[k]) for k in ("cgst", "sgst", "igst", "gst") if k in t), *((label(k), v[k]) for k, _, _ in MONEY if v.get(k)), ("Order total", t["grand_total"])]
    p.room(32 * len(sums) + 30)
    p.y += 12
    for k, (a, b) in enumerate(sums):
        last = k == len(sums) - 1
        p.write(W - EDGE - 240, p.y, a, 24 if last else 21, last, right=True)
        p.write(W - EDGE - 8, p.y, ("Rs " if last else "") + indian(b), 24 if last else 21, last, right=True)
        p.y += 32
    p.y += 16
    for g in ("Delivery", "Payment and terms"):
        ks = [k for k in keys[g] if v.get(k)]
        if not ks:
            continue
        p.room(90)
        p.write(EDGE, p.y, g, 24, True)
        p.y += 38
        for k in ks:
            rows = p.wrap(show(k), 21, W - 2 * EDGE - 330)
            for n, r in enumerate(rows):
                p.room(30)
                if n == 0:
                    p.write(EDGE, p.y + 2, label(k), 18, fill=SOFT)
                p.write(EDGE + 330, p.y, r)
                p.y += 28
            p.y += 6
        p.y += 10
    p.room(150)
    p.y += 20
    for n, k in enumerate(("prepared_by", "approved_by", "signatory")):
        x = EDGE + n * 370
        p.write(x, p.y, (v.get(k) or "")[:30], 21, True)
        p.d.line((x, p.y + 60, x + 320, p.y + 60), fill=INK)
        p.write(x, p.y + 68, label(k), 18, fill=SOFT)
    if shape.get("footer"):
        p.y += 110
        for r in p.wrap(shape["footer"], 18, W - 2 * EDGE):
            p.room(24)
            p.write(EDGE, p.y, r, 18, fill=SOFT)
            p.y += 24
    for n, page in enumerate(p.pages, 1):
        ImageDraw.Draw(page).text((W - EDGE, H - 50), f"{v.get('order_number') or ''}   page {n} of {len(p.pages)}", font=ImageFont.load_default(16), fill=SOFT, anchor="rm")
    return p.pages


def pdf(pages: list[Image.Image]) -> bytes:
    out = io.BytesIO()
    with PDF:
        pages[0].save(out, "PDF", save_all=True, append_images=pages[1:], resolution=150, quality=88)
    return out.getvalue()

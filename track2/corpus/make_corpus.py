"""Draw the synthetic corpus: page images, the text that was printed on them, and the frozen questions.

  python track2/corpus/make_corpus.py          # writes track2/data/{pages/*.jpg, docs.json, truth.json, questions.json}

`truth.json` holds the printed text and chart values. Only the tests and the scorer's gold check read it, never the system.
Needs the Windows fonts Arial and Times New Roman (or pass --fonts DIR); the drawn pages are kept with the project.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import random
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import content  # noqa: E402

W, H, M = 1240, 1754, 100
INK, GREY = (25, 25, 30), (110, 110, 115)
FOOT = "SYNTHETIC SAMPLE - invented office, not a real notice"


class Pen:
    def __init__(self, fonts: Path):
        self.fonts, self.cache = fonts, {}
        self.img = Image.new("RGB", (W, H), "white")
        self.d = ImageDraw.Draw(self.img)
        self.y = M

    def font(self, size, bold=False, serif=True):
        name = ("timesbd.ttf" if bold else "times.ttf") if serif else ("arialbd.ttf" if bold else "arial.ttf")
        if (name, size) not in self.cache:
            self.cache[name, size] = ImageFont.truetype(str(self.fonts / name), size)
        return self.cache[name, size]

    def wrap(self, text, font, width):
        lines, cur = [], ""
        for w in text.split():
            t = f"{cur} {w}".strip()
            if cur and self.d.textlength(t, font=font) > width:
                lines.append(cur)
                cur = w
            else:
                cur = t
        return lines + [cur]

    def text(self, text, x, width, size=25, bold=False, gap=10, centre=False, fill=INK, serif=True):
        f = self.font(size, bold, serif)
        for ln in self.wrap(text, f, width):
            dx = (width - self.d.textlength(ln, font=f)) / 2 if centre else 0
            self.d.text((x + dx, self.y), ln, font=f, fill=fill)
            self.y += int(size * 1.34)
        self.y += gap

    def table(self, widths, rows, caption, x, width):
        if caption:
            self.text(caption, x, width, 23, bold=True, gap=4)
        total, ncol = sum(widths), len(widths)
        xs = [x]
        for w in widths:
            xs.append(xs[-1] + int(width * w / total))
        f, fb, pad, lh = self.font(23), self.font(23, True), 9, 30
        # place the cells on a grid, honouring row and column spans
        taken, cells = {}, []
        for r, row in enumerate(rows):
            c = 0
            for cell in row:
                while (r, c) in taken:
                    c += 1
                t, rs, cs = cell if isinstance(cell, tuple) else (cell, 1, 1)
                for a in range(rs):
                    for b in range(cs):
                        taken[r + a, c + b] = True
                cells.append((r, c, rs, cs, t))
                c += cs
            while (r, c) in taken:
                c += 1
            if c != ncol:
                raise ValueError(f"row {r} of table {caption!r} has {c} cells, not {ncol}")
        head = 1 + max((rs for r, c, rs, cs, t in cells if r == 0), default=1) - 1
        heights = [0] * len(rows)
        wrapped = {}
        for r, c, rs, cs, t in cells:
            ls = self.wrap(t, fb if r < head else f, xs[c + cs] - xs[c] - 2 * pad)
            wrapped[r, c] = ls
            if rs == 1:
                heights[r] = max(heights[r], len(ls) * lh + 2 * pad)
        ys = [self.y]
        for hh in heights:
            ys.append(ys[-1] + max(hh, lh + 2 * pad))
        for r, c, rs, cs, t in cells:
            box = (xs[c], ys[r], xs[c + cs], ys[r + rs])
            self.d.rectangle(box, outline=INK, width=2, fill=(232, 234, 238) if r < head else None)
            ls = wrapped[r, c]
            ty = (box[1] + box[3] - len(ls) * lh) / 2
            for ln in ls:
                self.d.text((box[0] + pad, ty), ln, font=fb if r < head else f, fill=INK)
                ty += lh
        self.y = ys[-1] + 24

    def paste(self, im):
        self.img.paste(im, (int((W - im.width) / 2), self.y))
        self.y += im.height + 18

    def stamp(self, text, rng):
        f = self.font(34, True, serif=False)
        w = int(self.d.textlength(text, font=f)) + 60
        s = Image.new("RGBA", (w, 90), (0, 0, 0, 0))
        d = ImageDraw.Draw(s)
        colour = rng.choice([(150, 30, 60, 170), (40, 60, 150, 170)])
        d.rounded_rectangle((3, 3, w - 4, 86), 12, outline=colour, width=5)
        d.text((30, 22), text, font=f, fill=colour)
        s = s.rotate(rng.uniform(-16, 16), expand=True, resample=Image.BICUBIC)
        self.img.paste(s, (W - M - s.width - rng.randint(0, 80), min(self.y + 10, H - 330)), s)


def chart(block) -> Image.Image:
    kind, title, labels, series, ylabel, show = block
    fig, ax = plt.subplots(figsize=(8.2, 4.3), dpi=120)
    x = np.arange(len(labels))
    colours = ["#33658a", "#d1793b", "#5b8c5a"]
    many = len(series) > 1
    for i, (name, vals) in enumerate(series.items()):
        if kind == "bar":
            w = 0.8 / len(series)
            b = ax.bar(x + (i - (len(series) - 1) / 2) * w, vals, w * 0.94, label=name, color=colours[i])
            if show:
                ax.bar_label(b, padding=2, fontsize=11)
        else:
            ax.plot(x, vals, marker="o", label=name, color=colours[i], linewidth=2)
            if show:
                for a, v in zip(x, vals):
                    ax.annotate(f"{v}", (a, v), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=11)
    ax.set_xticks(x, labels, fontsize=11)
    ax.set_title(title, fontsize=13)
    ax.set_ylabel(ylabel, fontsize=11)
    ax.margins(y=0.16)
    ax.grid(axis="y", alpha=0.35)
    if many:
        ax.legend(fontsize=11)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return Image.open(buf).convert("RGB")


def draw(blocks, pen: Pen, x, width, rng):
    for b in blocks:
        k = b[0]
        if k == "h":
            pen.y += 8
            pen.text(b[1], x, width, 29, bold=True, gap=6)
        elif k == "p":
            pen.text(b[1], x, width, gap=14)
        elif k == "list":
            for i, t in enumerate(b[1], 1):
                y0 = pen.y
                pen.d.text((x + 8, y0), f"({chr(96 + i)})", font=pen.font(25), fill=INK)
                pen.text(t, x + 56, width - 56, gap=5)
            pen.y += 10
        elif k == "table":
            pen.table(b[1], b[2], b[3], x, width)
        elif k in ("bar", "line"):
            pen.paste(chart(b))
        elif k == "cols":
            top, cw, low = pen.y, (width - 50) // 2, 0
            for i, part in enumerate(b[1:]):
                pen.y = top
                draw(part, pen, x + i * (cw + 50), cw, rng)
                low = max(low, pen.y)
            pen.d.line((x + cw + 25, top, x + cw + 25, low), fill=GREY, width=1)
            pen.y = low + 10
        elif k == "stamp":
            pen.stamp(b[1], rng)
        elif k == "sign":
            pen.y = max(pen.y + 90, 0)
            pen.text(b[1], x + width // 2, width // 2, gap=4, centre=True, bold=True)


def printed(blocks) -> str:
    out = []
    for b in blocks:
        k = b[0]
        if k in ("h", "p", "stamp", "sign"):
            out.append(b[1])
        elif k == "list":
            out += b[1]
        elif k == "table":
            out.append(b[3])
            out += [" | ".join(c[0] if isinstance(c, tuple) else c for c in row) for row in b[2]]
        elif k in ("bar", "line"):
            out.append(f"{b[1]} ({b[4]})")
            out += [f"{n}: " + ", ".join(f"{a} {v}" for a, v in zip(b[2], vals)) for n, vals in b[3].items()]
        elif k == "cols":
            out += [printed(b[1]), printed(b[2])]
    return "\n".join(out)


def wear(img: Image.Image, look: str, rng: random.Random) -> Image.Image:
    """Scanner, phone camera or messaging app: small rotation, uneven light, blur, grain, lost detail."""
    if look == "clean":
        return img
    if look == "forward":
        small = img.rotate(rng.uniform(-0.6, 0.6), resample=Image.BICUBIC, fillcolor="white").resize((W // 2, H // 2), Image.BILINEAR)
        buf = io.BytesIO()
        small.save(buf, format="JPEG", quality=38)
        return Image.open(buf).convert("RGB").resize((W, H), Image.BICUBIC)
    nrng = np.random.default_rng(rng.randrange(1 << 30))
    photo = look == "photo"
    img = img.rotate(rng.uniform(-1.6, 1.6) if photo else rng.uniform(-0.8, 0.8), resample=Image.BICUBIC, fillcolor=(236, 234, 228))
    img = img.filter(ImageFilter.GaussianBlur(1.1 if photo else 0.7))
    a = np.asarray(img).astype(np.float32)
    if photo:
        gx = np.linspace(rng.uniform(0.70, 0.85), 1.0, W)[None, :, None]
        gy = np.linspace(1.0, rng.uniform(0.78, 0.92), H)[:, None, None]
        a = a * gx * gy * np.array([1.0, 0.98, 0.92], np.float32)
    else:
        a = a.mean(axis=2, keepdims=True).repeat(3, axis=2) * 0.93 + 10
    a += nrng.normal(0, 9 if photo else 12, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", type=Path, default=Path("C:/Windows/Fonts"))
    ap.add_argument("--out", type=Path, default=HERE.parent / "data")
    a = ap.parse_args()
    (a.out / "pages").mkdir(parents=True, exist_ok=True)
    docs, truth = [], {}
    for d in content.DOCS:
        rng = random.Random(d["id"])
        ids = []
        for n, blocks in enumerate(d["pages"], 1):
            pen, pid = Pen(a.fonts), f"{d['id']}-{n}"
            if n == 1:
                pen.text(content.OFFICE, M, W - 2 * M, 34, bold=True, gap=2, centre=True)
                pen.text(d["title"], M, W - 2 * M, 30, bold=True, gap=8, centre=True)
                y = pen.y
                pen.text(f"No. {d['number']}", M, 500, gap=0)
                pen.y = y
                pen.text(f"Date: {d['date']}", W - M - 330, 330, gap=6)
                pen.d.line((M, pen.y, W - M, pen.y), fill=INK, width=3)
                pen.y += 18
                top = f"{content.OFFICE}\n{d['title']}\nNo. {d['number']}\nDate: {d['date']}\n"
            else:
                pen.text(f"{d['number']}   -   page {n}", M, W - 2 * M, 21, gap=14, fill=GREY)
                top = f"{d['number']} - page {n}\n"
            draw(blocks, pen, M, W - 2 * M, rng)
            if pen.y > H - 80:
                raise ValueError(f"{pid} does not fit: {pen.y}")
            pen.y = H - 62
            pen.text(FOOT, M, W - 2 * M, 18, centre=True, fill=GREY, serif=False)
            wear(pen.img, d["look"], rng).save(a.out / "pages" / f"{pid}.jpg", quality=88)
            truth[pid] = top + printed(blocks) + "\n" + FOOT
            ids.append(pid)
        first = d  # the oldest circular of the family: versions are not independent, so the scorer keeps them together
        while first["supersedes"] or first["amends"]:
            first = next(x for x in content.DOCS if x["number"] == (first["supersedes"] or first["amends"]))
        docs.append({k: d[k] for k in ("id", "split", "kind", "look")} | {"family": first["id"], "pages": ids})
    qs = []
    for s in ("dev", "test"):
        for i, item in enumerate([x for x in content.QUESTIONS if x["split"] == s], 1):
            qs.append({"id": f"{s}{i:03d}", **item})

    def put(name, obj):
        t = json.dumps(obj, ensure_ascii=False, indent=1) + "\n"
        (a.out / name).write_text(t, encoding="utf-8", newline="\n")
        return hashlib.sha256(t.encode()).hexdigest()

    put("docs.json", docs)
    put("truth.json", truth)
    print("documents", len(docs), "pages", len(truth), "questions", len(qs))
    print("questions.json sha256", put("questions.json", qs))


if __name__ == "__main__":
    main()

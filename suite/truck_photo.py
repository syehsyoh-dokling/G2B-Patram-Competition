"""Draw a whole truck with its number plate, as a camera at the gate would see it. Drawings, not photos: every number is invented, no real vehicle is shown.

Front or rear view, plate in one or two lines (yellow with black letters, as on Indian goods vehicles), and what makes a plate hard to read:
night, rain, a tilted or moved camera, distance, and mud over a part of the number.
"""
from __future__ import annotations

import random

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, S = 1280, 960, 2  # size of the picture; drawn S times larger
BODY = ["#c8641e", "#1f6f8b", "#9c2b2b", "#2f7d4f", "#b58a12", "#5a4a9c"]
TRIM = ["#f2d13c", "#f4f0e4", "#e8542f", "#48b5c4"]
KINDS = ("day", "tilt", "night", "rain", "far", "moved", "mud")


def font(size: int, bold: bool = True):
    for name in (("arialbd.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size * S)
        except OSError:
            continue
    return ImageFont.load_default(size * S)


class Pen:
    def __init__(self, im: Image.Image):
        self.d = ImageDraw.Draw(im)

    def box(self, x0, y0, x1, y1, fill, r=0, line=None, w=2):
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], r * S, fill=fill, outline=line, width=w * S)

    def poly(self, pts, fill, line=None):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=fill, outline=line)

    def dot(self, x, y, r, fill, line=None, w=2):
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=fill, outline=line, width=w * S)

    def text(self, x, y, s, size, fill, bold=True):
        self.d.text((x * S, y * S), s, font=font(size, bold), fill=fill, anchor="mm")


def plate(p: Pen, x: int, y: int, number: str, two_lines: bool) -> tuple:
    """The number plate around (x, y) -> its box."""
    a, b, c, e = number[:2], number[2:4], number[4:-4], number[-4:]
    w, h = (108, 58) if two_lines else (150, 32)
    p.box(x - w, y - h, x + w, y + h, "#f5c518", 6, "#16130c", 4)
    p.text(x - w + 15, y - h + 16, "IND", 9, "#1c3f94")
    if two_lines:
        p.text(x + 4, y - 24, f"{a} {b} {c}", 38, "#12100a")
        p.text(x + 4, y + 27, e, 46, "#12100a")
    else:
        p.text(x + 10, y + 2, f"{a} {b} {c} {e}", 36, "#12100a")
    return x - w, y - h, x + w, y + h


def wheels(p: Pen, xs):
    for x in xs:
        p.box(x - 46, 700, x + 46, 838, "#17181a", 14)
        p.box(x - 30, 716, x + 30, 822, "#26282b", 8)


def front(p: Pen, number: str, two: bool, rng: random.Random) -> tuple:
    body, trim = rng.choice(BODY), rng.choice(TRIM)
    p.box(330, 120, 950, 470, "#6d5a3c", 8, "#40341f")  # load behind the cab
    for k in range(6):
        p.d.line([(345 + 118 * k) * S, 128 * S, (345 + 118 * k) * S, 460 * S], fill="#40341f", width=4 * S)
    wheels(p, (400, 880))
    p.box(340, 230, 940, 770, body, 34, "#1c1c1c", 3)
    p.box(372, 188, 908, 262, trim, 16, "#1c1c1c", 3)
    p.text(640, 226, rng.choice(["GOODS CARRIER", "ALL INDIA PERMIT", "SHRI GANESH"]), 34, "#8a1414")
    p.poly([(388, 290), (892, 290), (916, 470), (364, 470)], "#8fb4c4", "#1c1c1c")
    p.poly([(420, 296), (560, 296), (500, 464), (380, 464)], "#a9c8d4")
    p.box(634, 290, 646, 470, "#2a2a2a")
    for x in (290, 990):  # mirrors
        p.box(x - 20, 330, x + 20, 430, "#222222", 8)
        p.d.line([x * S, 340 * S, (350 if x < 640 else 930) * S, 320 * S], fill="#222222", width=6 * S)
    p.box(360, 490, 920, 508, trim, 4)
    p.box(470, 525, 810, 640, "#23262a", 12, trim, 4)
    for k in range(5):
        p.d.line([482 * S, (544 + 20 * k) * S, 798 * S, (544 + 20 * k) * S], fill="#565c63", width=5 * S)
    for x in (412, 868):
        p.dot(x, 582, 42, "#e9ecdf", "#1c1c1c", 4)
        p.dot(x, 582, 24, "#ffffff")
        p.box(x - 30, 636, x + 30, 654, "#ef8a1d", 5)
    p.box(320, 668, 960, 784, "#d9dde0", 14, "#1c1c1c", 3)
    return plate(p, 640, 727, number, two)


def rear(p: Pen, number: str, two: bool, rng: random.Random) -> tuple:
    body, trim = rng.choice(BODY), rng.choice(TRIM)
    wheels(p, (380, 480, 800, 900))
    p.box(310, 130, 970, 650, body, 10, "#1c1c1c", 4)
    p.box(335, 160, 945, 420, trim, 8, "#1c1c1c", 3)
    for k in range(1, 5):
        p.d.line([(335 + 122 * k) * S, 160 * S, (335 + 122 * k) * S, 420 * S], fill="#1c1c1c", width=3 * S)
    p.text(640, 290, "HORN OK PLEASE", 58, "#8a1414")
    p.box(335, 440, 945, 520, "#f4f0e4", 6, "#1c1c1c", 3)
    p.text(640, 480, rng.choice(["USE DIPPER AT NIGHT", "KEEP DISTANCE", "GOODS CARRIER"]), 36, "#1c3f94")
    for x in (372, 908):
        p.box(x - 32, 545, x + 32, 625, "#8f1717", 8, "#1c1c1c", 3)
        p.dot(x, 566, 14, "#f08a24")
    p.box(300, 650, 980, 700, "#2b2d30", 6)
    return plate(p, 640, 592 if two else 580, number, two)


def draw(number: str, kind: str = "day", seed: int = 0) -> Image.Image:
    """number: MH19DA2278. kind: one of KINDS. The same arguments give the same picture."""
    rng, noise = random.Random(f"{number}{kind}{seed}"), np.random.default_rng(seed * 7 + len(kind))
    im = Image.new("RGB", (W * S, H * S), "#b9d0dc")
    p = Pen(im)
    p.box(0, 0, W, 420, "#c4d6de")
    p.box(0, 330, W, 640, "#cfc4ac")  # wall of the yard
    p.box(0, 640, W, H, "#8b8a86")
    p.poly([(120, H), (400, 640), (880, 640), (1160, H)], "#777672")
    p.box(60, 150, 96, 700, "#e0e0dc", 0, "#555555")
    p.box(1184, 150, 1220, 700, "#e0e0dc", 0, "#555555")
    p.box(1040, 60, 1250, 140, "#1f4d3a", 8)
    p.text(1145, 100, f"GATE {rng.randint(1, 6)}", 34, "#ffffff")
    p.d.ellipse([300 * S, 800 * S, 980 * S, 872 * S], fill="#5f5e5a")
    x0, y0, x1, y1 = (front if rng.random() < 0.6 else rear)(p, number, rng.random() < 0.5, rng)
    if kind == "mud":  # a good part of the number is gone
        cut = rng.uniform(0.35, 0.55)
        for _ in range(90):
            x, y = rng.uniform(x0 + (x1 - x0) * cut, x1 + 6), rng.uniform(y0 - 4, y1 + 4)
            p.dot(x, y, rng.uniform(9, 22), rng.choice(["#5b4630", "#6a5238", "#4d3a27"]))
    im = im.resize((W, H), Image.LANCZOS)
    if kind == "far":
        small = im.resize((round(W * 0.62), round(H * 0.62)), Image.LANCZOS)
        top, im = H - small.height - 120, Image.new("RGB", (W, H), "#c4d6de")
        d = ImageDraw.Draw(im)
        d.rectangle([0, top + round(330 * 0.62), W, H], fill="#cfc4ac")
        d.rectangle([0, top + round(640 * 0.62), W, H], fill="#8b8a86")
        im.paste(small, ((W - small.width) // 2, top))
    if kind in ("tilt", "moved"):
        im = im.rotate(rng.choice([-1, 1]) * rng.uniform(4, 8), Image.BICUBIC, expand=False, fillcolor="#8b8a86")
        k = rng.uniform(0.05, 0.12)
        im = im.transform((W, H), Image.PERSPECTIVE, (1, k, -k * H / 2, 0, 1 + k / 2, -k * H / 8, 0, k / W, ), Image.BICUBIC, fillcolor="#8b8a86")
    if kind == "moved":
        im = im.filter(ImageFilter.Kernel((5, 5), [0] * 10 + [1] * 5 + [0] * 10, 5))
    a = np.asarray(im, dtype=np.float32)
    if kind == "night":
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        light = np.exp(-(((xx - 640) / 420) ** 2 + ((yy - 640) / 330) ** 2))[..., None]
        a = a * (0.16 + 0.75 * light) * np.array([1.0, 0.95, 0.82], dtype=np.float32)
    if kind == "rain":
        a = a * 0.72 + 40
    a += noise.normal(0, 13 if kind == "night" else 5, a.shape).astype(np.float32)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    if kind == "rain":
        d = ImageDraw.Draw(im)
        for _ in range(420):
            x, y, n = rng.randint(0, W), rng.randint(0, H), rng.randint(14, 34)
            d.line([x, y, x - n // 4, y + n], fill="#cfd8dc", width=1)
        im = im.filter(ImageFilter.GaussianBlur(0.8))
    im = ImageEnhance.Contrast(im).enhance(rng.uniform(0.95, 1.08))
    ImageDraw.Draw(im).text((16, H - 30), "DRAWING FOR A SOFTWARE TEST - INVENTED NUMBER", font=ImageFont.load_default(18), fill="#ffffff", stroke_width=1, stroke_fill="#333333")
    return im


def main() -> None:
    import sys
    from pathlib import Path

    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for k, kind in enumerate(KINDS):
        draw(f"MH{11 + k}DA{2278 + 911 * k}", kind, k).save(out / f"{kind}.jpg", quality=85)


if __name__ == "__main__":
    main()

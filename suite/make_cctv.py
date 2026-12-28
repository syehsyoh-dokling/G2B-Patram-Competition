"""Draw short recordings of a gate camera. Drawings, not real recordings: every vehicle and number is invented.

  python suite/make_cctv.py                 the sample of the application (suite/samples/gate_camera.webm)
  python suite/make_cctv.py --test FOLDER   the test set of measure_cctv.py: trucks, and films in which no truck comes
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suite import truck_photo as t  # noqa: E402

W, H, FPS = 1280, 720, 10


def cut(draw) -> Image.Image:
    im = Image.new("RGBA", (t.W * t.S, t.H * t.S), (0, 0, 0, 0))
    draw(t.Pen(im))
    im = im.crop(im.getbbox())
    return im.resize((round(im.width * 700 / im.height), 700), Image.LANCZOS) if im.height > 700 else im


def truck(number: str, rng: random.Random) -> Image.Image:
    return cut(lambda p: t.front(p, number, rng.random() < 0.5, rng))


def car(rng: random.Random) -> Image.Image:
    def draw(p):
        c = rng.choice(["#b9bec4", "#23415f", "#7a1f1f", "#e9e9e6"])
        for x in (460, 820):
            p.box(x - 40, 640, x + 40, 750, "#17181a", 12)
        p.poly([(480, 470), (800, 470), (860, 580), (420, 580)], "#8fb4c4", "#1c1c1c")
        p.box(400, 575, 880, 700, c, 30, "#1c1c1c", 3)
        for x in (455, 825):
            p.dot(x, 625, 26, "#ffffff", "#1c1c1c", 3)
        p.box(560, 640, 720, 676, "#ffffff", 4, "#16130c", 3)
        p.text(640, 660, f"GJ05ZZ{rng.randint(1000, 9999)}", 20, "#12100a")
    return cut(draw)


def person(rng: random.Random) -> Image.Image:
    def draw(p):
        p.dot(640, 300, 34, "#8a5a3c")
        p.box(596, 336, 684, 520, rng.choice(["#2f6fb0", "#d08a2a", "#3f7d4b"]), 18)
        p.box(604, 515, 636, 700, "#2b2d33", 8)
        p.box(644, 515, 676, 700, "#2b2d33", 8)
    return cut(draw)


def yard(gate: int) -> Image.Image:
    im = Image.new("RGB", (W * t.S, H * t.S), "#b9d0dc")
    p = t.Pen(im)
    p.box(0, 150, W, 420, "#cfc4ac")
    p.box(0, 400, W, H, "#8b8a86")
    p.poly([(140, H), (520, 400), (760, 400), (1140, H)], "#777672")
    p.box(150, 40, 180, 470, "#e0e0dc", 0, "#555555")
    p.box(1100, 40, 1130, 470, "#e0e0dc", 0, "#555555")
    p.box(980, 60, 1230, 130, "#1f4d3a", 8)
    p.text(1105, 95, f"GATE {gate}", 34, "#ffffff")
    return im.resize((W, H), Image.LANCZOS)


def film(path: Path, seconds: float, visits: list[dict], began: datetime, view: str = "day", seed: int = 0, gate: int = 1) -> None:
    """visits: {"what": picture, "at": s, "stop": s or None, "size": height when near, "walk": bool}"""
    rng, base = np.random.default_rng(seed), np.asarray(yard(gate), dtype=np.float32)
    grain = rng.normal(0, 3 if view == "night" else 1.5, (H + 64, W + 64, 3)).astype(np.float32)
    out = cv2.VideoWriter(str(path), cv2.CAP_FFMPEG, cv2.VideoWriter_fourcc(*"VP80"), FPS, (W, H))
    for n in range(round(seconds * FPS)):
        now, im = n / FPS, Image.fromarray(base.astype(np.uint8))
        for v in visits:
            s = now - v["at"]
            if s < 0:
                continue
            if v.get("walk"):  # from left to right
                k, x = 1.0, -60 + s * 170
            else:  # from far to near; without a stop it drives on, out of the picture
                k, x = min(1.0, 0.28 + 0.72 * s / 4), W / 2
                if v["stop"] is None:
                    k = 0.28 + 0.24 * s
                elif s > 4 + v["stop"]:
                    x += (s - 4 - v["stop"]) * 420
            size = round(v["size"] * k)
            if size < 20 or x > W + 700 or size > 1500:
                continue
            pic = v["what"].resize((max(1, round(v["what"].width * size / v["what"].height)), size), Image.BILINEAR)
            ground = 420 + (270 * k if not v.get("walk") else 200)
            im.paste(pic, (round(x - pic.width / 2), round(ground - size)), pic)
        a = np.asarray(im, dtype=np.float32)
        if view == "night":
            a = a * np.array([0.42, 0.42, 0.42], dtype=np.float32)
            a = a.mean(axis=2, keepdims=True).repeat(3, axis=2) + 22  # an infrared camera sees no colours
        if view == "rain":
            a = a * 0.75 + 38
        if view == "lamp" and now > seconds / 2:
            a = a * 0.45
        dy, dx = rng.integers(0, 64, 2)
        a = a + grain[dy:dy + H, dx:dx + W]
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        if view == "rain":
            for _ in range(160):
                x, y = int(rng.integers(0, W)), int(rng.integers(0, H))
                d.line([x, y, x - 4, y + 18], fill="#cfd8dc")
        f = t.ImageFont.load_default(26)
        d.text((24, 18), f"{began + timedelta(seconds=now):%Y-%m-%d %H:%M:%S}", font=f, fill="#ffffff", stroke_width=2, stroke_fill="#222222")
        d.text((24, H - 40), "DRAWING FOR A SOFTWARE TEST - INVENTED NUMBERS", font=t.ImageFont.load_default(18), fill="#ffffff", stroke_width=1, stroke_fill="#333333")
        out.write(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR))
    out.release()


def number(rng: random.Random) -> str:
    return f"{rng.choice(['MH', 'GJ', 'RJ', 'KA', 'TN', 'UP', 'DL', 'MP'])}{rng.randint(10, 49)}{''.join(rng.choice('ABCDEFGHJKLMNPRSTUVWXYZ') for _ in range(2))}{rng.randint(1000, 9999)}"


def test_set(folder: Path, part: int = 0, of: int = 1) -> None:
    """16 films with a truck and 12 without one; two of the 16 have two trucks one after the other."""
    folder.mkdir(parents=True, exist_ok=True)
    gold, day = [], datetime(2026, 12, 17, 6, 0)
    for k in range(28):
        if k % of != part:
            continue
        rng = random.Random(9100 + k)
        view, visits, plates, sec = ["day", "night", "rain", "day"][k % 4], [], [], 12.0
        if k < 16:
            plates = [number(rng)]
            what = "truck that drives through" if k % 8 == 7 else "two trucks" if k % 8 == 3 else "truck and a person" if k % 8 == 5 else "truck"
            visits = [{"what": truck(plates[0], rng), "at": 1.5, "stop": None if k % 8 == 7 else 3, "size": rng.randint(520, 600)}]
            if what == "two trucks":
                plates.append(number(rng))
                visits.append({"what": truck(plates[1], rng), "at": 14, "stop": 4, "size": 560})
                sec = 22.0
            if what == "truck and a person":
                visits.insert(0, {"what": person(rng), "at": 1.2, "size": 230, "walk": True})
        else:
            what = ["nobody", "a person", "a car", "a lamp is switched off"][k % 4]
            if what == "a person":
                visits = [{"what": person(rng), "at": 1.5, "size": 240, "walk": True}]
            if what == "a car":
                visits = [{"what": car(rng), "at": 1.5, "stop": 3, "size": 330}]
            if what == "a lamp is switched off":
                view = "lamp"
        name = f"film_{k:02d}.webm"
        film(folder / name, sec, visits, day + timedelta(minutes=17 * k), view, k, 1 + k % 4)
        gold.append({"file": name, "what": what, "view": view, "plates": plates})
        print(name, what, view, flush=True)
    (folder / f"gold_{part}.json").write_text(json.dumps(gold, indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--test", type=Path)
    ap.add_argument("--part", type=int, nargs=2, default=(0, 1), help="0 4 = the first of four parts, to run them at the same time")
    a = ap.parse_args()
    if a.test:
        test_set(a.test, *a.part)
    else:  # the truck of the sample papers, after a person has walked through the gate
        paper = next(json.loads(x) for x in (ROOT / "track1/dispatch/demo/cases.jsonl").read_text(encoding="utf-8").splitlines())["gold"]["eway_bill"]["vehicle_number"]
        r = random.Random(7)
        film(ROOT / "suite" / "samples" / "gate_camera.webm", 20, [{"what": person(r), "at": 1.2, "size": 230, "walk": True}, {"what": truck(paper, r), "at": 9, "stop": 6, "size": 580}], datetime(2026, 12, 11, 8, 51, 40), "day", 7)

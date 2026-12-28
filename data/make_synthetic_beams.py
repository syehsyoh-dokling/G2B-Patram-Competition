"""Generate a labelled, fully synthetic set of beam problems as page images.

Each page shows a printed problem and a small diagram, in mixed units (m/mm, GPa/MPa,
cm^4/mm^4, kN/N, kN/m/N/mm), so the reader has to copy units correctly.
Gold answers come from closed-form textbook formulas, independent of the PyNite
engine the pipeline uses, so engine bugs show up as errors too.

Usage: python data/make_synthetic_beams.py --n 60 --out data/synthetic_beams --seed 7
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

import matplotlib
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

# Pillow's built-in font has no superscript 2 or 4, so cm⁴ printed as an empty box.
# DejaVu Sans comes with matplotlib and draws the same page on every machine.
FONT = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
GLYPHS = set(TTFont(FONT).getBestCmap())

KIND_TARGETS = {
    ("simply_supported", "point"): ["reaction_left", "reaction_right", "max_moment", "max_deflection"],
    ("simply_supported", "udl"): ["reaction_left", "max_moment", "max_deflection"],
    ("cantilever", "point"): ["reaction_left", "max_moment", "max_deflection"],
    ("cantilever", "udl"): ["reaction_left", "max_moment", "max_deflection"],
}
ASK = {
    "reaction_left": ("the vertical reaction at the left support A", "kN"),
    "reaction_right": ("the vertical reaction at the right support B", "kN"),
    "max_moment": ("the maximum bending moment in the beam", "kN·m"),
    "max_deflection": ("the maximum deflection of the beam", "mm"),
}


def closed_form(support, kind, L, E, I, P=None, a=None, w=None):
    """SI in, SI out: reactions N, moment N*m, deflection m."""
    if support == "simply_supported" and kind == "point":
        b = L - a
        RA, RB, M = P * b / L, P * a / L, P * a * b / L
        bb = min(a, b)
        d = P * bb * (L**2 - bb**2) ** 1.5 / (9 * math.sqrt(3) * E * I * L)
    elif support == "simply_supported":
        RA = RB = w * L / 2
        M, d = w * L**2 / 8, 5 * w * L**4 / (384 * E * I)
    elif kind == "point":
        RA, RB, M = P, 0.0, P * a
        d = P * a**2 * (3 * L - a) / (6 * E * I)
    else:
        RA, RB, M, d = w * L, 0.0, w * L**2 / 2, w * L**4 / (8 * E * I)
    return {"reaction_left": RA, "reaction_right": RB, "max_moment": M, "max_deflection": d}


def q(name, value, unit, evidence):
    return {"name": name, "value": value, "unit": unit, "evidence": evidence}


def fmt(v):
    return f"{v:,.0f}" if float(v).is_integer() else f"{v:g}"


def make_item(i: int, rng: random.Random):
    support = rng.choice(["simply_supported", "cantilever"])
    kind = rng.choice(["point", "udl"])
    target = rng.choice(KIND_TARGETS[(support, kind)])
    L = rng.choice([3, 4, 4.5, 5, 6, 7.5, 8])
    if rng.random() < 0.7:  # steel I-section
        E_GPa = rng.choice([200, 205, 210])
        I_cm4 = rng.choice([4870, 8360, 11770, 16270, 23130, 33740])
    else:  # reinforced-concrete rectangle (uncracked), e.g. 300x500 .. 400x700 mm
        E_GPa = rng.choice([25, 30, 33])
        I_cm4 = rng.choice([312500, 540000, 720000, 1143300])

    L_unit = rng.choice(["m", "mm"])
    L_shown = L if L_unit == "m" else L * 1000
    E_unit = rng.choice(["GPa", "MPa", "N/mm²"])
    E_shown = E_GPa if E_unit == "GPa" else E_GPa * 1000
    I_unit = rng.choice(["cm⁴", "mm⁴"])
    I_shown = I_cm4 if I_unit == "cm⁴" else I_cm4 * 10_000

    lines = [f"Problem {i + 1:03d}"]
    sup_text = ("A simply supported beam AB (pin at A, roller at B)" if support == "simply_supported"
                else "A cantilever beam AB, fixed at A and free at B")
    lines.append(f"{sup_text} has a span of {fmt(L_shown)} {L_unit}.")
    lines.append(f"Young's modulus E = {fmt(E_shown)} {E_unit}; second moment of area I = {fmt(I_shown)} {I_unit}.")

    P = a = w = None
    loads = []
    if kind == "point":
        P_kN = rng.choice([10, 15, 20, 25, 30, 40, 50, 60])
        a = rng.choice([x for x in [L * f for f in (0.25, 0.3, 0.4, 0.5, 0.6, 0.75)]])
        if support == "cantilever":
            a = rng.choice([L, L * 0.5, L * 0.75])
        P = P_kN * 1000
        P_unit = rng.choice(["kN", "N"])
        P_shown = P_kN if P_unit == "kN" else P
        a_shown = a if L_unit == "m" else a * 1000
        txt = f"A point load of {fmt(P_shown)} {P_unit} acts at {fmt(round(a_shown, 6))} {L_unit} from A."
        lines.append(txt)
        loads.append({"kind": "point", "magnitude": q("P", P_shown, P_unit, txt),
                      "position": q("a", round(a_shown, 6), L_unit, txt)})
    else:
        w_kNm = rng.choice([5, 8, 10, 12, 15, 20])
        w = w_kNm * 1000
        w_unit = rng.choice(["kN/m", "N/mm"])
        w_shown = w_kNm  # 1 kN/m == 1 N/mm
        txt = f"A uniformly distributed load of {fmt(w_shown)} {w_unit} acts over the full span."
        lines.append(txt)
        loads.append({"kind": "udl", "magnitude": q("w", w_shown, w_unit, txt), "position": None})

    desc, ans_unit = ASK[target]
    question = f"Determine {desc}, in {ans_unit}. Neglect self-weight."
    lines.append(question)

    E = E_GPa * 1e9
    I = I_cm4 * 1e-8
    gold_si = closed_form(support, kind, L, E, I, P, a, w)[target]
    scale = {"kN": 1e-3, "kN·m": 1e-3, "mm": 1e3}[ans_unit]
    answer = gold_si * scale

    gold_read = {
        "task": "beam", "question": question, "target": target, "quantities": [],
        "beam": {"support": support,
                 "length": q("L", L_shown, L_unit, lines[1]),
                 "E": q("E", E_shown, E_unit, lines[2]),
                 "I": q("I", I_shown, I_unit, lines[2]),
                 "loads": loads},
        "answer_unit": ans_unit, "confident": True, "scale": "none",
    }
    return lines, (support, kind, a, L), {"id": f"beam_{i + 1:03d}", "question": question,
                                          "answer": answer, "unit": ans_unit, "gold_read": gold_read}


def render(lines, geom, path: Path):
    support, kind, a, L = geom
    W, H = 1240, 900
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    missing = {c for ln in lines for c in ln if ord(c) not in GLYPHS}
    if missing:
        raise SystemExit(f"the page font cannot draw {sorted(missing)}")
    font = ImageFont.truetype(str(FONT), 24)
    y = 50
    for ln in lines:
        words, cur = ln.split(), ""
        for wd in words:  # wrap
            if d.textlength(cur + " " + wd, font=font) > W - 120:
                d.text((60, y), cur.strip(), fill="black", font=font)
                y += 40
                cur = ""
            cur += " " + wd
        d.text((60, y), cur.strip(), fill="black", font=font)
        y += 52
    # Diagram
    x0, x1, yb = 200, 1040, 700
    d.line([(x0, yb), (x1, yb)], fill="black", width=8)
    if support == "simply_supported":
        d.polygon([(x0, yb + 4), (x0 - 25, yb + 50), (x0 + 25, yb + 50)], outline="black", width=3)
        d.ellipse([(x1 - 20, yb + 8), (x1 + 20, yb + 48)], outline="black", width=3)
    else:
        d.rectangle([(x0 - 30, yb - 80), (x0, yb + 80)], fill="gray")
    d.text((x0 - 10, yb + 60), "A", fill="black", font=font)
    d.text((x1 - 10, yb + 60), "B", fill="black", font=font)
    if kind == "point":
        xp = x0 + (x1 - x0) * a / L
        d.line([(xp, yb - 120), (xp, yb - 10)], fill="black", width=4)
        d.polygon([(xp, yb - 6), (xp - 12, yb - 30), (xp + 12, yb - 30)], fill="black")
    else:
        for k in range(11):
            xp = x0 + (x1 - x0) * k / 10
            d.line([(xp, yb - 70), (xp, yb - 12)], fill="black", width=2)
            d.polygon([(xp, yb - 8), (xp - 7, yb - 22), (xp + 7, yb - 22)], fill="black")
        d.line([(x0, yb - 70), (x1, yb - 70)], fill="black", width=2)
    img.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--out", default="data/synthetic_beams")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    out = Path(args.out)
    (out / "pages").mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    with open(out / "items.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for i in range(args.n):
            lines, geom, item = make_item(i, rng)
            rel = f"pages/{item['id']}.png"
            render(lines, geom, out / rel)
            item["image"] = rel
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"wrote {args.n} items to {out}")


if __name__ == "__main__":
    main()

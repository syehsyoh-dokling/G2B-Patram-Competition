"""Draw invented bank proofs (first page of a passbook, cancelled cheque) to test how Patram reads them.

  python suite/make_passbooks.py        # writes suite/passbooks/ and suite/passbooks_check/; the same pictures every time

Photos of real passbooks on the web show real people and their account numbers, so none is used or stored here. Only the usual arrangement was
looked at: which labels stand where, a customer number (CIF) and a MICR code beside the account number, stamps, Hindi labels.
Every name, bank and number is invented, and every page says so.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "suite" / "passbooks"
FIRMS = ["Konkan Supplies", "Tapti Fasteners", "Neelam Packaging Works", "Shree Ambika Tools", "Verma Paper Mart", "Godavari Castings", "Lotus Electricals", "Anand Rubber Works",
         "Chandra Textiles", "Malwa Pipe Centre"]
BANKS = [("Synthetic Bank", "SYNB"), ("Specimen Gramin Bank", "ZZGB"), ("Namuna Sahakari Bank", "QXNB")]
CITIES = ["Pune", "Nashik", "Indore", "Surat", "Nagpur"]
KINDS = ["clean", "clean", "tilt", "dark", "blur", "stamp", "worn", "far", "masked", "clean"]
FONTS = {"dot": ["cour.ttf", "LiberationMono-Regular.ttf"], "dotb": ["courbd.ttf", "LiberationMono-Bold.ttf"], "sans": ["arial.ttf", "LiberationSans-Regular.ttf"],
         "bold": ["arialbd.ttf", "LiberationSans-Bold.ttf"], "hindi": ["Nirmala.ttc", "NotoSansDevanagari-Regular.ttf"]}


def font(kind: str, size: int):
    for name in FONTS[kind]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def person(rng: random.Random, i: int, layout: str) -> dict:
    bank, code = BANKS[(i + len(layout)) % 3]
    digits = lambda n: str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(n - 1))  # noqa: E731
    return {"account_holder": FIRMS[i], "account_number": digits(rng.choice([11, 14, 15, 16])), "ifsc": f"{code}0{digits(6)}", "cif": digits(11), "micr": digits(9),
            "bank": bank, "branch": f"{rng.choice(CITIES)} Main Road", "phone": "00000 " + digits(5), "opened": f"{rng.randint(1, 28):02d}/0{rng.randint(1, 9)}/20{rng.randint(12, 25)}"}


def passbook(p: dict, shown: str) -> Image.Image:
    """Printed by the machine of the branch: labels with a colon in a typewriter face."""
    im = Image.new("RGB", (1240, 800), "#f7f5ee")
    d = ImageDraw.Draw(im)
    d.text((760, 80), p["bank"], font=font("bold", 40), fill="#20407a")
    d.text((760, 130), "Savings / Current Pass Book", font=font("sans", 22), fill="#20407a")
    rows = [("Branch", p["branch"]), ("Phone No", p["phone"]), ("IFSC Code", p["ifsc"]), ("MICR Code", p["micr"]), ("", ""), ("CIF No", p["cif"]), ("Name", p["account_holder"].upper()),
            ("Account No", shown), ("Address", f"PLOT 00, {p['branch'].upper()}"), ("Mode of Operation", "SELF"), ("Date of Opening", p["opened"])]
    for k, (a, b) in enumerate(rows):
        if a:
            d.text((70, 190 + 46 * k), f"{a:<18}: {b}", font=font("dot", 30), fill="#2b2b33")
    return im


def bilingual(p: dict, shown: str) -> Image.Image:
    """A form with Hindi and English labels, the customer number to the left of the account number, and the round stamp of the branch."""
    im = Image.new("RGB", (1240, 860), "#eef3f7")
    d = ImageDraw.Draw(im)
    d.text((70, 80), "नमूना बैंक", font=font("hindi", 38), fill="#14386b")
    d.text((700, 80), p["bank"], font=font("bold", 38), fill="#14386b")
    d.text((700, 130), f"{p['branch']} Branch", font=font("sans", 24), fill="black")
    d.text((420, 190), "बचत खाता / Pass Book", font=font("hindi", 32), fill="#14386b")
    left = [("नाम / Name", p["account_holder"]), ("पता / Address", f"Plot 00, {p['branch']}"), ("ग्राहक सं. / Customer ID", p["cif"]), ("खाता सं. / Account No.", shown),
            ("आईएफएससी / IFSC", p["ifsc"]), ("एमआईसीआर / MICR", p["micr"]), ("खोलने की तिथि / Opened on", p["opened"])]
    for k, (a, b) in enumerate(left):
        d.text((70, 280 + 68 * k), a, font=font("hindi", 26), fill="#4a5568")
        d.text((470, 280 + 68 * k), b, font=font("dotb", 32), fill="black")
    d.text((930, 780), "Branch Manager", font=font("sans", 22), fill="black")
    return im


def cheque(p: dict, shown: str) -> Image.Image:
    """A cancelled cheque: IFSC in the small line at the top, the account number in a box, the MICR line at the bottom."""
    im = Image.new("RGB", (1400, 640), "#e4eef0")
    d = ImageDraw.Draw(im)
    d.text((60, 60), p["bank"], font=font("bold", 36), fill="#7a1f3d")
    d.text((60, 108), f"{p['branch']}   IFSC: {p['ifsc']}   MICR: {p['micr']}", font=font("sans", 22), fill="black")
    d.text((1040, 70), "D D M M Y Y Y Y", font=font("sans", 26), fill="#555555")
    d.text((60, 190), "Pay", font=font("sans", 26), fill="black")
    d.line((120, 220, 1200, 220), fill="#555555")
    d.text((1210, 190), "Or Bearer", font=font("sans", 22), fill="black")
    d.text((60, 270), "Rupees", font=font("sans", 26), fill="black")
    d.line((160, 300, 1000, 300), fill="#555555")
    d.rectangle((1050, 260, 1330, 320), outline="black", width=2)
    d.text((60, 380), "A/c No.", font=font("sans", 26), fill="black")
    d.rectangle((160, 368, 640, 424), outline="black", width=2)
    d.text((180, 378), shown, font=font("dotb", 34), fill="black")
    d.text((960, 400), f"For {p['account_holder'].upper()}", font=font("bold", 24), fill="black")
    d.text((1000, 500), "Authorised signatory", font=font("sans", 20), fill="black")
    d.text((360, 560), f'"{p["cif"][:6]}" {p["micr"]}: {p["cif"][5:]}" 31', font=font("dotb", 30), fill="black")
    c = Image.new("RGBA", (760, 150), (0, 0, 0, 0))
    ImageDraw.Draw(c).text((10, 10), "CANCELLED", font=font("bold", 110), fill=(150, 20, 20, 110))
    c = c.rotate(14, expand=True)
    im.paste(c, (320, 120), c)
    return im


def spoil(im: Image.Image, kind: str, rng: random.Random, box: tuple[int, int]) -> Image.Image:
    """What a phone does to a page. box: where the account number stands."""
    if kind == "stamp":  # the round stamp of the branch touches the number
        s = Image.new("RGBA", (230, 230), (0, 0, 0, 0))
        d = ImageDraw.Draw(s)
        d.ellipse((5, 5, 225, 225), outline=(60, 50, 150, 170), width=6)
        d.ellipse((40, 40, 190, 190), outline=(60, 50, 150, 170), width=3)
        d.text((62, 98), "SPECIMEN", font=font("bold", 21), fill=(60, 50, 150, 190))
        im.paste(s, (box[0] + 60, box[1] - 90), s)
    if kind == "worn":
        n = np.asarray(im).astype(float)
        r = np.random.default_rng(rng.randint(0, 9999))
        n = 238 - (238 - n) * (0.45 + 0.25 * r.random(n.shape[:2])[..., None])
        im = Image.fromarray(np.clip(n, 0, 255).astype("uint8"))
    table = Image.new("RGB", (im.width + 160, im.height + 160), "#6b5744")
    table.paste(im, (80, 80))
    if kind in ("tilt", "dark", "far"):
        table = table.rotate(rng.choice([-6, -4, 4, 6]), expand=True, fillcolor="#6b5744", resample=Image.BICUBIC)
    if kind == "dark":
        table = ImageEnhance.Contrast(ImageEnhance.Brightness(table).enhance(0.38)).enhance(0.8)
    if kind == "blur":
        table = table.filter(ImageFilter.GaussianBlur(2.6))
    if kind == "far":
        table = table.resize((table.width // 2, table.height // 2), Image.LANCZOS)
    return table


def main(out: Path = OUT, seed: int = 41) -> None:
    out.mkdir(exist_ok=True)
    rng, truth = random.Random(seed), []
    for layout, draw, box in (("passbook", passbook, (455, 512)), ("bilingual", bilingual, (470, 484)), ("cheque", cheque, (180, 378))):
        for i, kind in enumerate(KINDS):
            p = person(rng, i, layout)
            if seed != 41:
                p["account_holder"] = rng.choice(["Sahyadri", "Vindhya", "Kaveri", "Deccan", "Narmada"]) + " " + rng.choice(["Traders", "Engineering", "Agro", "Plastics", "Timber Mart"])
            elif (layout, i) == ("passbook", 0):  # the supplier of the first sample truck, with the account already saved for it
                p.update(account_number="990200117284821", ifsc="SYNB0004208", bank="Synthetic Bank")
            elif (layout, i) == ("cheque", 0):  # the account that sample invoice_4 asks for, but it belongs to somebody else
                p.update(account_number="880100553190467", ifsc="SYNB0007731", bank="Synthetic Bank", account_holder="R K Traders")
            shown = "X" * (len(p["account_number"]) - 4) + p["account_number"][-4:] if kind == "masked" else p["account_number"]
            page = draw(p, shown)
            ImageDraw.Draw(page).rectangle((0, 0, page.width, 44), fill="#ffedd2")
            ImageDraw.Draw(page).text((page.width // 2, 22), "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT - FOR TESTING ONLY", font=font("sans", 22), fill="#9a5b13", anchor="mm")
            name = f"{layout}_{i:02d}_{kind}.jpg"
            spoil(page, kind, rng, box).save(out / name, quality=85)
            truth.append({"file": name, "layout": layout, "kind": kind, **{k: p[k] for k in ("account_holder", "account_number", "ifsc", "cif", "micr")}, "readable": kind != "masked"})
    (out / "truth.json").write_text(json.dumps(truth, indent=1), encoding="utf-8", newline="\n")
    print(len(truth), "pictures")


if __name__ == "__main__":
    main()
    main(ROOT / "suite" / "passbooks_check", 77)  # the final test: other names, numbers and angles, drawn after the way of reading was fixed

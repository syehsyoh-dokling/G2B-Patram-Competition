"""Pages to print and photograph: 10 trucks (30 sheets), 10 invoices, 3 empty bills to fill in by hand. All data is invented.

The expected results are written here, before anything is printed. Every sheet has a short number at the bottom (T03-2, F07, H01) to match photo and case.

Usage: python paper/make_paper.py --pdf ../CETAK
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "track3"), str(HERE.parent / "track1"), str(HERE.parent / "track1" / "dispatch")]
import make_cases as mc  # noqa: E402
import make_rates as mr  # noqa: E402

CLEAN = ("clean", "clean", "clean")
TRUCKS = [("GO", "", False), ("GO", "last_valid_day", False), ("GO", "exact_200", True), ("GO", "harmless_stamp", False), ("GO", "", False),
          ("HOLD", "vehicle_digit", False), ("HOLD", "expired", False), ("HOLD", "value", False), ("PERSON", "altered_vehicle", False), ("PERSON", "blank_bill_no", True)]
INVOICES = [None] * 6 + ["item_rate", "R3", "R8", "R1"]
BY_HAND = [None, None, "R8"]
F = lambda size, name="arial.ttf": ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)  # noqa: E731


def number(img: Image.Image, text: str) -> Image.Image:
    img = img.convert("RGB")
    ImageDraw.Draw(img).text((img.width - 20, img.height - 14), text, font=F(22), fill=(110, 110, 110), anchor="rb")
    return img


def trucks() -> tuple[list, list]:
    mc.HERE = HERE  # make() writes below its own folder
    mc.make("trucks", [(o, w, CLEAN, h) for o, w, h in TRUCKS], 261225)
    rows = [json.loads(x) for x in (HERE / "trucks" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    pages = []
    for i, r in enumerate(rows, 1):
        for k, f in enumerate(r["files"].values(), 1):
            pages.append(number(Image.open(HERE / "trucks" / f), f"T{i:02d}-{k}"))
    return pages, rows


def right(fault, rng) -> dict:
    for _ in range(500):
        g = mr.build(fault, rng)
        res = mr.mi.rules.check(g, today=mr.mi.CHECK_DATE)
        if (res["decision"], res["failed_rules"]) == ("FLAG" if fault else "APPROVE", mr.RULE[fault]):
            return g
    raise SystemExit(f"could not build {fault}")


def invoices(rng) -> tuple[list, list]:
    pages, rows, tmp = [], [], HERE / "tmp.png"
    for i, fault in enumerate(rng.sample(INVOICES, len(INVOICES)), 1):
        g = right(fault, rng)
        mr.draw({"printed": g}, {}, tmp, rng)
        with Image.open(tmp) as im:
            pages.append(number(im, f"F{i:02d}"))
        rows.append({"case_id": f"F{i:02d}", "expected_decision": "FLAG" if fault else "APPROVE", "expected_failed_rules": mr.RULE[fault], "gold_fields": g})
    tmp.unlink()
    return pages, rows


def by_hand(rng) -> tuple[list, list, list]:
    """An empty bill form per case, and one sheet with what to write into it."""
    forms, sheets, rows = [], [], []
    for i, fault in enumerate(BY_HAND, 1):
        g = right(fault, rng)
        while len(g["line_items"]) > 3:
            g = right(fault, rng)
        name = f"H{i:02d}"
        img = Image.new("RGB", (1240, 1754), "white")
        d = ImageDraw.Draw(img)
        d.text((620, 60), "TAX INVOICE", font=F(44), fill="black", anchor="ma")
        y = 150
        for label in ("Invoice No.", "Date", "Seller", "Seller GSTIN", "Buyer", "Buyer GSTIN", "Place of supply (state code)"):
            d.text((60, y), label, font=F(28), fill="black")
            d.line([440, y + 38, 1180, y + 38], fill=(90, 90, 90), width=2)
            y += 68
        xs, y = [60, 500, 640, 780, 960, 1180], y + 10
        for r in range(4):
            for a, b in zip(xs, xs[1:]):
                d.rectangle([a, y, b, y + 76], outline="black", width=2)
            if r == 0:
                for x, t in zip(xs, ("Item", "HSN", "Qty", "Price", "GST % and amount")):
                    d.text((x + 8, y + 24), t, font=F(24), fill="black")
            y += 76
        y += 30
        for label in ("Taxable value", "CGST", "SGST", "IGST", "Round off", "Grand total"):
            d.text((560, y), label, font=F(28), fill="black")
            d.line([800, y + 38, 1180, y + 38], fill=(90, 90, 90), width=2)
            y += 68
        d.text((620, 1690), "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT - FOR TESTING ONLY", font=F(22), fill=(150, 60, 0), anchor="mm")
        forms.append(number(img, name))
        m = mr.mi.money
        lines = [f"{name}: write these values into the form {name}, exactly as they stand here" + (" (the total is wrong on purpose)" if fault else ""), "",
                 f"Invoice No.: {g['invoice_number']}", f"Date: {date.fromisoformat(g['invoice_date']).strftime('%d/%m/%Y')}", f"Seller: {g['supplier_name']}",
                 f"Seller GSTIN: {g['supplier_gstin']}", f"Buyer: {g['buyer_name']}", f"Buyer GSTIN: {g['buyer_gstin'] or 'Unregistered'}",
                 f"Place of supply: {g['place_of_supply_state_code']}", ""]
        for k, x in enumerate(g["line_items"], 1):
            lines += [f"Row {k}: {x['description'].replace(' (synthetic)', '')} | HSN {x['hsn']} | Qty {x['quantity']:g} | Price {m(x['rate'])}", f"           GST {x['gst_rate_percent']:g}% | Amount {m(x['amount'])}"]
        lines += ["", *(f"{t}: {m(g[k])}" for t, k in (("Taxable value", "taxable_value"), ("CGST", "cgst"), ("SGST", "sgst"), ("IGST", "igst"), ("Round off", "round_off"), ("Grand total", "grand_total")))]
        img = Image.new("RGB", (1240, 1754), "white")
        d = ImageDraw.Draw(img)
        for k, t in enumerate(lines):
            d.text((60, 70 + 52 * k), t, font=F(26), fill="black")
        sheets.append(img)
        rows.append({"case_id": name, "expected_decision": "FLAG" if fault else "APPROVE", "expected_failed_rules": mr.RULE[fault], "gold_fields": g})
    return forms, sheets, rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default="../CETAK")
    a = ap.parse_args()
    out, rng = Path(a.pdf), random.Random(261226)
    out.mkdir(parents=True, exist_ok=True)
    t, _ = trucks()
    f, rows = invoices(rng)
    forms, sheets, more = by_hand(rng)
    with open(HERE / "invoices.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows + more)
    for name, pages in (("1_surat_truk", t), ("2_faktur", f), ("3_formulir_tulis_tangan", forms), ("4_isi_formulir", sheets)):
        pages[0].save(out / f"{name}.pdf", save_all=True, append_images=pages[1:], resolution=150, quality=90)
        print(name, len(pages), "pages")


if __name__ == "__main__":
    main()

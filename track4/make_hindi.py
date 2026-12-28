"""Bills of small shops with Hindi on them, for Track 4. Every value is invented; the labels come from the generator, not from a model.

  python track4/make_hindi.py --out track4/hindi_dev --seed 26121 --pages 12       pages to write the program with
  python track4/make_hindi.py --out track4/hindi --seed 261226                     40 test pages, read once after the code is frozen
  python track4/make_hindi.py --out track4/hindi3 --seed 271226 --pages 60 --names new     the test of version 6

  layout    print  all labels, names and goods in Hindi       two   Hindi and English labels, English names
            book   a printed bill book filled in with a handwriting font (not real handwriting)      slip  a narrow till slip
  digits    one page in five prints dates and amounts with Devanagari digits
  condition clean, blur, skew, photocopy, phone (seen at an angle, uneven light)

The browser Edge draws the pages, because the picture library joins Hindi letters wrongly.
"""
from __future__ import annotations

import argparse
import html
import json
import random
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

import engine as E

import make_stress as ms  # noqa: E402  (track3/, found through engine.py)

mi = ms.mi
MONTHS = "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()
STATES = {"27": "महाराष्ट्र", "29": "कर्नाटक", "07": "दिल्ली", "33": "तमिलनाडु", "09": "उत्तर प्रदेश", "24": "गुजरात", "08": "राजस्थान", "19": "पश्चिम बंगाल", "36": "तेलंगाना", "32": "केरल", "23": "मध्य प्रदेश", "10": "बिहार", "03": "पंजाब", "06": "हरियाणा"}
SHOPS = ["शारदा किराना भंडार", "गणेश ट्रेडर्स", "लक्ष्मी जनरल स्टोर", "अन्नपूर्णा थोक विक्रेता", "श्री बालाजी एजेंसी", "नर्मदा सप्लायर्स", "विंध्य मसाला उद्योग", "कावेरी अनाज भंडार", "प्रकाश स्टेशनरी मार्ट", "मालवा तेल मिल"]
BUYERS = ["मोहन किराना, इंदौर", "सुविधा स्टोर, भोपाल", "आशा जनरल स्टोर, जयपुर", "नया बाज़ार, पटना"]
NEW_SHOPS = ["रामदेव किराना स्टोर", "सरस्वती पुस्तक भंडार", "जय अंबे ट्रेडिंग कंपनी", "चंद्रा एंटरप्राइजेज", "भारत अनाज मंडी", "गुप्ता जनरल सप्लाई", "हिमालय ड्राई फ्रूट्स", "संतोष घी भंडार", "नवदुर्गा थोक बाज़ार", "पटेल मसाला केंद्र"]
NEW_BUYERS = ["राधा किराना, नागपुर", "विकास प्रोविज़न, लखनऊ", "अमृत जनरल स्टोर, उदयपुर", "ज्योति मार्ट, रांची"]
GOODS = [("बासमती चावल 25 किलो", "1006"), ("सरसों का तेल 15 लीटर", "1514"), ("अरहर दाल 30 किलो", "0713"), ("चीनी 50 किलो", "1701"), ("चाय पत्ती 5 किलो", "0902"), ("नहाने का साबुन, 72 नग", "3401"),
         ("हल्दी पाउडर 10 किलो", "0910"), ("कॉपी 172 पेज, 12 नग", "4820"), ("बिस्कुट पेटी", "1905"), ("डिटर्जेंट पाउडर 25 किलो", "3402"), ("गेहूँ आटा 50 किलो", "1101"), ("अगरबत्ती पैकेट", "3307")]
LABEL = {  # Hindi, English
    "title": ("कर बीजक", "TAX INVOICE"), "number": ("बीजक संख्या", "Bill No."), "date": ("दिनांक", "Date"), "gstin": ("जीएसटीआईएन", "GSTIN"), "buyer": ("ग्राहक का नाम", "Billed to"), "place": ("आपूर्ति का स्थान", "Place of supply"),
    "sl": ("क्र.", "Sl"), "goods": ("माल का विवरण", "Goods"), "hsn": ("एचएसएन", "HSN"), "qty": ("मात्रा", "Qty"), "price": ("दर", "Rate"), "amount": ("राशि", "Amount"), "gst": ("जीएसटी %", "GST %"),
    "taxable_value": ("कर योग्य मूल्य", "Taxable value"), "cgst": ("सीजीएसटी", "CGST"), "sgst": ("एसजीएसटी", "SGST"), "igst": ("आईजीएसटी", "IGST"), "round_off": ("पूर्णांकन", "Round off"), "grand_total": ("कुल राशि ₹", "Grand total ₹")}
MARK = "नमूना, असली दस्तावेज़ नहीं / SYNTHETIC SAMPLE - NOT A REAL DOCUMENT"
HAND = ["'Segoe Print'", "'Ink Free'", "'Lucida Handwriting'"]
LAYOUTS, CONDITIONS = ["print", "two", "book", "slip"], ["clean", "phone", "skew", "blur", "photocopy"]
FAULTS = [["R1"], ["R8_total"], ["R3"], ["R6"], ["smudge"], ["R3"], ["R8_total"], ["R4"], ["R1"], ["smudge"], ["R6"], ["R3"], ["R8_total"]]


def build(k: int, fault: list[str], rng: random.Random) -> dict:
    page = {"page": "smudge"} if fault == ["smudge"] else {}
    spec = dict(persona=rng.choice(["kirana", "msme", "school", "fpo"]), rate=rng.choice([5, 5, 18]), inter=k % 4 == 3, lines=rng.randint(1, 5), faults=[] if page else fault, **page)
    want = mi.expected(spec)
    for _ in range(500):
        c = mi.build(spec, rng)
        r = mi.rules.check(c["gold"], today=mi.CHECK_DATE)
        if (r["decision"], sorted(r["failed_rules"])) == want:
            break
    else:
        raise SystemExit(f"could not build {spec}")
    name, goods = rng.choice(SHOPS), rng.sample(GOODS, len(c["printed"]["line_items"]))
    for x in (c["printed"], c["gold"]):
        x["supplier_name"], x["buyer_name"], x["document_title"] = name, BUYERS[k % len(BUYERS)], "कर बीजक"
        for li, (what, hsn) in zip(x["line_items"], goods):
            li.update(description=what, hsn=hsn)
    return {**c, "decision": want[0], "failed": want[1]}


def page(c: dict, layout: str, deva: bool, rng: random.Random) -> tuple[str, int, int]:
    """-> HTML, width, height"""
    p, two, W, H = c["printed"], layout == "two", *((620, 1500) if layout == "slip" else (1240, 1754))
    if two:
        for x in (c["printed"], c["gold"]):
            x["supplier_name"], x["buyer_name"], x["document_title"] = rng.choice(mi.SUPPLIER_NAMES), "Sample Kirana Shop", "TAX INVOICE"
        c["gold"]["supplier_name"] = p["supplier_name"]
    lab = lambda k: f"{LABEL[k][0]} / {LABEL[k][1]}" if two else LABEL[k][0]  # noqa: E731
    digits = lambda s: str(s).translate({48 + i: 0x966 + i for i in range(10)}) if deva else str(s)  # noqa: E731
    val = lambda s: f"<b class=v>{html.escape(str(s))}</b>"  # noqa: E731
    money = lambda x: val(digits(mi.money(x)))  # noqa: E731
    d = date.fromisoformat(p["invoice_date"])
    day = rng.choice([f"{d:%d/%m/%Y}", f"{d:%d-%m-%Y}", f"{d.day} {MONTHS[d.month - 1]} {d.year}" if not two else f"{d:%d.%m.%Y}"])
    st, r, own = p["place_of_supply_state_code"], p["gst_rate_percent"], rng.random() < 0.5
    cols = ["sl", "goods", "hsn", "qty", "price", *(["gst"] if own else []), "amount"]
    if layout == "slip":
        cols = [x for x in cols if x not in ("sl", "hsn")]
    cell = {"sl": lambda i, x: val(i), "goods": lambda i, x: val(x["description"]), "hsn": lambda i, x: val(x["hsn"]), "qty": lambda i, x: val(digits(f"{x['quantity']:g}")), "price": lambda i, x: money(x["rate"]),
            "gst": lambda i, x: val(f"{r:g}"), "amount": lambda i, x: money(x["amount"])}
    rows = "".join("<tr>" + "".join(f"<td class={k}>{cell[k](i, x)}</td>" for k in cols) + "</tr>" for i, x in enumerate(p["line_items"], 1))
    rate = lambda x: "" if own else f" {x:g}%"  # noqa: E731
    sums = [("taxable_value", "")] + ([("igst", rate(r))] if p["igst"] else [("cgst", rate(r / 2)), ("sgst", rate(r / 2))]) + [("round_off", ""), ("grand_total", "")]
    smudge = c["decision"] == "REVIEW"
    total = "".join(f"<tr class={k}><td>{lab(k)}{more}</td><td class=amount>{'<i class=blot></i>' if smudge and k == 'grand_total' else ''}{money(p[k])}</td></tr>" for k, more in sums)
    hand = f"font-family:{rng.choice(HAND)},'Nirmala UI';font-weight:400;color:#1b2a7a" if layout == "book" else "font-weight:400"
    size = 21 if layout == "slip" else 25
    css = f"""body{{margin:0;width:{W}px;height:{H}px;background:{'#fbf6e6' if layout == 'book' else '#fff'};font:{size}px/1.5 {"Consolas,'Nirmala UI'" if layout == 'slip' else "'Nirmala UI'"};color:#111}}
main{{padding:{24 if layout == 'slip' else 60}px}}h1{{font-size:{size + 15}px;margin:0;text-align:center}}h2{{font-size:{size + 9}px;margin:.3em 0 0;text-align:center}}.v{{{hand}}}
table{{border-collapse:collapse;width:100%;margin-top:22px}}.goods_ td,.goods_ th{{border:{'0;border-bottom:1px dashed #555' if layout == 'slip' else '1px solid #333'};padding:6px 8px;text-align:left}}td.qty,td.price,td.amount,td.gst{{text-align:right!important;white-space:nowrap}}
.sums{{width:{'100%' if layout == 'slip' else '56%'};margin-left:auto}}.sums td{{padding:4px 8px;position:relative}}.grand_total td{{border-top:2px solid #222;font-size:{size + 5}px}}.two{{display:flex;justify-content:space-between;gap:20px;margin-top:18px{';display:block' if layout == 'slip' else ''}}}
.blot{{position:absolute;inset:-6px -8px;background:#2b2b33;border-radius:42% 55% 48% 60%;filter:blur(1px)}}footer{{position:absolute;top:{H - 60}px;width:{W}px;text-align:center;font-size:17px;color:#965014}}"""
    body = f"""<main><h1>{lab('title')}</h1><h2>{html.escape(p['supplier_name'])}</h2><div style="text-align:center">{lab('gstin')}: {val(p['supplier_gstin'])}</div>
<div class=two><div>{lab('number')}: {val(p['invoice_number'])}</div><div>{lab('date')}: {val(digits(day))}</div></div>
<div class=two><div>{lab('buyer')}: {val(p['buyer_name'])}<br>{lab('gstin')}: {val(p['buyer_gstin'])}</div><div>{lab('place')}: {val(st)} {STATES.get(st, '') if not two else mi.STATES[st]}</div></div>
<table class=goods_><tr>{''.join(f'<th>{lab(k)}</th>' for k in cols)}</tr>{rows}</table><table class=sums>{total}</table></main><footer>{MARK}</footer>"""
    return f"<!doctype html><meta charset=utf-8><style>{css}</style><body>{body}", W, H


def shoot(text: str, W: int, H: int) -> Image.Image:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        src = Path(tmp) / "a.html"
        src.write_text(text, encoding="utf-8", newline="\n")
        edge = next(x for x in (Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"), Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe")) if x.exists())
        subprocess.run([str(edge), "--headless", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/profile", f"--window-size={W},{H}", f"--screenshot={tmp}/a.png", src.as_uri()], check=True, capture_output=True, timeout=90)
        return Image.open(Path(tmp) / "a.png").convert("RGB").copy()


def damage(img: Image.Image, how: str, rng: random.Random, nprng) -> Image.Image:
    if how == "blur":
        return img.filter(ImageFilter.GaussianBlur(1.6))
    if how == "skew":
        return img.rotate(rng.choice([-1, 1]) * rng.uniform(3, 6), resample=Image.BICUBIC, expand=True, fillcolor=(240, 240, 235))
    if how == "photocopy":
        return ms.photocopy(img, nprng)
    if how == "phone":
        w, h = img.size
        e = lambda s: rng.uniform(0.01, 0.06) * s  # noqa: E731
        img = img.transform((w, h), Image.QUAD, (-e(w), -e(h), -e(w), h + e(h), w + e(w), h + e(h), w + e(w), -e(h)), Image.BICUBIC, fillcolor=(96, 82, 70))
        light = np.linspace(rng.uniform(0.62, 0.8), 1.0, w)[None, :, None] * np.linspace(1.0, rng.uniform(0.8, 0.95), h)[:, None, None]
        a = np.asarray(img).astype(float) * light + nprng.normal(0, 5, (h, w, 1))
        return Image.fromarray(np.clip(a, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.7))
    return img


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--pages", type=int, default=40)
    ap.add_argument("--names", choices=["first", "new"], default="first", help="new: shops and buyers that were never used while the program was written")
    a = ap.parse_args()
    if a.names == "new":
        SHOPS[:], BUYERS[:] = NEW_SHOPS, NEW_BUYERS
    out, rng = Path(a.out), random.Random(a.seed)
    (out / "pages").mkdir(parents=True, exist_ok=True)
    plan = [FAULTS[i % len(FAULTS)] if i < round(a.pages * 13 / 40) else [] for i in range(a.pages)]
    rng.shuffle(plan)
    jobs, rows = [], []
    for k, fault in enumerate(plan):
        c, layout, how, deva = build(k, fault, rng), LAYOUTS[k % 4], CONDITIONS[k // 4 % 5], k % 5 == 2
        jobs.append((*page(c, layout, deva, rng), how, k))
        rows.append({"case_id": f"hi_{k + 1:03d}", "condition": how, "layout": layout, "digits": "devanagari" if deva else "latin", "image": f"pages/hi_{k + 1:03d}.jpg", "plan": "+".join(fault) or "clean",
                     "expected_decision": c["decision"], "expected_failed_rules": c["failed"], "gold_fields": c["gold"]})

    def draw(j):
        text, W, H, how, k = j
        damage(shoot(text, W, H), how, random.Random(f"{a.seed}|{k}"), np.random.default_rng([a.seed, k])).save(out / rows[k]["image"], quality=80)

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(draw, jobs))
    (out / "cases.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)} pages in {out}; {sum(bool(p) for p in plan)} with an error or an unreadable part")


if __name__ == "__main__":
    main()

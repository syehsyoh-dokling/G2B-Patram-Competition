"""Draws papers for the archive: the sample archive of the demo, and the cases for measure_archive.py. Every name, number and price is invented.

  python suite/make_archive.py              suite/samples/archive/: one supplier with a contract, memos and old papers
  python suite/make_archive.py --answers    runs them once through the real application with the hosted Patram and saves the answers for the demo
  python suite/make_archive.py --outside    suite/samples/outside/: a mailbox and an office folder with papers that are not in the archive; --outside --answers saves the answers
  python suite/make_archive.py --cases      suite/archive_cases/{dev,test,final}/: price papers and what must come out
"""
from __future__ import annotations

import html
import json
import random
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track1" / "dispatch"), str(ROOT)]
SAMPLES, CASES = ROOT / "suite" / "samples" / "archive", ROOT / "suite" / "archive_cases"
W, H, EDGE = 1240, 1754, 90
MARK = "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT"
MONTHS_HI = "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()


def font(size: int, bold=False):
    return ImageFont.truetype(f"C:/Windows/Fonts/{'arialbd' if bold else 'arial'}.ttf", size)


def hindi_page(blocks: list[tuple]) -> Image.Image:
    """The picture library joins Hindi letters wrongly, so a browser (Edge) draws these pages."""
    body = "".join(f"<div style='height:{x}px'></div>" if k == "gap" else f"<{k}>{html.escape(x)}</{k}>" for k, x in blocks)
    style = f"body{{margin:0;width:{W}px;height:{H}px;background:#fff;font:26px/40px 'Nirmala UI'}}main{{padding:56px {EDGE}px}}h{{display:block;font-size:38px;line-height:54px;font-weight:700;margin-bottom:16px}}p{{margin:0 0 16px}}i{{display:block;background:#ffeccd;color:#965014;font:20px/44px Arial;text-align:center}}"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        (Path(tmp) / "a.html").write_text(f"<!doctype html><meta charset=utf-8><style>{style}</style><body><i>{MARK}</i><main>{body}</main>", encoding="utf-8")
        edge = next(x for x in (Path(r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"), Path(r"C:/Program Files/Microsoft/Edge/Application/msedge.exe")) if x.exists())
        subprocess.run([str(edge), "--headless", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/profile", f"--window-size={W},{H}", f"--screenshot={tmp}/a.png", (Path(tmp) / "a.html").as_uri()], check=True, capture_output=True, timeout=60)
        return Image.open(Path(tmp) / "a.png").convert("RGB").copy()


def page(blocks: list[tuple]) -> Image.Image:
    """blocks: ("h", text), ("p", text), ("t", [rows]), ("gap", pixels)"""
    if any("\u0900" <= ch <= "\u097f" for k, x in blocks if isinstance(x, str) for ch in x):
        return hindi_page(blocks)
    img = Image.new("RGB", (W, H), "white")
    d, y = ImageDraw.Draw(img), 100
    d.rectangle((0, 0, W, 44), fill=(255, 236, 205))
    d.text((W // 2, 22), MARK, font=font(20), fill=(150, 80, 20), anchor="mm")
    for kind, x in blocks:
        if kind == "gap":
            y += x
        elif kind == "t":
            n = len(x[0])
            wide = [(W - 2 * EDGE) * (0.42 if c == 0 else 0.58 / (n - 1)) for c in range(n)]
            for r, row in enumerate(x):
                left = EDGE
                for c, cell in enumerate(row):
                    d.rectangle((left, y, left + wide[c], y + 52), outline="black", width=2)
                    d.text((left + 12, y + 13), str(cell), font=font(24, r == 0), fill="black")
                    left += wide[c]
                y += 52
            y += 24
        else:
            f, line = font(38 if kind == "h" else 26, kind == "h"), ""
            for w in x.split() + [None]:
                if w is None or d.textlength(f"{line} {w}", font=f) > W - 2 * EDGE:
                    d.text((EDGE, y), line, font=f, fill="black")
                    y += 54 if kind == "h" else 40
                    line = w or ""
                else:
                    line = f"{line} {w}".strip()
            y += 16
    return img


def money(x: float) -> str:
    from make_cases import rupees

    return rupees(x)


def say_day(d: date, style: int = 0) -> str:
    return [f"{d.day} {d:%B %Y}", f"{d:%d/%m/%Y}", f"{d:%d.%m.%Y}"][style]


def hindi_day(d: date) -> str:
    return f"{d.day} {MONTHS_HI[d.month - 1]} {d.year}"


# ---------------------------------------------------------------- the sample archive
def samples() -> None:
    home = SAMPLES / "Suppliers" / "Konkan Supplies 27ZZZFX4208G6ZD"
    head = [("h", "Konkan Supplies"), ("p", "Plot 14, Industrial Area, Maharashtra (27). GSTIN 27ZZZFX4208G6ZD")]

    def save(folder: Path, name: str, *pages: Image.Image) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        if name.endswith(".pdf"):
            pages[0].save(folder / name, save_all=True, append_images=pages[1:], resolution=150, quality=88)
        else:
            pages[0].save(folder / name, quality=88)

    save(home / "Contracts", "Supply contract KS-TW-2026-04.pdf",
         page([("h", "SUPPLY CONTRACT No. KS/TW/2026/04"), ("p", "Date: 25 March 2026"), ("p", "Seller: Konkan Supplies, GSTIN 27ZZZFX4208G6ZD"), ("p", "Buyer: Tapti Wholesale, GSTIN 24ZZZFJ9904E4ZQ"),
               ("p", "1. This contract runs from 1 April 2026 to 31 March 2027."), ("p", "2. The seller delivers the goods of page 2 to the warehouse of the buyer in Surat."), ("p", "3. A change of price needs a written memo of the seller, sent at least seven days before its first day.")]),
         page([("h", "Prices"), ("p", "Contract KS/TW/2026/04, page 2. Prices in rupees for one package, before GST."),
               ("t", [["Article", "HSN", "Unit", "Price (Rs)"], ["Steel fasteners", "7318", "package", money(3313.64)], ["Anchor bolts M12", "7318", "package", money(4120.00)], ["Galvanised wire", "7217", "roll", money(1865.50)]]),
               ("p", "4. The prices include packing. Freight is paid by the buyer.")]),
         page([("h", "Delivery, payment and complaints"), ("p", "Contract KS/TW/2026/04, page 3."), ("p", "5. The buyer pays within 30 days after the goods were accepted."), ("p", "6. Packages that arrive damaged are reported within 48 hours, with photos. The seller replaces them at no cost."),
               ("p", "7. For a delivery that comes late the seller gives a credit of 1.5 per cent of its value for each full week, at most 6 per cent."), ("p", "Signed for the seller and the buyer (synthetic)")]))
    save(home / "Price memos", "Price memo 2026-12.jpg",
         page([*head, ("gap", 20), ("h", "PRICE MEMO No. KS/PM/31"), ("p", "Date: 1 December 2026"), ("p", "To: Tapti Wholesale"), ("p", "Steel has become cheaper. From 10 December 2026 we charge for steel fasteners (HSN 7318) Rs 2,450.00 for one package instead of Rs 3,313.64."),
               ("p", "All other prices of contract KS/TW/2026/04 stay as they are."), ("gap", 40), ("p", "Konkan Supplies, sales desk (synthetic)")]))
    save(home / "Old papers" / "2025", "Price memo 2025-06.jpg",
         page([*head, ("gap", 20), ("h", "PRICE MEMO No. KS/PM/12"), ("p", "Date: 2 June 2025"), ("p", "From 15 June 2025 the price of steel fasteners is Rs 3,090.00 for one package."), ("p", "This memo ends on 31 March 2026.")]))
    save(SAMPLES / "General" / "Gate rules", "Unloading rules 2026.jpg",
         page([("h", "Tapti Wholesale"), ("p", "Notice TW/GATE/14 of 1 December 2026"), ("h", "Unloading at Gate 2"), ("p", "1. Trucks are unloaded from 07:30 to 18:15, Monday to Saturday."), ("p", "2. A truck that waits longer than 5 hours is paid Rs 1,150 for each further hour."), ("p", "3. Helmets and safety shoes are needed inside the gate.")]))
    save(SAMPLES / "General" / "Freight", "Freight notice (Hindi).jpg",
         page([("h", "ताप्ती होलसेल"), ("p", "सूचना क्रमांक TW/FR/22, दिनांक 5 दिसंबर 2026"), ("h", "डीज़ल महंगा होने के बाद नया भाड़ा"), ("p", "10 दिसंबर 2026 से सूरत से जलगांव का भाड़ा 2,340 रुपये प्रति टन होगा। पहले यह 2,210 रुपये प्रति टन था।"), ("p", "यह सूचना सभी परिवहन कंपनियों के लिए है।")]))
    save(SAMPLES / "General" / "Freight", "Transport contract Sagar Goods Carriers 2026.pdf",
         page([("h", "TRANSPORT CONTRACT No. SGC/TW/2026/02"), ("p", "Date: 20 March 2026"), ("p", "Transport company: Sagar Goods Carriers"), ("p", "Customer: Tapti Wholesale"), ("p", "1. This contract is valid from 1 April 2026 to 31 March 2027."),
               ("p", "2. The customer pays these prices, in rupees and before GST:"),
               ("t", [["From", "To", "Price for", "Price (Rs)"], ["Maharashtra", "Gujarat", "one tonne", money(1850.00)], ["Madhya Pradesh", "Gujarat", "one tonne", money(2240.00)], ["Rajasthan", "Gujarat", "one trip", money(24500.00)]]),
               ("p", "3. The weight on the lorry receipt counts."), ("p", "4. Waiting costs Rs 600.00 for each hour after the first six hours."), ("p", "Signed for the transport company and the customer (synthetic)")]))
    questions = ["Within how many hours must damaged packages be reported to Konkan Supplies?", "What credit does the seller give for each full week of a late delivery?", "What does one package of steel fasteners cost from 10 December 2026?", "सूरत से जलगांव का नया भाड़ा कितना है?", "What does a pallet of cement cost?"]
    (SAMPLES / "questions.json").write_text(json.dumps(questions, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("sample archive drawn")


# ---------------------------------------------------------------- papers outside the archive
OUTSIDE = ROOT / "suite" / "samples" / "outside"
RATES = "Purchasing/Transport/Rate card Narmada Roadlines 2026.pdf"
RATE_QUESTION = "What does Narmada Roadlines charge for each hour of waiting?"


def outside() -> None:
    """One mail with a price memo, and an office folder: a contract as a scan, and a rate card with text inside."""
    from email.message import EmailMessage

    konkan = SAMPLES / "Suppliers" / "Konkan Supplies 27ZZZFX4208G6ZD"
    (OUTSIDE / "mail").mkdir(parents=True, exist_ok=True)
    m = EmailMessage()
    m["From"], m["To"], m["Subject"], m["Date"], m["Message-ID"] = "Konkan Supplies <sales@konkan-supplies.example>", "purchases@tapti-wholesale.example", "New price for steel fasteners from 10 December", "Tue, 01 Dec 2026 11:20:00 +0530", "<5_price@sample.example>"
    m.set_content("Dear customer, our price memo is attached.")
    m.add_attachment((konkan / "Price memos" / "Price memo 2026-12.jpg").read_bytes(), maintype="image", subtype="jpeg", filename="Price memo 2026-12.jpg")
    m._headers = [(k, 'multipart/mixed; boundary="sample"' if k == "Content-Type" else v) for k, v in m._headers]  # the same file every time
    (OUTSIDE / "mail" / "5_price.eml").write_bytes(m.as_bytes())
    office = OUTSIDE / "office"
    (office / "Purchasing" / "Contracts").mkdir(parents=True, exist_ok=True)
    (office / "Purchasing" / "Contracts" / "Konkan supply contract KS-TW-2026-04 (scan).pdf").write_bytes((konkan / "Contracts" / "Supply contract KS-TW-2026-04.pdf").read_bytes())
    text = f"""<!doctype html><meta charset=utf-8><title>Rate card</title><style>@page{{size:A4;margin:18mm}}body{{font:12pt/1.6 Arial}}i{{display:block;background:#ffeccd;color:#965014;font:10pt/2 Arial;text-align:center}}td,th{{border:1px solid #000;padding:4px 10px;text-align:left}}table{{border-collapse:collapse}}section{{break-before:page}}</style>
<i>{MARK}</i><h1>Narmada Roadlines</h1><p>Rate card NR/RC/2026, dated 15 March 2026. Valid from 1 April 2026 to 31 March 2027.</p><p>For: Tapti Wholesale, Surat</p>
<table><tr><th>From</th><th>To</th><th>Freight for one tonne (Rs)</th></tr><tr><td>Mumbai</td><td>Surat</td><td>1,480.00</td></tr><tr><td>Pune</td><td>Surat</td><td>1,965.00</td></tr><tr><td>Nashik</td><td>Surat</td><td>1,310.00</td></tr></table>
<section><i>{MARK}</i><h1>Other charges</h1><p>Rate card NR/RC/2026, page 2.</p><p>1. Loading and unloading are free of charge for the first four hours.</p><p>2. After that, waiting costs Rs 425.00 for each hour.</p><p>3. A second delivery address in the same city costs Rs 900.00.</p><p>Narmada Roadlines (synthetic)</p></section>"""
    edge = next(x for x in (Path(r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"), Path(r"C:/Program Files/Microsoft/Edge/Application/msedge.exe")) if x.exists())
    (office / RATES).parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        (Path(tmp) / "a.html").write_text(text, encoding="utf-8")
        subprocess.run([str(edge), "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={tmp}/profile", f"--print-to-pdf={office / RATES}", (Path(tmp) / "a.html").as_uri()], check=True, capture_output=True, timeout=60)
    print("papers outside the archive made")


# ---------------------------------------------------------------- the cases
GOODS = [("Hex bolts M8 x 40", "Hex bolts M10 x 40", "7318", "box"), ("Copper wire 2.5 mm", "Copper wire 4 mm", "8544", "coil"), ("Ball bearings 6204", "Ball bearings 6305", "8482", "piece"), ("PVC pipe 110 mm", "PVC pipe 75 mm", "3917", "length"),
         ("Cotton yarn 30s", "Cotton yarn 40s", "5205", "kg"), ("Enamel paint white", "Enamel paint grey", "3208", "tin"), ("Basmati rice 25 kg", "Basmati rice 10 kg", "1006", "bag"), ("Welding rods 3.15 mm", "Welding rods 4 mm", "8311", "packet"),
         ("Brass valves 15 mm", "Brass valves 25 mm", "8481", "piece"), ("Plywood 12 mm", "Plywood 18 mm", "4412", "sheet"), ("Cement OPC 53", "Cement PPC", "2523", "bag"), ("LED tube 20 W", "LED tube 36 W", "8539", "piece")]
FIRMS = ["Narmada Traders", "Sahyadri Metals", "Kaveri Industries", "Godavari Agencies", "Vindhya Hardware", "Aravalli Polymers", "Chambal Textiles", "Betwa Electricals"]
HINDI = ["hindi", "hindi_same", "hindi_later", "hindi"]
KINDS = ["same", "higher", "lower", "percent", "later", "ended", "stranger", "size", "changed", "twice", "hindi", "newest", "percent_down"]
WEAR = ["clean", "photocopy", "photo", "faded", "skew"]


def gstin(rng) -> str:
    return f"{rng.choice(['24', '27', '29', '33'])}ZZZF{rng.choice('ABCDEFGHJK')}{rng.randint(1000, 9999)}{rng.choice('ABCDEFGH')}{rng.randint(1, 9)}Z{rng.choice('ABCDEFGH0123456789')}"


def contract(firm, gst, rows, since, until, rng, no) -> list[Image.Image]:
    st = rng.randint(0, 2)
    top = [("h", "RATE CONTRACT"), ("p", f"No. RC/{no}, dated {say_day(since - timedelta(days=rng.randint(5, 25)), st)}"), ("p", f"Seller: {firm}, GSTIN {gst}"), ("p", "Buyer: Tapti Wholesale, GSTIN 24ZZZFJ9904E4ZQ"), ("p", f"Valid from {say_day(since, st)} to {say_day(until, st)}.")]
    table = [("t", [["Description of goods", "HSN", "Unit", "Rate (Rs)"], *[[a, h, u, money(p)] for a, h, u, p in rows]]), ("p", "Rates are before GST. Payment within 30 days.")]
    return [page(top + table)] if rng.random() < 0.5 else [page(top + [("p", "The rates are on page 2.")]), page([("h", f"Rates, contract RC/{no}")] + table)]


def memo(firm, gst, art, unit, price, old, since, dated, rng, no) -> Image.Image:
    st, form = rng.randint(0, 2), rng.randint(0, 2)
    top = [("h", firm), ("p", f"GSTIN {gst}"), ("gap", 20), ("h", "Change of price"), ("p", f"Ref. {no}, {say_day(dated, st)}"), ("p", "Dear customer,")]
    body = {0: [("p", f"with effect from {say_day(since, st)} the price of {art} is Rs {money(price)} per {unit}. Until then the old price of Rs {money(old)} applies.")],
            1: [("p", f"please note our new prices from {say_day(since, st)}:"), ("t", [["Article", "Old price", "New price", "Unit"], [art, money(old), money(price), unit]])],
            2: [("p", f"because of the cost of raw material we had to work out our prices again. {art}: Rs {money(price)} per {unit} (before: Rs {money(old)})."), ("p", f"The new price counts for all goods sent on or after {say_day(since, st)}.")]}[form]
    return page(top + body + [("gap", 30), ("p", "Yours faithfully, " + firm)])


def cases(name: str, each: int, seed: int, hindi: int = 0) -> None:
    from make_cases import scan

    rng, nprng, out = random.Random(seed), np.random.default_rng(seed), CASES / name
    (out / "pages").mkdir(parents=True, exist_ok=True)
    rows = []
    for n, what in enumerate(KINDS * each + HINDI * hindi):
        art, near, hsn, unit = GOODS[rng.randrange(len(GOODS))]
        firm, other = rng.sample(FIRMS, 2)
        gst, base = gstin(rng), round(rng.uniform(80, 6000), 2)
        since = date(2026, rng.randint(1, 4), 1)
        until, day = date(2027, 3, 31), date(2026, rng.randint(7, 11), rng.randint(1, 28))
        new = round(base * rng.choice([0.88, 0.93]), 2) if what in ("higher", "newest") else round(base * rng.choice([1.04, 1.09]), 2)
        papers, rate, gold, price, earlier = [], base, "SAME", base, []
        deal = lambda p=base, u=until: contract(firm, gst, sorted([(art, hsn, unit, p), (near, hsn, unit, round(p * 1.4, 2))], key=lambda r: rng.random()), since, u, rng, 100 + n)  # noqa: E731
        when = day - timedelta(days=rng.randint(10, 40))
        note = lambda a=art, p=new, o=base, s=when, f=firm, g=gst: [memo(f, g, a, unit, p, o, s, s - timedelta(days=9), rng, f"PM/{200 + n}")]  # noqa: E731
        if what == "same":
            papers = [deal()]
        elif what == "higher":  # the price went down, the invoice still has the old one
            papers, gold, price = [deal(), note()], "HIGHER", new
        elif what == "lower":
            papers, gold, price = [deal(), note()], "LOWER", new
        elif what in ("percent", "percent_down"):
            c = rng.choice([4, 5, 7.5]) * (-1 if what == "percent_down" else 1)
            price = round(base * (100 + c) / 100 + 1e-9, 2)
            word = "reduced" if c < 0 else "increased"
            papers = [deal(), [page([("h", firm), ("p", f"GSTIN {gst}"), ("gap", 20), ("h", "PRICE CIRCULAR"), ("p", f"Date: {say_day(when - timedelta(days=9))}"), ("p", f"The price of {art} is {word} by {abs(c):g} per cent with effect from {say_day(when)}."), ("p", "Our contract stays the same in all other points.")])]]
            gold = "HIGHER" if c < 0 else "LOWER"
        elif what == "later":  # the memo starts after the invoice
            papers = [deal(), note(s=day + timedelta(days=rng.randint(3, 30)))]
        elif what == "ended":
            papers, gold, price = [deal(u=day - timedelta(days=rng.randint(5, 40)))], "ENDED", base
        elif what == "stranger":  # a memo of another supplier for the same goods
            papers = [deal(), note(f=other, g=gstin(rng))]
        elif what == "size":  # a memo for another size
            papers = [deal(), note(a=near)]
        elif what == "changed":
            rate, gold, price = round(base * 1.06, 2), "CHANGED", base
            earlier = [dict(number=f"INV/{n}/01", date=(day - timedelta(days=30)).isoformat(), rate=base)]
        elif what == "twice":
            papers, gold = [deal()], "TWICE"
            earlier = [dict(number=f"INV/{n}/02", date=day.isoformat(), rate=base)]
        elif what == "hindi" and not hindi:
            low = round(base * 0.9, 2)
            papers, gold, price = [deal(), [page([("h", firm), ("p", f"GSTIN {gst}"), ("gap", 20), ("h", "मूल्य में बदलाव की सूचना"), ("p", f"दिनांक {hindi_day(when - timedelta(days=9))}"), ("p", f"{hindi_day(when)} से {art} का नया मूल्य {money(low)} रुपये प्रति नग है। पुराना मूल्य {money(base)} रुपये था।"), ("p", "कृपया नए मूल्य के अनुसार ही भुगतान करें।")])]], "HIGHER", low
        elif what.startswith("hindi_") or what == "hindi" and hindi:  # other words than in the first sets
            low, day0 = round(base * 0.92, 2), day + timedelta(days=12) if what == "hindi_later" else when
            table = [("p", f"आपको सूचित किया जाता है कि {hindi_day(day0)} से नीचे दी गई दर लागू होगी:"), ("p", f"{art} (HSN {hsn}): {money(low)} रुपये। इस तारीख से पहले भेजे गए माल पर पुरानी दर {money(base)} रुपये ही लगेगी।")]
            text = [("p", f"कच्चे माल की कीमत घटने के कारण {art} की दर {money(base)} रुपये से घटाकर {money(low)} रुपये की जाती है।"), ("p", f"नई दर {hindi_day(day0)} या उसके बाद भेजे गए माल पर लागू है।")]
            papers = [deal(), [page([("h", firm), ("p", f"GSTIN {gst}"), ("gap", 20), ("h", "नई दर की सूचना"), ("p", f"पत्र क्रमांक PM/{200 + n}, दिनांक {hindi_day(day0 - timedelta(days=9))}"), *(table if rng.random() < 0.5 else text), ("p", "धन्यवाद")])]]
            if what == "hindi_same":
                rate = price = low
            elif what == "hindi":
                gold, price = "HIGHER", low
        elif what == "newest":  # two memos: the second one counts
            mid = round(base * 0.97, 2)
            papers, gold, price = [deal(), [memo(firm, gst, art, unit, mid, base, when - timedelta(days=60), when - timedelta(days=70), rng, f"PM/{300 + n}")], note(o=mid)], "HIGHER", new
        cid, files = f"{name}{n + 1:03d}", []
        for k, pages in enumerate(papers, 1):
            look = WEAR[rng.randrange(len(WEAR))]
            names = []
            for j, im in enumerate(pages, 1):
                f = f"{cid}_{k}_{j}.jpg"
                scan(im, look, rng, nprng).convert("RGB").save(out / "pages" / f, quality=88)
                names.append(f)
            files.append({"pages": names, "look": look})
        rows.append({"id": cid, "what": what, "supplier": firm, "gstin": gst, "article": art, "hsn": hsn, "number": f"INV/{n}/02", "date": day.isoformat(), "quantity": rng.randint(5, 90), "rate": rate, "earlier": earlier, "papers": files, "gold": {"state": gold, "price": price}})
    (out / "cases.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(name, len(rows), "cases")


# ---------------------------------------------------------------- the saved answers of the demo
def answers() -> None:
    """The sample archive and two purchases once through the real application with the hosted Patram."""
    import os
    import subprocess
    import time

    import httpx

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data:
        p = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "hosted", "--no-login", "--samples", "--day", "2026-12-18", "--data", data, "--port", "8320"], cwd=ROOT, env=dict(os.environ))
        c = httpx.Client(base_url="http://127.0.0.1:8320", headers={"x-suite": "1", "x-bills": "1"}, timeout=300)

        def until(path, ok):
            for _ in range(900):
                try:
                    if ok(x := c.get(path).raise_for_status().json()):
                        return x
                except (httpx.HTTPError, ValueError, KeyError):
                    pass
                time.sleep(1)
            raise TimeoutError(path)

        try:
            until("/api/health", lambda h: all(m["ok"] for m in h["modules"].values()))
            if "--outside" in sys.argv:  # not in the archive, found in the office folder, taken, asked again
                q = lambda: (lambda r: (r["answer"], [(s["file"], s["page"]) for s in r["sources"]]))(c.post("/api/library/v1/records", json={"question": RATE_QUESTION}).json()["result"])  # noqa: E731
                def take(words: str, name: str) -> None:
                    for at in c.get("/api/inbox/v1/search").json():
                        for h in c.get(f"/api/outside/{at['id']}", params={"q": words}).json()["hits"]:
                            if h["name"] == name:
                                print("taken:", at["name"], c.post(f"/api/outside/{at['id']}/take", json={"key": h["key"], "folder": h["folder"]}).json()["name"], flush=True)
                    until("/api/library/v1/documents", lambda x: not x["busy"])

                print("before:", q(), flush=True)  # the answers of the demo are saved for each state of the archive
                take(RATE_QUESTION, Path(RATES).name)
                print("rate card:", q(), flush=True)
                i = c.post("/api/invoices/v1/records", files={"files": ("invoice_4.jpg", (ROOT / "suite" / "samples" / "invoice_4.jpg").read_bytes())}).raise_for_status().json()["id"]
                c.post("/api/transactions/v1/transactions", json={"module": "invoices", "record_id": i, "title": "invoice_4.jpg"})
                until("/api/library/v1/documents", lambda x: any(f["name"] == "Suppliers" for f in x["folders"]) and not x["busy"])
                print("and an invoice:", q(), flush=True)
                take("price steel fasteners", "Price memo 2026-12.jpg")
                print("and the memo:", q(), flush=True)
                print(until("/api/library/v1/matches", lambda x: x["found"])["found"][0]["text"], flush=True)
                print(c.post("/api/library/v1/documents/samples", json={}).json(), flush=True)
                until("/api/library/v1/documents", lambda x: not x["busy"])
                print("and the sample archive:", q(), flush=True)
                return
            print(c.post("/api/library/v1/documents/samples", json={}).json(), flush=True)
            until("/api/library/v1/documents", lambda x: not x["busy"])
            print([(d["name"], d["state"], d["title"], d["said"]) for f in ("Suppliers/Konkan Supplies 27ZZZFX4208G6ZD/Contracts", "Suppliers/Konkan Supplies 27ZZZFX4208G6ZD/Price memos", "Suppliers/Konkan Supplies 27ZZZFX4208G6ZD/Old papers/2025", "General/Gate rules", "General/Freight")
                   for d in c.get("/api/library/v1/documents", params={"folder": f}).json()["documents"]], flush=True)
            for q in json.loads((SAMPLES / "questions.json").read_text(encoding="utf-8")):
                r = c.post("/api/library/v1/records", json={"question": q}).json()["result"]
                print("Q", q, "->", r["answer"], [(s["file"], s["page"]) for s in r["sources"]], flush=True)
            for file, n in (("truck_1.pdf", 1), ("trip_papers.pdf", 2), ("invoice_4.jpg", 3)):
                blob, module = (ROOT / "suite" / "samples" / file).read_bytes(), "invoices" if file.endswith("jpg") else "trucks"
                i = c.post(f"/api/{module}/v1/records", files={"files": (file, blob)}, data={"arrived": "2026-12-18"} if module == "trucks" else {}).raise_for_status().json()["id"]
                txn = c.post("/api/transactions/v1/transactions", json={"module": module, "record_id": i, "title": file}).json()[0]["txn_id"]
                done = lambda r: r["state"] in ("ready", "failed")  # noqa: E731
                until(f"/api/{module}/v1/records/{i}", done)
                if module == "trucks":
                    page = c.get(f"/api/trucks/v1/records/{i}/pages/1").content
                    i = c.post("/api/invoices/v1/records", files={"files": (f"{txn}.jpg", page)}).json()["id"]
                    c.post(f"/api/transactions/v1/transactions/{txn}/links", json={"module": "invoices", "record_id": i})
                    until(f"/api/invoices/v1/records/{i}", done)
                x = until(f"/api/library/v1/matches?txn={txn}&record={i}", lambda r: r["ready"])
                print(file, [(f["state"], f["rate"], f["price"], f["by"], f["text"]) for f in x["found"]], flush=True)
        finally:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], check=False, capture_output=True)
            else:
                p.terminate()
                p.wait(20)
            save_answers(Path(data))


def save_answers(data: Path) -> None:
    for new, demo in ((data / "library" / "answers.jsonl", SAMPLES / "answers.jsonl"), (data / "patram" / "answers.jsonl", ROOT / "suite" / "demo_answers.jsonl")):
        lines = lambda f: f.read_text(encoding="utf-8").splitlines() if f.exists() else []  # noqa: E731
        have = {json.loads(x)["key"] for x in lines(demo)}
        rows = [x for x in lines(new) if json.loads(x)["key"] not in have]
        with open(demo, "a", encoding="utf-8", newline="\n") as fh:
            fh.writelines(x + "\n" for x in rows)
        print(demo.name, len(rows), "answers added")


if __name__ == "__main__":
    if "--cases" in sys.argv:
        cases("dev", 1, 41)
        cases("test", 4, 97)
        cases("final", 2, 2026, hindi=4)
    elif "--outside" in sys.argv and "--answers" not in sys.argv:
        outside()
    elif "--answers" in sys.argv:
        answers()
    else:
        samples()

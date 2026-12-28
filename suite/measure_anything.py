"""Upload Any Document: does every paper end where it belongs, with the right company on it? 42 invented papers in each of two sets, the same prompts and rules as in the application (suite/anything.py).

  python suite/measure_anything.py            # scores the saved answers in suite/anything_check/answers.json; no key
  python suite/measure_anything.py --draw     # draws the papers and the samples again, the same every time
  python suite/measure_anything.py --ask      # asks the hosted Patram (about 160 calls)
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "suite"), str(ROOT / "track1")]
from PIL import Image, ImageDraw  # noqa: E402

from suite import anything  # noqa: E402
from suite.make_passbooks import cheque, font, passbook, spoil  # noqa: E402

HERE, SAMPLES = ROOT / "suite" / "anything_cases", ROOT / "suite" / "samples"
SETS = {"anything_cases": (2812, 0), "anything_check": (2901, 1)}  # the second one was drawn after the way of reading was fixed on the first one, and read once
CLEAR = ["", "tilt", "dark", "blur", "stamp", "far"]
US = {"name": "Tapti Wholesale", "gstin": "24ZZZFJ9904E4ZQ", "city": "Surat, Gujarat", "about": "", "contact": ""}
FIRMS = ["Pench Agro Tools", "Mahanadi Ceramics", "Sharavathi Paints", "Betwa Glass House", "Indravati Foods", "Tungabhadra Cables", "Lohit Tea Company", "Palar Leather Works", "Sone Bearings", "Rapti Hosiery"]
CARRIERS = ["Aravalli Road Carriers", "Chambal Transport Company", "Satpura Logistics"]
FIRMS2 = ["Zuari Marine Foods", "Bhima Steel Furniture", "Manjira Seeds", "Koyna Batteries", "Ghataprabha Cement Depot", "Tawi Woollens", "Noyyal Dyes", "Brahmani Toys", "Kosi Rice Mill", "Netravati Cashews"]
CARRIERS2 = ["Vindhya Freight Carriers", "Doddabetta Roadways", "Garo Transport Services"]
TOWNS = [("27", "Nagpur", "Maharashtra"), ("23", "Indore", "Madhya Pradesh"), ("29", "Hubballi", "Karnataka"), ("08", "Kota", "Rajasthan"), ("33", "Vellore", "Tamil Nadu"), ("24", "Rajkot", "Gujarat")]
PEOPLE = ["Meera Kulkarni", "Arjun Reddy", "Farida Shaikh", "Joseph Mathew", "Lakshmi Iyer", "Harpreet Singh"]


def firm(rng: random.Random, n: int, carrier: bool = False) -> dict:
    from make_invoices import make_gstin

    code, city, state = TOWNS[n % len(TOWNS)]
    name = (CARRIERS if carrier else FIRMS)[n % (len(CARRIERS) if carrier else len(FIRMS))]
    return {"name": name, "gstin": make_gstin(rng, code), "address": f"Shed {rng.randint(3, 88)}, Industrial Estate, {city}, {state}", "city": city, "state": f"{state} ({code})", "contact": PEOPLE[n % len(PEOPLE)],
            "phone": f"00000 {rng.randint(10000, 99999)}", "email": f"sales@{name.split()[0].lower()}.example", "business": "Transport of goods by road" if carrier else f"Sale of {' '.join(name.split()[1:]).lower()}"}


class Sheet:
    def __init__(self, size=(1240, 1754), colour="white", face="sans"):
        self.im, self.face = Image.new("RGB", size, colour), face
        self.d = ImageDraw.Draw(self.im)
        self.say(size[0] // 2, 14, "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT", 18, anchor="mt", fill="#9a5b13")

    def say(self, x, y, text, size=24, bold=False, fill="black", **kw):
        self.d.text((x, y), str(text), font=font("bold" if bold else self.face, size), fill=fill, **kw)

    def rows(self, x, y, pairs, gap=46, wide=420, size=24):
        for k, (a, b) in enumerate(pairs):
            self.say(x, y + gap * k, a, size)
            self.say(x + wide, y + gap * k, b, size, bold=self.face == "sans")
        return y + gap * len(pairs)


def certificate(f: dict, form: int = 0) -> Image.Image:
    if form == 0:
        s = Sheet()
        s.say(620, 70, "GOVERNMENT OF INDIA (SPECIMEN)", 28, True, anchor="mt")
        s.say(620, 116, "Form GST REG-06", 26, anchor="mt")
        s.say(620, 160, "Registration Certificate", 38, True, anchor="mt")
        s.say(90, 260, f"Registration Number : {f['gstin']}", 32, True)
        s.rows(90, 350, [("1. Legal Name", f"{f['contact'].upper()}" if "legal" in f else f["name"].upper()), ("2. Trade Name, if any", f["name"].upper()), ("3. Constitution of Business", "Partnership"), ("4. Address of Principal Place", f["address"].rsplit(", ", 2)[0]),
                         ("", ", ".join(f["address"].rsplit(", ", 2)[1:])), ("5. Date of Liability", "01/07/2017"), ("6. Period of Validity", "From 01/07/2017 To Not Applicable"), ("7. Type of Registration", "Regular"), ("8. Nature of Business", f["business"])], 62)
        s.say(90, 1010, "This is a specimen for testing. The certificate has to be shown at the place of business.", 21)
        return s.im
    s = Sheet((1754, 1240), "#fbfaf4", "sans")
    s.say(877, 80, "UDYAM REGISTRATION CERTIFICATE (SPECIMEN)", 40, True, "#143d6b", anchor="mt")
    s.rows(120, 220, [("UDYAM REGISTRATION NUMBER", "UDYAM-ZZ-00-0000000"), ("NAME OF ENTERPRISE", f["name"].upper()), ("TYPE OF ENTERPRISE", "SMALL"), ("MAJOR ACTIVITY", f["business"]), ("GSTIN", f["gstin"]), ("OFFICIAL ADDRESS", f["address"]), ("MOBILE", f["phone"]), ("EMAIL", f["email"]),
                      ("DATE OF REGISTRATION", "14/08/2021")], 84, 560, 28)
    return s.im


def card(f: dict, form: int = 0) -> Image.Image:
    s = Sheet((1050, 600), ("#ffffff", "#12302a")[form])
    ink = ("#10231b", "#f4efe0")[form]
    s.say(60, 80, f["name"], 54, True, ink)
    s.say(60, 150, f["business"], 26, False, ink)
    s.say(60, 250, f["contact"], 36, True, ink)
    s.say(60, 294, "Manager, Sales" if form == 0 else "Proprietor", 24, False, ink)
    for k, t in enumerate((f["address"], f"Phone {f['phone']}", f["email"], f"GSTIN {f['gstin']}")):
        s.say(60, 390 + 42 * k, t, 25, False, ink)
    return s.im


def vendor_form(f: dict) -> Image.Image:
    s = Sheet()
    s.say(620, 70, "VENDOR REGISTRATION FORM", 38, True, anchor="mt")
    s.say(620, 124, "To: Tapti Wholesale, Surat (purchase department)", 24, anchor="mt")
    y = 210
    for a, b in (("Name of vendor", f["name"]), ("GSTIN", f["gstin"]), ("Full address", f["address"]), ("City", f["city"]), ("Contact person", f["contact"]), ("Phone", f["phone"]), ("Email for orders", f["email"]), ("Nature of business", f["business"])):
        s.d.rectangle((80, y, 1160, y + 76), outline="black", width=2)
        s.d.line((430, y, 430, y + 76), fill="black", width=2)
        s.say(96, y + 24, a, 24)
        s.say(446, y + 22, b, 26, True)
        y += 76
    s.say(90, y + 60, "We confirm that these details are right.", 23)
    return s.im


def head(s: Sheet, f: dict) -> None:
    s.say(80, 60, f["name"], 44, True, "#1d4a7a")
    s.say(80, 116, f["address"], 22)
    s.say(80, 146, f"GSTIN {f['gstin']}   Phone {f['phone']}   {f['email']}", 22)
    s.d.line((80, 186, 1160, 186), fill="#1d4a7a", width=4)


def table(s: Sheet, y: int, heads: list[str], lines: list[list[str]], at: list[int]) -> int:
    s.d.rectangle((80, y, 1160, y + 44), fill="#e4e9ec", outline="black")
    for x, t in zip(at, heads):
        s.say(x, y + 10, t, 21, True)
    for ln in lines:
        y += 48
        s.d.rectangle((80, y, 1160, y + 48), outline="black")
        for x, t in zip(at, ln):
            s.say(x, y + 12, t, 22)
    return y + 48


GOODS = [["Item A, standard size", "8205", "120.00"], ["Item B, large", "8205", "245.50"], ["Item C, packing of 10", "3926", "78.00"], ["Item D, export quality", "7318", "415.00"]]


def prices(f: dict, form: int = 0) -> Image.Image:
    s = Sheet()
    head(s, f)
    s.say(80, 220, ("PRICE LIST", "RATE CARD FOR DEALERS")[form], 36, True)
    s.say(80, 272, "Valid from 1 January 2027. GST extra as applicable.", 23)
    y = table(s, 330, ["Description", "HSN", "Rate per piece (Rs)"], GOODS, [96, 640, 860])
    s.say(80, y + 40, "Prices are ex-works. Delivery in seven days.", 23)
    return s.im


def invoice(f: dict, form: int = 0) -> Image.Image:
    s = Sheet(face=("sans", "sans")[form])
    head(s, f)
    s.say(620, 206, "TAX INVOICE", 34, True, anchor="mt")
    s.rows(80, 270, [("Invoice No.", f"SYN/26-27/{8100 + form}"), ("Invoice Date", "12/12/2026")], 40, 240)
    s.say(80, 380, "Bill to:", 22)
    for k, t in enumerate((US["name"], "Ring Road, Surat, Gujarat", f"GSTIN {US['gstin']}")):
        s.say(80, 412 + 34 * k, t, 24)
    y = table(s, 540, ["Description", "HSN", "Qty", "Rate", "Amount"], [[a, h, "10", r, f"{float(r) * 10:,.2f}"] for a, h, r in GOODS[:3]], [96, 520, 660, 780, 960])
    s.rows(700, y + 30, [("Taxable value", "4,435.00"), ("IGST 18%", "798.30"), ("Grand total", "5,233.30")], 40, 260)
    s.say(1150, y + 230, f"For {f['name']}", 24, anchor="rt")
    return s.im


def lorry(f: dict, seller: dict) -> Image.Image:
    s = Sheet()
    head(s, f)
    s.say(620, 206, "LORRY RECEIPT / CONSIGNMENT NOTE", 32, True, anchor="mt")
    s.rows(80, 280, [("L.R. No.", "LR-44120"), ("Date", "12/12/2026"), ("Vehicle No.", "GJ 05 ZZ 0410"), ("Consignor", seller["name"]), ("Consignor GSTIN", seller["gstin"]), ("Consignee", US["name"]), ("Consignee GSTIN", US["gstin"]), ("From", seller["city"]), ("To", "Surat"),
                     ("Packages", "40 cartons"), ("Weight", "1,240 kg"), ("Freight", "To pay")], 56, 340)
    s.say(1150, 1040, f"For {f['name']}", 24, anchor="rt")
    return s.im


def order(f: dict, kind: str) -> Image.Image:
    s = Sheet()
    s.say(80, 60, US["name"], 42, True)
    s.say(80, 112, f"Ring Road, Surat, Gujarat   GSTIN {US['gstin']}", 22)
    s.say(620, 180, "PURCHASE ORDER" if kind == "ORDER" else "ANNUAL SUPPLY CONTRACT", 36, True, anchor="mt")
    s.rows(80, 250, [("Order No." if kind == "ORDER" else "Contract No.", "PO/26-27/7120" if kind == "ORDER" else "RC/26/118"), ("Date", "05/12/2026")], 40, 240)
    s.say(80, 360, "To the vendor:" if kind == "ORDER" else "Between the buyer above and the supplier:", 23)
    for k, t in enumerate((f["name"], f["address"], f"GSTIN {f['gstin']}", f"Phone {f['phone']}, {f['email']}")):
        s.say(80, 394 + 36 * k, t, 25, k == 0)
    y = table(s, 570, ["Description", "HSN", "Qty" if kind == "ORDER" else "Unit", "Rate"], [[a, h, "50" if kind == "ORDER" else "NOS", r] for a, h, r in GOODS[:3]], [96, 560, 740, 900])
    s.say(80, y + 40, "Deliver by 20/12/2026. Payment within 30 days." if kind == "ORDER" else "The prices hold until 30/11/2027. Either side may end this contract with 30 days notice.", 23)
    s.say(1150, y + 160, f"For {US['name']}", 24, anchor="rt")
    return s.im


def circular(k: int) -> Image.Image:
    s = Sheet()
    s.say(620, 70, ("CIRCULAR No. 7 OF 2026 (SPECIMEN)", "NOTICE TO ALL GATE STAFF")[k], 34, True, anchor="mt")
    for n, t in enumerate(("Subject: papers that every truck has to carry", "", "1. The driver shows the invoice, the e-way bill and the lorry receipt.", "2. The number of the truck is compared with the papers.", "3. Goods without papers wait outside the gate.", "4. This rule starts on 1 January 2027.")):
        s.say(90, 170 + 48 * n, t, 25)
    return s.im


def bank_page(f: dict, rng: random.Random, form: int) -> Image.Image:
    digits = lambda n: str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(n - 1))  # noqa: E731
    p = {"account_holder": f["name"], "account_number": digits(14), "ifsc": f"SYNB0{digits(6)}", "cif": digits(11), "micr": digits(9), "bank": "Synthetic Bank", "branch": f"{f['city']} Main Road", "phone": f["phone"], "opened": "04/03/2019"}
    return (cheque, passbook)[form](p, p["account_number"])


def draw() -> None:
    from make_invoices import bad_check_digit

    HERE.mkdir(exist_ok=True)
    seed, turn = SETS[HERE.name]
    rng, truth, n = random.Random(seed), [], 0

    def put(kind: str, pages: list[Image.Image], f: dict | None, goes: str, look: str = "", more: list | None = None) -> None:
        nonlocal n
        n += 1
        look = CLEAR[(CLEAR.index(look) + turn * n) % len(CLEAR)] if turn and len(pages) == 1 and n % 3 else look  # another set, other damage
        if look:
            pages = [spoil(p, look, rng, (200, 200)) for p in pages]
        name = f"any_{n:02d}{'.pdf' if len(pages) > 1 else '.jpg'}"
        pages[0].save(HERE / name, **({"save_all": True, "append_images": pages[1:], "resolution": 150} if len(pages) > 1 else {}), quality=86)
        papers = [{"kind": k, "company": {x: g[x] for x in ("name", "gstin", "phone", "email")} if g else None, "goes": to} for k, g, to in (more or [(kind, f, goes)])]
        truth.append({"file": name, "look": look or "scan", "papers": papers})

    fs, cs = [firm(rng, k) for k in range(10)], [firm(rng, k, True) for k in range(3)]
    ours = {**fs[0], "name": US["name"], "gstin": US["gstin"], "address": "Ring Road, Surat, Gujarat", "city": "Surat", "business": "Wholesale of tools", "phone": "00000 24680", "email": "office@tapti.example"}
    for k, look in enumerate(("", "tilt", "dark", "")):
        put("REGISTRATION", [certificate(fs[k], k % 2)], fs[k], "vendor goods", look)
    put("REGISTRATION", [certificate({**fs[4], "gstin": bad_check_digit(fs[4]["gstin"], rng)})], {**fs[4], "gstin": None}, "ask")  # the number on it cannot be one
    put("REGISTRATION", [certificate(cs[0])], cs[0], "vendor transport", "tilt")
    put("REGISTRATION", [certificate(ours)], ours, "company")
    for k, look in ((5, ""), (6, "tilt"), (7, "dark")):
        put("PROFILE", [card(fs[k], k % 2)], fs[k], "vendor goods", look)
    put("PROFILE", [card(cs[1])], cs[1], "vendor transport")
    put("PROFILE", [vendor_form(fs[8])], fs[8], "vendor goods", "blur")
    put("PROFILE", [vendor_form(fs[9])], fs[9], "vendor goods")
    for k, look in ((0, ""), (1, "tilt"), (5, "dark"), (8, "stamp")):
        put("BANK", [bank_page(fs[k], rng, k % 2)], {**fs[k], "gstin": None}, "bank", look)
    for k, look in ((2, ""), (3, "tilt"), (6, "far"), (9, "dark")):
        put("INVOICE", [invoice(fs[k], k % 2)], fs[k], "vendor goods", look)
    for k, look in ((0, ""), (1, "tilt"), (2, "dark")):
        put("LORRY", [lorry(cs[k], fs[k])], cs[k], "vendor transport", look)
    for k, look in ((1, ""), (4, "tilt"), (7, "")):
        put("ORDER", [order(fs[k], "ORDER")], fs[k], "vendor goods+order", look)
    for k, look in ((2, ""), (5, "tilt")):
        put("CONTRACT", [order(fs[k], "CONTRACT")], fs[k], "vendor goods+order", look)
    for k, look in ((3, ""), (6, "tilt"), (9, "")):
        put("PRICES", [prices(fs[k], k % 2)], fs[k], "vendor goods+papers", look)
    put("RULE", [circular(0)], None, "archive")
    put("RULE", [circular(1)], None, "archive", "tilt")
    for k in (3, 8):  # everything about one vendor in one PDF
        put("", [certificate(fs[k]), bank_page(fs[k], rng, 0), prices(fs[k])], fs[k], "", "", [("REGISTRATION", fs[k], "vendor goods"), ("BANK", {**fs[k], "gstin": None}, "bank"), ("PRICES", fs[k], "vendor goods+papers")])
    put("INVOICE", [invoice(fs[1]), order(fs[1], "ORDER")], fs[1], "", "", [("INVOICE", fs[1], "vendor goods"), ("ORDER", fs[1], "vendor goods+order")])
    (HERE / "truth.json").write_text(json.dumps(truth, indent=1), encoding="utf-8", newline="\n")
    print(len(truth), "files,", sum(len(t["papers"]) for t in truth), "papers")

    if turn:
        return
    # the samples of the page itself; other companies than in the test
    rng = random.Random(77)
    a, c = {**firm(rng, 0), "name": "Godavari Pump Works", "email": "sales@godavari-pumps.example", "business": "Manufacture of water pumps"}, {**firm(rng, 3, True), "name": "Palghat Road Carriers", "email": "office@palghat-carriers.example"}
    certificate(a).save(SAMPLES / "any_vendor.pdf", save_all=True, append_images=[bank_page(a, rng, 0), prices(a)], resolution=150, quality=88)
    card(c, 1).save(SAMPLES / "any_card.jpg", quality=90)
    certificate(ours).save(SAMPLES / "any_company.jpg", quality=88)
    rows = [r for r in json.loads((SAMPLES / "index.json").read_text(encoding="utf-8")) if r["module"] != "anything"]
    rows += [{"module": "anything", "file": f, "title": t} for f, t in (("any_vendor.pdf", "All papers of a new vendor in one PDF"), ("any_card.jpg", "Visiting card of a transport company"), ("any_company.jpg", "GST certificate of your own company"))]
    (SAMPLES / "index.json").write_text(json.dumps(rows, indent=1), encoding="utf-8", newline="\n")


def through(ask, files: list[bytes], folder: Path) -> list[dict]:
    """One file, as the module reads it"""
    pages = []
    for k, data in enumerate(files, 1):
        pages.append(folder / f"{k}.jpg")
        pages[-1].write_bytes(data)
    out = []
    for kind, mine in anything.parts([anything.kind_of(ask, p) for p in pages]):
        values, doubt = anything.read(ask, [pages[k - 1] for k in mine], kind, folder / "large.jpg") if kind else ({}, [])
        out.append({"kind": kind, "values": values, "doubt": doubt})
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--draw", action="store_true")
    ap.add_argument("--ask", action="store_true")
    ap.add_argument("--set", default="anything_check", choices=list(SETS), help="anything_cases: used to choose the way of reading; anything_check: the test")
    a = ap.parse_args()
    global HERE, FIRMS, CARRIERS
    HERE = ROOT / "suite" / a.set
    if a.set == "anything_check":
        FIRMS, CARRIERS = FIRMS2, CARRIERS2
    if a.draw:
        return draw()
    truth, saved = json.loads((HERE / "truth.json").read_text(encoding="utf-8")), HERE / "answers.json"
    if a.ask:
        from patram_orch.reader import PatramOpenAI
        from suite.common import to_pages

        r = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto")

        def one(t: dict) -> dict:
            log = []

            def ask(page, prompt, words):
                log.append(r._chat(str(page), prompt, False, words))
                return log[-1]
            with tempfile.TemporaryDirectory() as tmp:
                through(ask, to_pages([(t["file"], (HERE / t["file"]).read_bytes())]), Path(tmp))
            return {"file": t["file"], "pages": sum(1 for _ in to_pages([(t["file"], (HERE / t["file"]).read_bytes())])), "answers": log}
        with ThreadPoolExecutor(6) as ex:
            saved.write_text(json.dumps(list(ex.map(one, truth)), indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    white = tempfile.SpooledTemporaryFile()
    Image.new("RGB", (40, 40), "white").save(white, "JPEG")
    white.seek(0)
    blank, count, plain = white.read(), Counter(), anything.payable.plain
    vendors = [{"id": k, "kind": "goods", "name": n, "gstin": ""} for k, n in enumerate(FIRMS)]
    for t, s in zip(truth, json.loads(saved.read_text(encoding="utf-8"))):
        assert t["file"] == s["file"]
        said = iter(s["answers"])
        with tempfile.TemporaryDirectory() as tmp:
            got = through(lambda *_: next(said), [blank] * s["pages"], Path(tmp))
        if [g["kind"] for g in got] != [p["kind"] for p in t["papers"]]:
            count["wrong kind"] += 1
            print(t["file"], "is", [p["kind"] for p in t["papers"]], "read as", [g["kind"] for g in got])
        for p, g in zip(t["papers"], got):
            count["papers"] += 1
            x, c, v = anything.plan(g["kind"], g["values"], g["doubt"], US, vendors), p["company"] or {}, g["values"]
            goes = "ask" if "ask" in x or "vendor" in x else "+".join(" ".join(map(str, y[:1] if y[0] != "vendor" else y)) for y in x["steps"] if y != ["papers", "Registration"] and y != ["archive", "General/Our company"])
            name = v.get("holder") if g["kind"] == "BANK" else v.get("name")
            wrong = [k for k, a_, b in (("name", name, c.get("name")), ("GSTIN", v.get("gstin"), c.get("gstin")), ("phone", v.get("phone"), c.get("phone")), ("email", v.get("email"), c.get("email")))
                     if goes != "ask" and a_ and b and k not in {"name": [], "GSTIN": []}.get(k, []) and plain(a_) != plain(b)]
            right = goes == p["goes"] and not wrong
            count["right"] += right
            count["to a person"] += goes == "ask" and p["goes"] != "ask"
            count["wrong"] += not right and goes != "ask"
            if not right:
                print(t["file"], t["look"], p["kind"], "->", goes, "expected", p["goes"], "wrong:", wrong, {k: v.get(k) for k in ("holder", "name", "gstin", "phone", "email") if v.get(k)}, g["doubt"])
    calls = sum(len(s["answers"]) for s in json.loads(saved.read_text(encoding="utf-8")))
    print(f"{len(truth)} files with {count['papers']} papers: {count['right']} entered where they belong with the right company, {count['to a person']} left to a person, {count['wrong']} wrong; {calls} questions to Patram")


if __name__ == "__main__":
    main()

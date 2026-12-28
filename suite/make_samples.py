"""Copy a few synthetic papers (three demo trucks, tuning sets) into suite/samples/. None comes from an unseen test set.

Two pages are made here, for the step "Pay": the invoice of truck_1 gets the bank details of its supplier, and invoice_4 is a later invoice of
the same supplier that asks for payment to another account. Names, accounts and the bank are invented.
"""
import json
import random
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track1" / "dispatch"), str(ROOT)]
import make_cases as draw  # noqa: E402
from suite import truck_photo  # noqa: E402

OUT = ROOT / "suite" / "samples"
PICK = [("trucks", "track1/dispatch/demo/pdf/demo_01.pdf", "truck_1.pdf", "Papers agree"), ("trucks", "track1/dispatch/demo/pdf/demo_02.pdf", "truck_2.pdf", "Vehicle numbers differ"),
        ("trucks", "track1/dispatch/demo/pdf/demo_03.pdf", "truck_3.pdf", "A value is covered"),
        ("invoices", "track3/fresh3/pages/new_021.jpg", "invoice_1.jpg", "Correct invoice"), ("invoices", "track3/fresh3/pages/new_001.jpg", "invoice_2.jpg", "Round-off too large"),
        ("invoices", "track3/fresh3/pages/new_011.jpg", "invoice_3.jpg", "No supplier GSTIN")]
PICK += [("books", f"track4/demo/bills/{name}", name, title) for name, title in (("bill_11.jpg", "Supplier GSTIN is not valid"), ("bill_02.png", "Too late for tax credit"),
         ("bill_10.jpg", "Total does not add up"), ("bill_04.png", "Too late for tax credit, 2"))]
# A truck comes with the day on which it arrived. The same papers a day later: the e-way bill ended on the way.
ARRIVED = {"truck_1.pdf": "2026-12-11", "truck_2.pdf": "2026-10-10", "truck_3.pdf": "2026-10-14"}
LATE = {"module": "trucks", "file": "truck_1.pdf", "title": "E-way bill ended on the way", "arrived": "2026-12-12"}
OUT.mkdir(exist_ok=True)
for _, src, name, _ in PICK:
    shutil.copyfile(ROOT / src, OUT / name)


def bank_details(img, account, ifsc):
    d = ImageDraw.Draw(img)
    for k, line in enumerate(("Bank details for payment", "Account holder: Konkan Supplies", f"Account No.: {account}", f"IFSC: {ifsc}", "Bank: Synthetic Bank")):
        d.text((60, 800 + 38 * k), line, font=draw.font("sans", 22), fill="black")
    return img


pages = [Image.open(ROOT / "track1/dispatch/demo/pages" / f"demo_01_{x}.jpg").convert("RGB") for x in ("invoice", "eway_bill", "lorry_receipt")]
bank_details(pages[0], "990200117284821", "SYNB0004208")
pages[0].save(OUT / "truck_1.pdf", save_all=True, append_images=pages[1:], resolution=150, quality=90)
paper = next(json.loads(x) for x in (ROOT / "track1/dispatch/demo/cases.jsonl").read_text(encoding="utf-8").splitlines())["gold"]["eway_bill"]["vehicle_number"]
for name, number, view in (("truck_4.pdf", paper, "day"), ("truck_5.pdf", paper[:-2] + ("71" if paper[-2:] != "71" else "46"), "night")):  # the same papers with a picture of the truck
    pages[0].save(OUT / name, save_all=True, append_images=[*pages[1:], truck_photo.draw(number, view, 7)], resolution=150, quality=90)
later = {"invoice": {"document_title": "TAX INVOICE", "invoice_number": "SYN/26-27/2991", "invoice_date": "2026-12-14", "seller_gstin": "27ZZZFX4208G6ZD",
                     "buyer_gstin": "24ZZZFJ9904E4ZQ", "packages": 40, "grand_total": 118582.92},
         "info": {"goods": "Steel fasteners", "hsn": "7318", "rate": 18, "price": 2512.35, "taxable": 100494.00, "tax": 18088.92, "s": "27", "b": "24",
                  "seller": "Konkan Supplies (SYNTHETIC)", "buyer": "Tapti Wholesale (SYNTHETIC)", "supply": True}}
bank_details(draw.draw_invoice(later, random.Random(5)).img, "880100553190467", "SYNB0007731").save(OUT / "invoice_4.jpg", quality=88)
rows = [{"module": m, "file": f, "title": t, **({"arrived": ARRIVED[f]} if f in ARRIVED else {})} for m, _, f, t in PICK]
rows[len(ARRIVED):len(ARRIVED)] = [LATE, *({"module": "trucks", "file": f, "title": t, "arrived": "2026-12-11"} for f, t in (("truck_4.pdf", "With a picture of the truck"), ("truck_5.pdf", "Another truck at the gate")))]
rows.insert(9, {"module": "invoices", "file": "invoice_4.jpg", "title": "Asks for another bank account"})
for src, name, title in (("passbook_00_clean", "passbook_1.jpg", "Passbook of this supplier"), ("cheque_00_clean", "cheque_1.jpg", "Cheque with the new account")):
    shutil.copyfile(ROOT / "suite" / "passbooks" / f"{src}.jpg", OUT / name)  # from make_passbooks.py
    rows.append({"module": "proof", "file": name, "title": title})
(OUT / "index.json").write_text(json.dumps(rows, indent=1), encoding="utf-8", newline="\n")
print(len(rows), "samples")

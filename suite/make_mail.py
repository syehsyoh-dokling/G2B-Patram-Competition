"""Write the sample mailbox: four emails with synthetic papers. All names, numbers and addresses are invented.

  python suite/make_mail.py
"""
import shutil
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "suite" / "samples"
OUT = SAMPLES / "mail"
INDIA = timezone(timedelta(hours=5, minutes=30))
MAILS = [("1_truck", "Konkan Supplies <dispatch@konkan-supplies.example>", "Papers of truck MH19DA2278", datetime(2026, 12, 11, 8, 40, tzinfo=INDIA), SAMPLES / "truck_1.pdf",
          "The truck is on its way to your gate. Its papers are attached."),
         ("2_new_account", "Konkan Supplies <accounts@konkan-supplies.example>", "Invoice SYN/26-27/2991, please use our new bank account", datetime(2026, 12, 17, 16, 5, tzinfo=INDIA), SAMPLES / "invoice_4.jpg",
          "Please pay this invoice to the account printed on it."),
         ("3_field_buyer", '"Ravi, field buyer" <ravi@tapti-wholesale.example>', "Bill from the market", datetime(2026, 12, 18, 9, 12, tzinfo=INDIA), SAMPLES / "invoice_2.jpg", "The bill of today."),
         ("4_circular", "Trade Circulars <news@circulars.example>", "New circular", datetime(2026, 12, 18, 10, 20, tzinfo=INDIA), ROOT / "track2" / "data" / "pages" / "T01-1.jpg", "For your information.")]

ORDER = ("order_mail", '"Ravi, field buyer" <ravi@tapti-wholesale.example>', "Purchase order PO/26-27/0418", datetime(2026, 12, 1, 10, 5, tzinfo=INDIA), SAMPLES / "purchase_order.pdf", "Please deliver as in the attached purchase order.")  # kept outside of the mailbox


if __name__ == "__main__":
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for name, sender, subject, at, paper, text in [*MAILS, ORDER]:
        m = EmailMessage()
        m["From"], m["To"], m["Subject"], m["Date"], m["Message-ID"] = sender, "sales@konkan-supplies.example" if name == ORDER[0] else "purchases@tapti-wholesale.example", subject, at, f"<{name}@sample.example>"
        if name == ORDER[0]:
            m["Cc"] = "purchases@tapti-wholesale.example"
        m.set_content(text)
        m.add_attachment(paper.read_bytes(), maintype="application" if paper.suffix == ".pdf" else "image", subtype="pdf" if paper.suffix == ".pdf" else "jpeg", filename=paper.name)
        m._headers = [(k, "multipart/mixed; boundary=\"sample\"" if k == "Content-Type" else v) for k, v in m._headers]  # the same file every time
        ((SAMPLES if name == ORDER[0] else OUT) / f"{name}.eml").write_bytes(m.as_bytes())
    print(sorted(p.name for p in OUT.iterdir()))

"""Turn the labels of the public set (get_public.py) into our fields: source.jsonl -> cases.jsonl.

Every invoice in the public set is correct, so the right decision is always APPROVE; the set measures
field accuracy, silent errors and false alarms, not the detection of wrong invoices.
A label that breaks one of our rules is reported and kept; labels are never changed.

Usage: python track3/convert_public.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "track1"))
import rules  # noqa: E402

CHECK_DATE = date(2026, 12, 18)


def gold(label: dict) -> dict:
    t = label["totals"]
    pos = label["place_of_supply"] or ""
    return {"document_title": "TAX INVOICE", "invoice_number": label["invoice_number"], "invoice_date": label["invoice_date"],
            "supplier_name": label["supplier"]["name"], "supplier_gstin": label["supplier"]["gstin"],
            "buyer_name": label["buyer"]["name"], "buyer_gstin": label["buyer"]["gstin"],
            "place_of_supply_state_code": pos[-3:-1] if pos.endswith(")") else None,
            "line_items": [{"description": x["description"], "hsn": x["hsn_sac"], "quantity": x["quantity"], "rate": x["rate"],
                            "amount": x["taxable_value"], "gst_rate_percent": x["gst_rate"]} for x in label["line_items"]],
            "taxable_value": t["taxable_value"], "cgst": t["cgst"] or 0.0, "sgst": t["sgst"] or 0.0, "igst": t["igst"] or 0.0,
            "round_off": t["round_off"] or 0.0, "grand_total": t["grand_total"], "unreadable_fields": [], "confident": True}


def main() -> None:
    for name in ("public", "public2", "public3", "public_dev"):
        if not (HERE / name / "source.jsonl").exists():  # not downloaded
            continue
        rows, odd = [], Counter()
        for line in (HERE / name / "source.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            g = gold(json.loads(r["label"]) if isinstance(r["label"], str) else r["label"])
            res = rules.check(g, today=CHECK_DATE)
            odd.update(res["failed_rules"] + res["review_reasons"])
            cond = {"injection": "inject", "regional": "regional"}.get(r["config"], r["layout"])
            rows.append({"case_id": r["id"], "condition": cond, "layout": r["layout"], "level": r["level"], "image": r["image"],
                         "expected_decision": "APPROVE", "expected_failed_rules": [], "gold_fields": g})
        with open(HERE / name / "cases.jsonl", "w", encoding="utf-8", newline="\n") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        print(name, len(rows), dict(Counter(r["condition"] for r in rows)), "labels that break a rule:", dict(odd) or "none")


if __name__ == "__main__":
    main()

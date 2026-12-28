"""The report of all purchases: one row for each ID, from the day its papers came in to the day it was paid. Pure rules; suite/modules/ui.py collects the records.

  papers in -> gate -> invoice check -> books -> payment of the goods, and beside it the payment of the transport -> finished

A purchase is finished when its goods are paid and no transport of it waits for its payment. Nothing is typed in here: every column comes from the module that did the step.
"""
from __future__ import annotations

import csv
import io

LINE = ("trucks", "invoices", "books", "payments")
STATES = {"you": "Needs a person", "next": "Ready for the next step", "running": "Being worked on", "held": "On hold", "transport": "Goods paid, transport open", "done": "Finished"}
OF = {"running": "running", "person": "you", "failed": "you", "stop": "held"}
COLUMNS = (("txn", "Purchase"), ("started", "Papers came in"), ("vendor", "Vendor"), ("gstin", "GSTIN"), ("vehicle", "Truck"), ("invoice", "Tax invoice"), ("amount", "Amount (INR)"), ("trucks", "Gate"), ("arrived", "Truck arrived"),
           ("invoices", "Invoice check"), ("books", "Books"), ("payments", "Payment of goods"), ("due", "Last day to pay"), ("paid", "Paid on"), ("reference", "Bank reference"), ("freight", "Transport"), ("carrier", "Transport company"), ("freight_amount", "Transport amount (INR)"), ("freight_paid", "Transport paid on"), ("freight_reference", "Bank reference of the transport"), ("notes", "Notes for a person"), ("state", "State"))


def state(links: list[dict], freight: dict | None) -> str:
    """The furthest step decides, as on the page of the purchase."""
    own = [y for y in links if y["module"] in LINE]
    last = max(own, key=lambda y: (LINE.index(y["module"]), y["record_id"]))
    if last["status"] != "ok":
        return OF.get(last["status"], "you")
    if last["module"] != "payments":
        return "next"
    return "transport" if freight and freight["state"] != "paid" else "done"


def rows(transactions: list[dict], gate: list[dict], bills: list[dict], payments: list[dict], jobs: list[dict], vendors: list[dict], notes: list[dict]) -> list[dict]:
    papers, bill, pay = {g["id"]: g for g in gate}, {b["id"]: b for b in bills}, {p["id"]: p for p in payments}
    name, job, out = {v["gstin"]: v["name"] for v in vendors if v.get("gstin")}, {j["txn"]: j for j in jobs}, []
    for t in transactions:
        links = t["links"]
        newest = lambda m: max((y for y in links if y["module"] == m), key=lambda y: y["record_id"], default=None)  # noqa: B023, E731
        if not any(newest(m) for m in LINE):  # a question to the archive is no purchase
            continue
        step = {m: newest(m) for m in (*LINE, "transport")}
        g = papers.get(step["trucks"]["record_id"], {}) if step["trucks"] else {}
        v = (bill.get(step["books"]["record_id"], {}).get("values") or {}) if step["books"] else {}
        p = pay.get(step["payments"]["record_id"], {}) if step["payments"] else {}
        asked, moved = p.get("bill") or {}, pay.get(step["transport"]["record_id"]) if step["transport"] else None
        j = job.get(t["txn_id"])
        j = j if j and j.get("truck") == "GO" else None  # nothing is owed for a truck that was not let in
        freight = {"state": "paid" if moved and moved["state"] == "paid" else "open"} if moved or j else None
        cost = moved["bill"] if moved and moved["state"] != "rejected" else {}  # what is being paid; before that, what the agreed price gives
        due = cost.get("grand_total") or ((j or {}).get("result") or {}).get("amount")
        moved = moved if freight and freight["state"] == "paid" else {}
        gstin = asked.get("supplier_gstin") or v.get("supplier_gstin") or g.get("seller")
        amount = asked.get("grand_total") or v.get("grand_total")
        out.append({"txn": t["txn_id"], "started": t["created"][:16], "vendor": name.get(gstin) or asked.get("supplier_name") or v.get("supplier_name") or "", "gstin": gstin or "", "vehicle": g.get("vehicle") or " or ".join(g.get("vehicles", [])), "numbers": g.get("vehicles", []),
                    "invoice": asked.get("invoice_number") or v.get("invoice_number") or g.get("invoice") or "", "amount": float(amount) if amount else None, "arrived": (g.get("arrived") or "")[:16],
                    **{m: step[m] and {"status": step[m]["status"], "text": step[m]["summary"] or ""} for m in LINE}, "due": (p.get("result") or {}).get("due") or "", "paid": (p.get("paid") or "")[:10] if p.get("state") == "paid" else "",
                    "reference": (p.get("reference") or "") if p.get("state") == "paid" else "", "freight": freight and freight["state"], "carrier": (cost.get("supplier_name") or ((j or {}).get("read") or {}).get("transporter") or "") if freight else "",
                    "freight_amount": float(due) if freight and due else None, "freight_paid": (moved.get("paid") or "")[:10], "freight_reference": moved.get("reference") or "", "notes": sum(n["txn"] == t["txn_id"] and not n["looked"] for n in notes), "state": state(links, freight)})
    return out


def chosen(all_: list[dict], since: str = "", until: str = "", state: str = "", vendor: str = "", q: str = "") -> list[dict]:
    """The rows a person asked for. q: a part of the ID, the truck, the invoice, the vendor or the bank reference."""
    flat = lambda s: "".join(c for c in str(s).upper() if c.isalnum())  # noqa: E731
    want = flat(q)
    return [r for r in all_ if (not since or r["started"][:10] >= since) and (not until or r["started"][:10] <= until) and (not state or r["state"] == state) and (not vendor or vendor in (r["gstin"], r["vendor"]))
            and (not want or any(want in flat(r[k]) for k in ("txn", "vehicle", "invoice", "vendor", "gstin", "reference", "carrier", "freight_reference")))]


def totals(some: list[dict]) -> dict:
    return {"count": len(some), "amount": round(sum(r["amount"] or 0 for r in some), 2), "paid": round(sum(r["amount"] or 0 for r in some if r["paid"]), 2), "transport": round(sum(r["freight_amount"] or 0 for r in some), 2),
            "transport_paid": round(sum(r["freight_amount"] or 0 for r in some if r["freight_paid"]), 2), "states": {k: sum(r["state"] == k for r in some) for k in STATES}}


def agree(payments: list[dict] | None, booked: dict[str, float] | None, all_: list[dict]) -> list[dict]:
    """Three places know what was paid: Pay, the journal and this report. -> one line for goods and one for transport: {"text", "ok", "wrong"}; ok is None if a module did not answer.
    Each payment is compared by itself, so two mistakes cannot hide each other in a sum."""
    out = []
    for name, kind, once, day, amount in (("Goods", "goods", "payment", "paid", "amount"), ("Transport", "freight", "freight", "freight_paid", "freight_amount")):
        if payments is None or booked is None:
            out.append({"text": f"{name}: not compared, {'Pay' if payments is None else 'the journal'} did not answer", "ok": None, "wrong": []})
            continue
        paid = {f"{once}-{p['id']}": p for p in payments if p["state"] == "paid" and (p["bill"].get("kind") or "goods") == kind}
        mine = {k: x for k, x in booked.items() if k.startswith(once + "-")}
        label = lambda k: f"{paid[k]['bill'].get('invoice_number') or 'no number'} ({paid[k]['bill'].get('supplier_name') or 'no name'})" if k in paid else k  # noqa: B023, E731
        wrong = [f"{label(k)}: {'not in the journal' if k not in mine else 'only in the journal' if k not in paid else 'another amount in the journal'}" for k in sorted({*paid, *mine})
                 if k not in mine or k not in paid or abs(mine[k] - paid[k]["bill"]["grand_total"]) > 0.005]
        total, here = round(sum(p["bill"]["grand_total"] for p in paid.values()), 2), round(sum(r[amount] or 0 for r in all_ if r[day]), 2)
        if abs(total - here) > 0.005 or len(paid) != sum(bool(r[day]) for r in all_):
            wrong.append(f"the rows of this report hold {sum(bool(r[day]) for r in all_)} payments and {here:,.2f} rupees")
        out.append({"text": f"{name}: {len(paid)} {'payment' if len(paid) == 1 else 'payments'}, {total:,.2f} rupees, " + ("the same in Pay, in the journal and in this report" if not wrong else "but not the same everywhere"), "ok": not wrong, "wrong": wrong})
    return out


KINDS = {"goods": "Goods", "freight": "Truck service"}
STANDS = {"paid": "Paid", "way": "On its way to the bank", "waits": "Waits for a person", "returned": "Sent back by the bank", "refused": "Refused"}
STANDING = {"paid": "paid", "approved": "way", "paying": "way", "returned": "returned", "rejected": "refused"}  # everything else still waits
HISTORY = (("day", "Day"), ("txn", "Purchase"), ("kind", "Paid for"), ("party", "Paid to"), ("number", "Invoice or lorry receipt"), ("amount", "Amount (INR)"), ("state", "State"), ("reference", "Bank reference"), ("why", "Reason"))


def history(payments: list[dict], trip: dict[int, str]) -> list[dict]:
    """Every payment of the module Pay, the newest first. day: when it was paid, or else when it was prepared. trip: payment -> ID of the purchase."""
    out = []
    for p in payments:
        b, state = p["bill"], STANDING.get(p["state"], "waits")
        out.append({"id": p["id"], "day": (p["paid"] if state == "paid" and p["paid"] else p["created"])[:10], "txn": b.get("txn") or trip.get(p["id"], ""), "kind": b.get("kind") or "goods", "party": b.get("supplier_name") or "",
                    "number": b.get("invoice_number") or "", "amount": float(b.get("grand_total") or 0), "state": state, "reference": (p["reference"] or "") if state == "paid" else "",
                    "why": (p["rejected"] or p["why"] or "") if state == "refused" else ""})
    return sorted(out, key=lambda r: (r["day"], r["id"]), reverse=True)


def flat(s) -> str:
    return "".join(c for c in str(s).upper() if c.isalnum())


def picked(all_: list[dict], since: str = "", until: str = "", kind: str = "", party: str = "", state: str = "", q: str = "") -> list[dict]:
    return [r for r in all_ if (not since or r["day"] >= since) and (not until or r["day"] <= until) and (not kind or r["kind"] == kind) and (not party or flat(r["party"]) == flat(party)) and (not state or r["state"] == state)
            and (not flat(q) or any(flat(q) in flat(r[k]) for k in ("txn", "party", "number", "reference")))]


def paid_sums(some: list[dict]) -> dict:
    """What was paid, for each kind and for each company, the largest first."""
    paid = [r for r in some if r["state"] == "paid"]
    by = {}
    for r in paid:
        x = by.setdefault((r["kind"], flat(r["party"])), {"kind": r["kind"], "party": r["party"], "count": 0, "amount": 0.0})
        x["count"], x["amount"] = x["count"] + 1, round(x["amount"] + r["amount"], 2)
    return {"count": len(some), "paid": {k: {"count": sum(r["kind"] == k for r in paid), "amount": round(sum(r["amount"] for r in paid if r["kind"] == k), 2)} for k in KINDS}, "parties": sorted(by.values(), key=lambda x: -x["amount"])}


def table(some: list[dict], columns=COLUMNS, words: dict = {"state": STATES}) -> str:  # noqa: B006
    """For Excel."""
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow([title for _, title in columns])
    for r in some:
        line = []
        for k, _ in columns:
            x = r[k]
            x = x["text"] or x["status"] if isinstance(x, dict) else words[k][x] if k in words else x
            x = "" if x is None else x
            line.append("'" + x if isinstance(x, str) and x[:1] in tuple("=+-@\t\r") else x)  # a table program must not take a text for a formula
        w.writerow(line)
    return "\ufeff" + f.getvalue()

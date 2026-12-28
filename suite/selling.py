"""What does a customer owe, for a transport or for goods? The other direction of haulage.py: there the company pays, here it is paid.

  Patram reads the lorry receipt (receipt number, route, weight), twice  ->  the rules here find the agreed price of that day, for this customer before any customer,
  and work out amount, GST and the number of the bill  ->  a person issues it

A transport is billed per trip or per tonne, goods per tonne or per piece. All amounts are decimal numbers, rounded once.
"""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from suite.haulage import plain
from suite.payable import rupees

CENT = Decimal("0.01")
SERIES = {"transport": "T", "goods": "G"}
PER = {"transport": ("trip", "tonne"), "goods": ("tonne", "piece")}
RATES = ("0", "0.25", "1.5", "3", "5", "18", "40")


class NoBill(ValueError):
    """Why no bill can be made. The text is for the person."""


def cent(x: Decimal) -> Decimal:
    return x.quantize(CENT, ROUND_HALF_UP)


def price_for(x: dict, prices: list[dict]) -> dict:
    """x: {unit, customer, item, from_place, to_place, day}. An empty customer or place in a price means: any. The closer price goes first, then the newer one."""
    mine = [p for p in prices if p["unit"] == x["unit"]]
    if not mine:
        raise NoBill("There is no price yet. Add one first.")
    what = ("item",) if x["unit"] == "goods" else ("from_place", "to_place")
    about = [p for p in mine if (not p["customer"] or plain(p["customer"]) == plain(x["customer"])) and all((not p[k] and k != "item") or plain(p[k]) == plain(x[k]) for k in what)]
    if not about:
        raise NoBill(f"No price fits to {x['item'] or 'these goods'} for {x['customer']}." if x["unit"] == "goods" else f"No price fits to the route {x['from_place'] or 'unknown'} to {x['to_place'] or 'unknown'} for {x['customer']}.")
    now = [p for p in about if p["valid_from"] <= x["day"] <= (p["valid_until"] or "9999")]
    if not now:
        raise NoBill(f"No price for this was in force on {x['day']}.")
    rank = lambda p: (bool(p["customer"]), sum(bool(p[k]) for k in what), p["valid_from"])  # noqa: E731
    best = [p for p in now if rank(p) == max(map(rank, now))]
    if len({(p["per"], Decimal(p["price"]), Decimal(p["rate"])) for p in best}) > 1:
        raise NoBill("Two prices fit equally well. End the one that no longer counts.")
    return best[-1]


def work_out(x: dict, prices: list[dict], own: dict) -> dict:
    """The bill, before it has a number. x also holds: weight_kg, pieces, gstin, place (two digits of the state). own: {name, gstin} of the company."""
    if (x["gstin"] and x["gstin"] == own.get("gstin")) or plain(x["customer"]) == plain(own.get("name")):
        raise NoBill("This is your own company. One part does not bill another: it would count the same money twice.")
    p = price_for(x, prices)
    price, rate = Decimal(p["price"]), Decimal(p["rate"])
    if p["per"] == "tonne":
        if not x["weight_kg"]:
            raise NoBill("The price is for a tonne: give the weight.")
        kg = Decimal(x["weight_kg"])
        taxable, how = cent(kg * price / 1000), f"{kg.normalize():f} kg at {rupees(float(price))} for a tonne (1,000 kg)"
    elif p["per"] == "piece":
        if not x["pieces"]:
            raise NoBill("The price is for a piece: give the number of pieces.")
        n = Decimal(x["pieces"])
        taxable, how = cent(n * price), f"{n.normalize():f} pieces at {rupees(float(price))}"
    else:
        taxable, how = cent(price), f"one trip at {rupees(float(price))}"
    if taxable <= 0:
        raise NoBill("The amount is zero.")
    home, there = (own.get("gstin") or "")[:2], x["place"] or (x["gstin"] or "")[:2]
    tax = dict.fromkeys(("cgst", "sgst", "igst"), Decimal("0.00"))
    if rate:
        if not home:
            raise NoBill("Without your own GSTIN no GST can be charged. Enter it under System Settings, Company Profile.")
        if not there:
            raise NoBill("Give the GSTIN of the customer or the state, so that the right GST is charged.")
        if home == there:
            tax["cgst"] = tax["sgst"] = cent(taxable * rate / 200)
        else:
            tax["igst"] = cent(taxable * rate / 100)
    what = p["item"] if x["unit"] == "goods" else "Transport " + (f"{x['from_place'] or 'any place'} to {x['to_place'] or 'any place'}" if x["from_place"] or x["to_place"] else "of goods")
    return {"unit": x["unit"], "customer": x["customer"], "gstin": x["gstin"], "place": there, "what": what, "how": how, "price": p["id"], "per": p["per"], "hsn": p["hsn"], "rate": str(rate), "taxable": str(taxable),
            "tax": {k: str(v) for k, v in tax.items()}, "total": str(taxable + sum(tax.values()))}


def number(unit: str, day: str, last: int) -> str:
    """One row of numbers for each part and financial year, at most 16 signs, as the GST rules ask."""
    d = date.fromisoformat(day)
    y = d.year - (d.month < 4)
    return f"{SERIES[unit]}/{y % 100:02d}-{(y + 1) % 100:02d}/{last + 1:04d}"

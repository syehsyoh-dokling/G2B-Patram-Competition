"""Unit handling with Pint. A unit Pint cannot parse is an error, never a guess."""
from __future__ import annotations

import re

import pint

ureg = pint.UnitRegistry()
Q_ = ureg.Quantity

_SUPERSCRIPTS = {"²": "**2", "³": "**3", "⁴": "**4"}


class UnitError(ValueError):
    pass


def normalise_unit(unit: str | None) -> str:
    if unit is None or unit.strip() in ("", "-", "none", "None"):
        return "dimensionless"
    u = unit.strip()
    for k, v in _SUPERSCRIPTS.items():
        u = u.replace(k, v)
    u = u.replace("·", "*").replace("^", "**").replace("×", "*")
    # Common engineering shorthands that Pint does not read on its own.
    u = re.sub(r"\bkNm\b", "kN*m", u)
    u = re.sub(r"\bNm\b", "N*m", u)
    u = re.sub(r"\bMPa\b", "MPa", u)
    if u in ("%", "percent"):
        return "percent"
    return u


def to_quantity(value: float, unit: str | None) -> pint.Quantity:
    try:
        return Q_(value, normalise_unit(unit))
    except Exception as exc:  # pint raises several error types
        raise UnitError(f"unit not understood: {unit!r}") from exc


def to_si(value: float, unit: str | None, dimension: str) -> float:
    """Convert to SI base units and check the dimension, e.g. '[length]'."""
    q = to_quantity(value, unit)
    if not q.check(dimension):
        raise UnitError(f"{value} {unit} is not a {dimension}")
    return float(q.to_base_units().magnitude)

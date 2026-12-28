"""Lookup engine: the answer is printed on the page; no arithmetic.

It returns exactly one value that Patram read. If the question needs a value
that was not read, it refuses.
"""
from __future__ import annotations

from ..contract import EngineResult, ReadOut


class EngineError(ValueError):
    pass


def run(read: ReadOut) -> EngineResult:
    if len(read.quantities) != 1:
        raise EngineError(f"lookup needs exactly one value, got {len(read.quantities)}")
    q = read.quantities[0]
    if q.value is None and not q.evidence:
        raise EngineError(f"{q.name} could not be read")
    return EngineResult(
        engine="lookup",
        value=q.value,
        text=None if q.value is not None else q.evidence,
        unit=q.unit,
        steps=[f"{q.name} read as {q.value if q.value is not None else q.evidence!r} {q.unit or ''}".strip()],
    )

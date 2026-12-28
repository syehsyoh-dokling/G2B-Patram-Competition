"""The one JSON contract between Patram and the orchestrator.

Patram never calls an engine. It only fills `ReadOut` (what it read on the page).
The orchestrator picks the engine from `task`, runs it, checks it, and hands
back an `OrchestratorResult`. Every number in the final answer comes from an
engine, never from the model.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Task = Literal["formula", "table_aggregate", "beam", "lookup"]


class Quantity(BaseModel):
    """One value read from the page, with its unit and the text it came from."""

    name: str = Field(description="Short snake_case name, e.g. span_length")
    value: Optional[float] = Field(description="Number as printed (no scale applied); null if not readable")
    unit: Optional[str] = Field(default=None, description="Unit as printed, e.g. kN, mm, cm^4, GPa, kN/m; null if none")
    evidence: Optional[str] = Field(default=None, description="Exact text on the page the value was read from")


class Aggregate(BaseModel):
    """A table question: one operation over one column, optional row filter."""

    op: Literal["sum", "avg", "min", "max", "count", "diff", "pct_change", "ratio"]
    column: str = Field(description="Column header as printed")
    rows: list[str] = Field(default_factory=list, description="Row labels to use (first column); empty = all rows")


class Load(BaseModel):
    kind: Literal["point", "udl"]
    magnitude: Quantity = Field(description="Point load (force) or UDL intensity (force/length)")
    position: Optional[Quantity] = Field(default=None, description="Distance of a point load from the left end")


class BeamSpec(BaseModel):
    support: Literal["simply_supported", "cantilever"] = Field(
        description="cantilever = fixed at the LEFT end, free at the right"
    )
    length: Quantity
    E: Quantity = Field(description="Young's modulus")
    I: Quantity = Field(description="Second moment of area")
    loads: list[Load]


Target = Literal[
    "reaction_left", "reaction_right", "max_moment", "max_deflection", "value"
]


class ReadOut(BaseModel):
    """What Patram returns after reading a page. Validated before any engine runs."""

    task: Task
    question: str = Field(description="The question being answered, as printed or as given")
    target: Target = Field(default="value", description="What the question asks for")
    quantities: list[Quantity] = Field(default_factory=list)
    expression: Optional[str] = Field(
        default=None,
        description="For task=formula: arithmetic over quantity names only, e.g. (revenue_2019 - revenue_2018) / revenue_2018 * 100",
    )
    table: Optional[list[dict[str, str]]] = Field(
        default=None, description="For task=table_aggregate: rows as {header: cell text}; first key is the row label"
    )
    aggregate: Optional[Aggregate] = None
    beam: Optional[BeamSpec] = None
    scale: Literal["none", "thousand", "million", "billion", "percent"] = "none"
    answer_unit: Optional[str] = Field(default=None, description="Unit the question wants the answer in, e.g. kN*m, mm")
    confident: bool = Field(description="false if anything on the page is unclear, missing or contradictory")
    abstain_reason: Optional[str] = None


class Check(BaseModel):
    name: str
    passed: bool
    detail: str = ""


class EngineResult(BaseModel):
    engine: str
    value: Optional[float] = None
    text: Optional[str] = None
    unit: Optional[str] = None
    steps: list[str] = Field(default_factory=list)
    # Constraints the checker (Z3) must find consistent, written over the names in constraint_values.
    constraints: list[str] = Field(default_factory=list)
    constraint_values: dict[str, float] = Field(default_factory=dict)


class OrchestratorResult(BaseModel):
    status: Literal["ANSWERED", "ABSTAIN"]
    answer: Optional[float] = None
    answer_text: Optional[str] = None
    unit: Optional[str] = None
    scale: str = "none"
    engine: Optional[str] = None
    reason: Optional[str] = None
    steps: list[str] = Field(default_factory=list)
    checks: list[Check] = Field(default_factory=list)
    report: str = ""

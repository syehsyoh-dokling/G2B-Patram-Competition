"""The orchestrator: one LangGraph graph between Patram and every engine.

    read (Patram, two independent reads A and B)
      -> compute (the registry picks the engine from `task`; both reads are computed)
      -> agree?  results of A and B must match, else re-read once (variant C), else ABSTAIN
      -> check   (Z3 proves the engine's constraints, e.g. beam equilibrium)
      -> report  (numbers come from the engine; Patram is not asked to do arithmetic)

Any step can end the run in ABSTAIN with a reason. That is the "zero silent errors" rule:
when the system is not sure, it says so instead of answering.
"""
from __future__ import annotations

import math
from typing import Any, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from . import checker
from .contract import Check, EngineResult, OrchestratorResult, ReadOut
from .engines.registry import ENGINE_ERRORS, REGISTRY
from .reader import ReadError
from .units import UnitError


class State(TypedDict, total=False):
    image: str
    question: str
    reads: dict[str, ReadOut]
    results: dict[str, EngineResult]
    errors: dict[str, str]
    retried: bool
    checks: list[Check]
    out: OrchestratorResult


def _same(a: EngineResult, b: EngineResult, rel: float = 1e-6) -> bool:
    if a.engine != b.engine or (a.unit or "") != (b.unit or ""):
        return False
    if a.value is None or b.value is None:
        return (a.text or "").strip().lower() == (b.text or "").strip().lower() and a.value == b.value
    return math.isclose(a.value, b.value, rel_tol=rel, abs_tol=1e-12)


def build(reader: Any, rel_agree: float = 1e-6):
    def read(state: State) -> State:
        variants = ["C"] if state.get("retried") else ["A", "B"]
        reads = dict(state.get("reads", {}))
        errors = dict(state.get("errors", {}))
        for v in variants:
            try:
                reads[v] = reader.extract(state["image"], state["question"], v)
                errors.pop(v, None)
            except ReadError as exc:
                errors[v] = f"read {v}: {exc}"
        return {"reads": reads, "errors": errors}

    def compute(state: State) -> State:
        results = dict(state.get("results", {}))
        errors = dict(state.get("errors", {}))
        for v, r in state["reads"].items():
            if v in results:
                continue
            if not r.confident:
                errors[v] = f"read {v}: Patram not confident ({r.abstain_reason or 'no reason given'})"
                continue
            try:
                results[v] = REGISTRY[r.task](r)
            except (*ENGINE_ERRORS, UnitError, KeyError) as exc:
                errors[v] = f"read {v}: {type(exc).__name__}: {exc}"
        return {"results": results, "errors": errors}

    def agreed(state: State) -> Optional[EngineResult]:
        res = state.get("results", {})
        pairs = [("A", "B"), ("A", "C"), ("B", "C")]
        for x, y in pairs:
            if x in res and y in res and _same(res[x], res[y], rel_agree):
                return res[x]
        return None

    def route_after_compute(state: State) -> str:
        if agreed(state) is not None:
            return "check"
        return "abstain" if state.get("retried") else "retry"

    def retry(state: State) -> State:
        return {"retried": True}

    def check(state: State) -> State:
        return {"checks": checker.check(agreed(state))}

    def route_after_check(state: State) -> str:
        return "report" if all(c.passed for c in state["checks"]) else "abstain"

    def report(state: State) -> State:
        r = agreed(state)
        read_a = next(iter(state["reads"].values()))
        shown = r.text if r.value is None else f"{r.value:.6g}"
        lines = [
            f"Question: {state['question']}",
            f"Answer: {shown} {r.unit or ''}".rstrip(),
            f"Engine: {r.engine} (task '{read_a.task}', two independent reads agreed)",
            "Steps:", *[f"  - {s}" for s in r.steps],
            "Checks:", *[f"  - {'PASS' if c.passed else 'FAIL'} {c.name}" for c in state.get("checks", [])],
        ]
        out = OrchestratorResult(status="ANSWERED", answer=r.value, answer_text=r.text, unit=r.unit,
                                 scale=read_a.scale, engine=r.engine, steps=r.steps, checks=state.get("checks", []),
                                 report="\n".join(lines))
        return {"out": out}

    def abstain(state: State) -> State:
        reasons = list(state.get("errors", {}).values())
        res = state.get("results", {})
        if len(res) >= 2 and agreed(state) is None:
            reasons.append("independent reads gave different results: "
                           + ", ".join(f"{k}={v.value!r} {v.unit or ''}" for k, v in sorted(res.items())))
        failed = [c for c in state.get("checks", []) if not c.passed]
        reasons += [f"check failed: {c.name} ({c.detail})" for c in failed]
        reason = "; ".join(reasons) or "no agreeing result"
        out = OrchestratorResult(status="ABSTAIN", reason=reason, checks=state.get("checks", []),
                                 report=f"Question: {state['question']}\nNo answer given. Reason: {reason}")
        return {"out": out}

    g = StateGraph(State)
    for name, fn in [("read", read), ("compute", compute), ("retry", retry), ("check", check),
                     ("report", report), ("abstain", abstain)]:
        g.add_node(name, fn)
    g.add_edge(START, "read")
    g.add_edge("read", "compute")
    g.add_conditional_edges("compute", route_after_compute, {"check": "check", "retry": "retry", "abstain": "abstain"})
    g.add_edge("retry", "read")
    g.add_conditional_edges("check", route_after_check, {"report": "report", "abstain": "abstain"})
    g.add_edge("report", END)
    g.add_edge("abstain", END)
    return g.compile()


def solve(app, image: str, question: str) -> OrchestratorResult:
    return app.invoke({"image": image, "question": question})["out"]

"""Consistency checker: Z3 decides whether an engine's constraints hold.

Engines declare constraints (e.g. vertical equilibrium for a beam, SQL result
equals a plain-Python recomputation for a table). Z3 gets the values as exact
rationals and reports sat/unsat, so a failing check is a proof, not a heuristic.
The same mechanism takes form rules later (subtotals add up, dates in order).
"""
from __future__ import annotations

from fractions import Fraction

import z3

from .contract import Check, EngineResult


def _real(v: float) -> z3.RatNumRef:
    f = Fraction(v).limit_denominator(10**12)
    return z3.RealVal(f"{f.numerator}/{f.denominator}")


def check(result: EngineResult, rel_tol_equal: float = 1e-9) -> list[Check]:
    checks: list[Check] = []
    if result.value is not None and result.value != result.value:  # NaN
        return [Check(name="finite_result", passed=False, detail="result is NaN")]
    env = {name: z3.Real(name) for name in result.constraint_values}
    env["Abs"] = lambda x: z3.If(x >= 0, x, -x)
    for c in result.constraints:
        expr_text = c
        if "==" in c:  # equality of floats: allow a tiny relative tolerance
            lhs, rhs = c.split("==")
            expr_text = f"Abs(({lhs}) - ({rhs})) <= {rel_tol_equal} * (Abs({lhs}) + Abs({rhs})) + 1e-12"
        s = z3.Solver()
        for name, val in result.constraint_values.items():
            s.add(env[name] == _real(val))
        s.add(eval(expr_text, {"__builtins__": {}}, env))  # constraints come from our engines, not the model
        ok = s.check() == z3.sat
        detail = ", ".join(f"{k}={v:.6g}" for k, v in result.constraint_values.items())
        checks.append(Check(name=c, passed=ok, detail=detail))
    return checks

"""Formula engine: SymPy evaluates the expression, Pint carries the units.

The expression may only use the quantity names Patram read plus + - * / ** and
parentheses. Anything else (function calls, unknown names) is refused, so a
misread or invented variable stops the run instead of producing a number.
"""
from __future__ import annotations

import sympy
import ast

from ..contract import EngineResult, ReadOut
from ..units import Q_, UnitError, normalise_unit, to_quantity

_ALLOWED_FUNCS = {"Abs": sympy.Abs, "sqrt": sympy.sqrt}


class EngineError(ValueError):
    pass


_OK_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Name, ast.Load, ast.Constant, ast.Call,
             ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.USub, ast.UAdd)


def _check_ast(text: str) -> None:
    """Allow only numbers, names, + - * / **, parentheses and Abs()/sqrt()."""
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise EngineError(f"expression not understood: {text!r}") from exc
    for node in ast.walk(tree):
        if not isinstance(node, _OK_NODES):
            raise EngineError(f"expression contains {type(node).__name__}, which is not allowed")
        if isinstance(node, ast.Constant) and not isinstance(node.value, (int, float)):
            raise EngineError("only numeric constants are allowed")
        if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id in _ALLOWED_FUNCS):
            raise EngineError("only Abs() and sqrt() may be called")
        if isinstance(node, ast.Name) and node.id.startswith("_"):
            raise EngineError("names may not start with an underscore")


def run(read: ReadOut) -> EngineResult:
    if not read.expression:
        raise EngineError("formula task without an expression")
    known = {q.name: q for q in read.quantities}
    missing = [q.name for q in read.quantities if q.value is None]
    symbols = {name: sympy.Symbol(name) for name in known}
    _check_ast(read.expression)
    try:
        expr = sympy.sympify(read.expression, locals={**symbols, **_ALLOWED_FUNCS}, evaluate=False)
    except Exception as exc:
        raise EngineError(f"expression not understood: {read.expression!r}") from exc

    unknown = {str(s) for s in expr.free_symbols} - set(known)
    if unknown:
        raise EngineError(f"expression uses names that were not read: {sorted(unknown)}")
    used = {str(s) for s in expr.free_symbols}
    if used & set(missing):
        raise EngineError(f"expression needs values that could not be read: {sorted(used & set(missing))}")

    # Evaluate with Pint quantities so that adding metres to kilonewtons fails loudly.
    values = {name: to_quantity(known[name].value, known[name].unit) for name in used}
    f = sympy.lambdify([symbols[n] for n in sorted(used)], expr, modules=[{"Abs": abs}, "math"])
    try:
        out = f(*[values[n] for n in sorted(used)])
    except Exception as exc:  # pint DimensionalityError, ZeroDivisionError, ...
        raise EngineError(f"evaluation failed: {exc}") from exc

    if not hasattr(out, "magnitude"):
        out = Q_(out, "dimensionless")
    if read.answer_unit:
        try:
            out = out.to(normalise_unit(read.answer_unit))
        except Exception as exc:
            raise UnitError(f"cannot express result in {read.answer_unit}: {exc}") from exc
    elif out.dimensionless:
        out = out.to("dimensionless")

    steps = [f"expression: {read.expression}"]
    steps += [f"{n} = {values[n]:~P}" for n in sorted(used)]
    steps.append(f"result = {out:~P}")
    unit = None if out.dimensionless else f"{out.units:~P}"
    return EngineResult(engine="sympy+pint", value=float(out.magnitude), unit=unit, steps=steps)

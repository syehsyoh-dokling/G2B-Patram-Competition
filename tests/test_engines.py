"""Engine and orchestrator tests that need no GPU. Run: python -m pytest -q tests  (or python tests/test_engines.py)"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

for package in ("Pynite", "langgraph", "pint", "sympy"):  # only the first design needs them (requirements.txt)
    pytest.importorskip(package)
from patram_orch import checker  # noqa: E402
from patram_orch.contract import ReadOut  # noqa: E402
from patram_orch.engines import beam, formula, table  # noqa: E402
from patram_orch.engines.search import PageIndex  # noqa: E402
from patram_orch.graph import build, solve  # noqa: E402
from patram_orch.units import UnitError  # noqa: E402


def q(name, value, unit=None):
    return {"name": name, "value": value, "unit": unit}


def test_formula_pct_change():
    r = ReadOut(task="formula", question="% change in revenue", confident=True,
                quantities=[q("rev_2019", 120.0), q("rev_2018", 100.0)],
                expression="(rev_2019 - rev_2018) / rev_2018 * 100")
    assert abs(formula.run(r).value - 20.0) < 1e-9


def test_formula_units_and_conversion():
    r = ReadOut(task="formula", question="stress", confident=True, answer_unit="MPa",
                quantities=[q("F", 50, "kN"), q("A", 2500, "mm^2")], expression="F / A")
    assert abs(formula.run(r).value - 20.0) < 1e-9


def test_formula_refuses_mixed_dimensions():
    r = ReadOut(task="formula", question="x", confident=True,
                quantities=[q("F", 50, "kN"), q("L", 3, "m")], expression="F + L")
    try:
        formula.run(r)
    except formula.EngineError:
        return
    raise AssertionError("adding kN and m must fail")


def test_formula_refuses_unknown_names_and_calls():
    for expr in ["a + b", "__import__('os')", "a.__class__"]:
        r = ReadOut(task="formula", question="x", confident=True, quantities=[q("a", 1.0)], expression=expr)
        try:
            formula.run(r)
        except (formula.EngineError, UnitError):
            continue
        raise AssertionError(f"expression {expr!r} must be refused")


TABLE = [
    {"Item": "Revenue", "2019": "1,250", "2018": "1,000"},
    {"Item": "Cost of sales", "2019": "(700)", "2018": "(600)"},
    {"Item": "Gross profit", "2019": "550", "2018": "400"},
]


def test_table_sum_and_pct_change():
    r = ReadOut(task="table_aggregate", question="sum", confident=True, table=TABLE,
                aggregate={"op": "sum", "column": "2019", "rows": ["Revenue", "Cost of sales"]})
    res = table.run(r)
    assert res.value == 550.0
    assert all(c.passed for c in checker.check(res))
    r2 = ReadOut(task="table_aggregate", question="pct", confident=True, table=TABLE,
                 aggregate={"op": "pct_change", "column": "2019", "rows": ["Gross profit", "Revenue"]})
    assert abs(table.run(r2).value - (550 - 1250) / 1250 * 100) < 1e-9


def test_table_refuses_unknown_column():
    r = ReadOut(task="table_aggregate", question="x", confident=True, table=TABLE,
                aggregate={"op": "sum", "column": "2019; DROP TABLE t", "rows": []})
    try:
        table.run(r)
    except table.EngineError:
        return
    raise AssertionError("unknown column must be refused")


def test_beam_matches_closed_form():
    r = ReadOut(task="beam", question="M", target="max_moment", confident=True, answer_unit="kN*m",
                beam={"support": "simply_supported", "length": q("L", 6000, "mm"), "E": q("E", 200, "GPa"),
                      "I": q("I", 8360, "cm⁴"), "loads": [{"kind": "udl", "magnitude": q("w", 10, "kN/m")}]})
    res = beam.run(r)
    assert abs(res.value - 10 * 6**2 / 8) < 1e-6
    assert all(c.passed for c in checker.check(res))


def test_checker_catches_broken_equilibrium():
    from patram_orch.contract import EngineResult
    bad = EngineResult(engine="x", value=1.0, constraints=["Abs(R_left + R_right - total_load) <= 1e-6 * total_load"],
                       constraint_values={"R_left": 10.0, "R_right": 10.0, "total_load": 25.0})
    assert not checker.check(bad)[0].passed


def test_search_ranks_the_right_page():
    idx = PageIndex()
    idx.add("p1", "Consolidated balance sheet. Total assets 4,200. Total liabilities 2,900.")
    idx.add("p2", "Revenue by segment: cloud 1,250, devices 800. Revenue grew 25 percent.")
    idx.add("p3", "Notes on leases and depreciation of equipment.")
    assert idx.search("how much revenue did the cloud segment make", k=1)[0][0] == "p2"


class _StubReader:
    """Returns a fixed value of b per read variant."""

    def __init__(self, b_by_variant):
        self.b = b_by_variant

    def extract(self, image, question, variant="A"):
        return ReadOut(task="formula", question=question, confident=True, expression="a * b",
                       quantities=[q("a", 2.0), q("b", self.b[variant])])


def test_orchestrator_answers_when_reads_agree():
    out = solve(build(_StubReader({"A": 3.0, "B": 3.0, "C": 3.0})), "img", "x")
    assert out.status == "ANSWERED" and out.answer == 6.0


def test_orchestrator_rereads_once_then_answers():
    out = solve(build(_StubReader({"A": 3.0, "B": 30.0, "C": 3.0})), "img", "x")
    assert out.status == "ANSWERED" and out.answer == 6.0


def test_orchestrator_abstains_when_reads_keep_disagreeing():
    out = solve(build(_StubReader({"A": 3.0, "B": 30.0, "C": 0.3})), "img", "x")
    assert out.status == "ABSTAIN" and "different results" in out.reason


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("PASS", name)
            except Exception as exc:  # noqa: BLE001
                fails += 1
                print("FAIL", name, exc)
    sys.exit(1 if fails else 0)

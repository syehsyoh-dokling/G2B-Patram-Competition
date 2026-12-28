"""Beam engine: PyNite (MIT) finite-element analysis of a single-span beam.

All inputs are converted to SI with Pint first, so mm, cm^4, GPa and kN/m on the
page are handled the same way. The result is reported in kN, kN*m or mm unless
the question asks for another unit.
"""
from __future__ import annotations

from Pynite import FEModel3D

from ..contract import EngineResult, ReadOut
from ..units import Q_, normalise_unit, to_si

DEFAULT_UNIT = {
    "reaction_left": "kN",
    "reaction_right": "kN",
    "max_moment": "kN*m",
    "max_deflection": "mm",
}


class EngineError(ValueError):
    pass


def run(read: ReadOut) -> EngineResult:
    b = read.beam
    if b is None:
        raise EngineError("beam task without a beam")
    if read.target not in DEFAULT_UNIT:
        raise EngineError(f"beam engine cannot answer target {read.target!r}")
    for q in (b.length, b.E, b.I):
        if q.value is None:
            raise EngineError(f"{q.name} could not be read")

    L = to_si(b.length.value, b.length.unit, "[length]")
    E = to_si(b.E.value, b.E.unit, "[pressure]")
    I = to_si(b.I.value, b.I.unit, "[length]**4")
    if L <= 0 or E <= 0 or I <= 0:
        raise EngineError("length, E and I must be positive")

    m = FEModel3D()
    m.add_node("A", 0, 0, 0)
    m.add_node("B", L, 0, 0)
    m.add_material("mat", E=E, G=E / 2.6, nu=0.3, rho=0.0)
    m.add_section("sec", A=1e-2, Iy=I, Iz=I, J=1e-6)
    m.add_member("M1", "A", "B", "mat", "sec")
    if b.support == "simply_supported":
        m.def_support("A", True, True, True, True, False, False)
        m.def_support("B", False, True, True, False, False, False)
    else:  # cantilever fixed at the left end
        m.def_support("A", True, True, True, True, True, True)

    total = 0.0
    steps = [f"support={b.support}, L={L:g} m, E={E:.4g} Pa, I={I:.4g} m^4"]
    if not b.loads:
        raise EngineError("no loads were read")
    for i, ld in enumerate(b.loads):
        if ld.magnitude.value is None:
            raise EngineError(f"load {i + 1} magnitude could not be read")
        if ld.kind == "point":
            P = to_si(ld.magnitude.value, ld.magnitude.unit, "[force]")
            if ld.position is None or ld.position.value is None:
                raise EngineError(f"point load {i + 1} has no position")
            x = to_si(ld.position.value, ld.position.unit, "[length]")
            if not 0 <= x <= L:
                raise EngineError(f"point load {i + 1} at {x} m is outside the span")
            m.add_member_pt_load("M1", "Fy", -P, x)
            total += P
            steps.append(f"point load {P:g} N at x={x:g} m")
        else:
            w = to_si(ld.magnitude.value, ld.magnitude.unit, "[force]/[length]")
            m.add_member_dist_load("M1", "Fy", -w, -w)
            total += w * L
            steps.append(f"UDL {w:g} N/m over full span")

    m.add_load_combo("Combo 1", {"Case 1": 1.0})
    m.analyze_linear(check_statics=False)
    mem = m.members["M1"]
    RA = m.nodes["A"].RxnFY["Combo 1"]
    RB = m.nodes["B"].RxnFY["Combo 1"]
    Mmax = max(abs(mem.max_moment("Mz", "Combo 1")), abs(mem.min_moment("Mz", "Combo 1")))
    dmax = max(abs(mem.min_deflection("dy", "Combo 1")), abs(mem.max_deflection("dy", "Combo 1")))

    si = {"reaction_left": Q_(RA, "N"), "reaction_right": Q_(RB, "N"),
          "max_moment": Q_(Mmax, "N*m"), "max_deflection": Q_(dmax, "m")}
    unit = normalise_unit(read.answer_unit) if read.answer_unit else DEFAULT_UNIT[read.target]
    out = si[read.target].to(unit)
    steps += [f"R_left={RA:.6g} N, R_right={RB:.6g} N, M_max={Mmax:.6g} N*m, d_max={dmax:.6g} m",
              f"{read.target} = {out:~P}"]
    return EngineResult(
        engine="pynite",
        value=float(out.magnitude),
        unit=f"{out.units:~P}",
        steps=steps,
        # Vertical equilibrium must hold: reactions carry the whole load.
        constraints=[
            "Abs(R_left + R_right - total_load) <= 1e-6 * total_load + 1e-9",
            # Linear small-deflection theory only holds for small deflections. A result beyond
            # span/20 almost always means a misread value (e.g. I or E off by 10x).
            "d_max <= L / 20",
        ],
        constraint_values={"R_left": RA, "R_right": RB, "total_load": total, "d_max": dmax, "L": L},
    )

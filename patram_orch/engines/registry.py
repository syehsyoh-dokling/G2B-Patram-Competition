"""Engine registry. The orchestrator picks an engine by the task Patram read.

To add an engine (e.g. OpenSeesPy for nonlinear analysis), write a module with
run(read: ReadOut) -> EngineResult and add it here. Patram does not change.
"""
from . import beam, formula, lookup, table

REGISTRY = {
    "formula": formula.run,
    "table_aggregate": table.run,
    "beam": beam.run,
    "lookup": lookup.run,
}

ENGINE_ERRORS = (formula.EngineError, table.EngineError, beam.EngineError, lookup.EngineError)

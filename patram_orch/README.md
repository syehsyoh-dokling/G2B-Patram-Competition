# The first orchestrator: beam problems and tables

This was the first version of the idea "Patram reads, engines compute, code checks, or the system abstains". It is kept because
the engines and the contract are reusable. On beam problems Patram's answers did not fit the JSON contract (run of 22 Dec 2026),
so no result from it is reported. The measured systems are in `track1/dispatch`, `track2`, `track3` and `track4`.

Patram 1.5 reads the page. One orchestrator decides which engine computes the answer,
proves the result is consistent, and abstains when it is not sure. Patram never talks to
an engine directly, and never does the arithmetic.

```
page image ─► Patram 1.5 (read A, read B) ─► ORCHESTRATOR (LangGraph)
                                              ├─ engine registry: SymPy+Pint │ DuckDB │ PyNite │ lookup
                                              ├─ A and B must give the same result (else re-read once, else ABSTAIN)
                                              ├─ Z3 checks (equilibrium, SQL = Python, deflection < span/20)
                                              └─► report with engine numbers  │  ABSTAIN + reason
```

## Engines (all permissive licences)

| Task Patram reads | Engine | Licence | What it guarantees |
|---|---|---|---|
| `formula` | SymPy + Pint | BSD-3 | Only names that were read may appear; adding kN to m fails |
| `table_aggregate` | DuckDB | MIT | Columns/rows matched against the table; values are query parameters; re-checked in Python |
| `beam` | PyNiteFEA 3.3 | MIT | FE analysis in SI units; equilibrium proven by Z3 |
| `lookup` | identity | - | Exactly one value read from the page |
| Track 2 search | DuckDB BM25 in SQL | MIT | Offline, deterministic page ranking |
| checks | Z3 | MIT | Constraints proven sat/unsat over exact rationals |

Add an engine by writing `run(read) -> EngineResult` and registering it in
`patram_orch/engines/__init__.py`. The contract with Patram (`patram_orch/contract.py`) does not change.

## Run

```bash
pip install -r requirements.txt
python -m pytest -q tests                                        # no GPU (needs pytest)
python data/make_synthetic_beams.py --n 60 --out data/synthetic_beams
python -m patram_orch.run_eval --dataset synthetic_beams --data-dir data/synthetic_beams --reader mock   # pipeline test only
python -m patram_orch.run_eval --dataset synthetic_beams --data-dir data/synthetic_beams --reader hf     # Patram, GPU
python -m patram_orch.run_eval --dataset tatdqa --data-dir path/to/tatdqa --reader hf --limit 200
```

`run_eval.py` scores two systems on the same items and prints one table:
**baseline** (Patram answers directly) and **orchestrator**. Metrics: coverage,
accuracy on answered items, **silent error rate** (answered and wrong, over all items), accuracy over all items.

Patram 1.5 weights are gated on Hugging Face: request access, then set `HF_TOKEN`.
Full BF16 needs 20 GB+; on Kaggle use GPU T4 x2 with `--dtype float16` (T4 has no BF16).
For vLLM: `vllm serve bharatgenai/Patram1.5-7B --dtype half --tensor-parallel-size 2`, then `--reader vllm`.

## Data

- **Synthetic beam problems** (`data/make_synthetic_beams.py`): printed problem + diagram,
  mixed units. Gold answers from closed-form formulas, independent of the FE engine.
- **TAT-DQA** (CC BY 4.0): financial report pages with numerical questions. Evaluate on dev; never train on test.
  Download from the official link in github.com/NExTplusplus/TAT-DQA. The loader checks field names on first use.

No real Aadhaar, PAN, bank or medical documents are used.

You are working on a Linux VM.

## Your Task
Implement equilibrium solvers for three progressively harder two-player zero-sum games and save one combined `results.json`.

## Visible Input
- Authoritative problem specification: `base/input/problem_spec.md`
- Solve-time runtime manifest: `base/input/runtime_env/pyproject.toml`
- Solve-time runtime lockfile: `base/input/runtime_env/uv.lock`

## Runtime Entry Points
- Bootstrap the staged NumPy runtime with `base/software/bootstrap_runtime.sh`
- Run Python with staged task dependencies using `base/software/python_with_task_deps.sh`

## What You Must Produce
Write exactly one file at `base/output/results.json`.

The JSON must contain top-level keys `tier1`, `tier2`, and `tier3`:
- `tier1`: matrix-game equilibrium value, row/column mixed strategies, and row/column support indices
- `tier2`: Kuhn poker CFR iterations, final exploitability, average strategy, game value estimate, and information-set count
- `tier3`: 4-rank Leduc MCCFR iterations, final exploitability, full average strategy map, information-set count, and exact game parameters

## Rules
- Read `base/input/problem_spec.md` first and follow it closely.
- Do not modify any files under `base/input`.
- Do not write outside `base/output`.
- Use only the staged local inputs and the software already available on this VM.

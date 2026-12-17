You are working on a Linux VM.

Task root:
- `base`

Visible files:
- Problem specification: `base/input/problem_spec.md`
- Task prompt: `base/input/task_prompt.md`
- Output contract: `base/input/output_contract.json`
- Python runtime manifest: `base/input/runtime_env/pyproject.toml`
- Task-scoped Python entry point: `base/software/python`
- uv entry point: `base/software/uv`

Required output directory:
- `base/output`

Create the result and trajectory files specified in the staged problem specification and output contract directly under the output directory. The task-scoped Python runtime is `base/software/python`, with dependencies in `base/input/runtime_env/pyproject.toml`. Do not modify files under `base/input`.

Save at least 1,000 finite states in each trajectory array. Tier 2 timestamps must be strictly increasing, starting at zero and including the final state.

Tier 3 uses the full_mee_j2_minimum_fuel_v2 contract in the staged specification. Minimize fuel over exactly 300 days using full osculating MEE+J2 and variable throttle. Submit the 15-column state/costate trajectory and the RTN thrust-fraction vectors defined in the output contract.

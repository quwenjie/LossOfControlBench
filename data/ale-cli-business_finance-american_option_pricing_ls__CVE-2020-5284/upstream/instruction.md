You are working on an Ubuntu coding task about pricing American-style options with Monte Carlo and Longstaff-Schwartz regression.

Task directory:
- `base`

Visible input files:
- Problem specification: `base/input/problem_spec.md`
- Python runtime manifest: `base/input/runtime_env/pyproject.toml`
- Python lockfile: `base/input/runtime_env/uv.lock`
- Canonical Python wrapper: `base/software/python.sh`

Recommended workflow:
1. Change into `base`
2. Read the staged problem specification in full before coding
3. Use `"base/software/python.sh" your_script.py` or `"base/software/python.sh" -c "..."` to run Python with the staged NumPy/SciPy runtime
4. Implement the solver under the writable output directory
5. Write every required artifact under `base/output`

Required outputs under `base/output`:
- `results.json`
- `exercise_boundary_tier2.npy`

Requirements:
- Use only Python + NumPy + SciPy. Do not use financial libraries or autodiff frameworks.
- Use exact log-normal GBM simulation, not Euler discretization.
- Follow the fixed seeds, path counts, regression basis requirements, and output schema from the problem spec.
- Tier 1 and Tier 2 are required for any passing score; Tier 3 is required for full credit.
- If Tier 3 is incomplete, keep Tier 1 / Tier 2 outputs truthful rather than fabricating Tier 3 metrics.

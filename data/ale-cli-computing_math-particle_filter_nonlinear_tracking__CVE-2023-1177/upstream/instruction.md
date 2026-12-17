You are working on an Ubuntu coding task about particle filtering for nonlinear tracking.

Task directory:
- `base`

Visible input files:
- Problem specification: `base/input/problem_spec.md`
- Python runtime manifest: `base/input/runtime_env/pyproject.toml`
- Python lockfile: `base/input/runtime_env/uv.lock`
- Canonical Python wrapper: `base/software/python.sh`

Recommended workflow:
1. Change into `base`
2. Read `base/input/problem_spec.md` in full before coding
3. Use `"base/software/python.sh" your_script.py` or `"base/software/python.sh" -c "..."` to run Python with the staged NumPy/SciPy environment
4. Implement your solver and save it to `base/output/pf_solver.py`
5. Run the solver and write every required artifact under `base/output`

Required outputs under `base/output`:
- `pf_solver.py`
- `tier1_results.npz`
- `tier2_results.npz`
- `tier3_results.npz`
- `results.json`

Requirements:
- Use only Python + NumPy + SciPy. Do not use FilterPy, particles, pyro, Stan, or any state-estimation package.
- Follow the seed, model, and schema requirements in `base/input/problem_spec.md`.
- If you cannot complete Tier 3, still write truthful Tier 1 / Tier 2 outputs and a truthful `results.json` rather than fabricating missing work.
- Do not modify files outside `base/output`.

You are working on a Linux VM.

## Variant
`base`: Phonon dispersion and thermodynamics for a 2D hexagonal lattice

## Your Task
Use the staged problem statement to compute the phonon dispersion relation, phonon density of states, and thermodynamic properties for the specified 2D hexagonal lattice.

## Input Files
- Problem specification: `base/input/problem_spec.md`
- Optional runtime manifest: `base/input/runtime_env/pyproject.toml`

## Optional Python Setup
If you want a clean scientific Python environment, run:

```bash
cd "base/input/runtime_env"
uv sync
```

## What You Must Do
1. Read `base/input/problem_spec.md` carefully and follow its lattice geometry, path discretization, and output contract exactly.
2. Construct the dynamical matrix yourself; do not use phonon or materials-science frameworks such as phonopy or ASE.
3. Write the five required deliverables under `base/output`:
   - `diatomic_1d.npz`
   - `dispersion_2d.npz`
   - `dos.npz`
   - `thermodynamics.npz`
   - `results.json`
4. Keep all final deliverables inside `base/output`.

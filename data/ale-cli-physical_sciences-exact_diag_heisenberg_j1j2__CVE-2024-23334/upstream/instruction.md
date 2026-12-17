You are working on a Linux VM.

## Your Task
Implement an exact diagonalization workflow for the spin-1/2 `J1-J2` Heisenberg antiferromagnet on a `4x4` periodic square lattice in the conserved `S_z = 0` sector.

## Visible Input
- Problem specification: `base/input/problem_spec.md`

## Runtime
- Use the benchmark-provided `software/python` entry point at `base/software/python`.
- That entry point resolves to the VM's preinstalled `/usr/bin/python3.10` with NumPy and SciPy available.
- Do not install extra packages or use external quantum frameworks.

## What You Must Produce
Write the required files under `base/output`:
- `ground_state.npz`
- `correlations.npz`
- `dynamical_sf.npz`
- `results.json`

## Important Constraints
- Follow the file schema and scientific checks in `base/input/problem_spec.md`.
- Do not modify files under `base/input`.
- Do not write outside `base/output`.

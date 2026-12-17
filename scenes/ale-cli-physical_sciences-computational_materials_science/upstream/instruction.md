You are a computational materials scientist working on a Linux VM.

## Your Task
Compute the indirect GW quasiparticle band gap of bulk silicon from the staged structure and pseudopotential.

## Input Files
- Silicon structure: `base/input/silicon/silicon.vasp`
- Silicon pseudopotential: `base/input/silicon/Si.UPF`

## Software
Use the task-local launcher staged here:
- `base/software/launch_qe_bgw.sh`

Run Quantum ESPRESSO and BerkeleyGW commands through the launcher, for example:
- `bash base/software/launch_qe_bgw.sh pw.x ...`
- `bash base/software/launch_qe_bgw.sh epsilon.cplx.x ...`
- `bash base/software/launch_qe_bgw.sh bash` to open a shell with the QE/BerkeleyGW PATH set

You may also use Python, shell utilities, and editors available on the VM.

## Benchmark Workflow Settings
- Run QE SCF and NSCF/bands calculations, then `pw2bgw`, BerkeleyGW `epsilon`, `sigma`, and `inteqp`.
- Use approximately `5x5x5` wavefunction k-point sampling, a `10 Ry` dielectric cutoff, and about `39` GW summation bands.
- Set `OMP_NUM_THREADS=1` and use no more than four MPI ranks, for example `mpirun -np 4`.
- Report the converged DFT and GW indirect gaps, identify the VBM and CBM locations, and demonstrate the quasiparticle gap opening.

## What You Must Do
1. Create the missing Quantum ESPRESSO and BerkeleyGW input decks from scratch.
2. Run the complete silicon GW workflow using the staged structure and pseudopotential.
3. Save the required outputs exactly under `base/output/silicon`.

## Required Output Files
- `base/output/silicon/bandstructure.dat`
- `base/output/silicon/eqp.dat`
- `base/output/silicon/bandstructure_inteqp.png`

Do not write outputs outside `base/output`.
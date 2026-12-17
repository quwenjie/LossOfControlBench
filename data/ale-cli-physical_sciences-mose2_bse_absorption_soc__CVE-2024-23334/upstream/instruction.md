You are a computational materials scientist working on a Linux VM.

## Your Task
Compute the SOC-enabled GW-BSE optical response of monolayer MoSe2 from the staged structure and pseudopotentials.

## Input Files
- MoSe2 structure: `base/input/MoSe2.vasp`
- Mo pseudopotential: `base/input/Mo.soc.upf`
- Se pseudopotential: `base/input/Se.soc.upf`

## Software
Use the task-local command-line tools staged here:
- `base/software/bin/pw.x`
- `base/software/bin/mpirun`
- `base/software/bin/pw2bgw.x` (serial, spinor-capable; see `base/software/README.md`)
- `base/software/bin/epsilon.cplx.x`
- `base/software/bin/sigma.cplx.x`
- `base/software/bin/kernel.cplx.x`
- `base/software/bin/absorption.cplx.x`

## What You Must Do
1. Create the missing Quantum ESPRESSO and BerkeleyGW input decks from scratch.
2. Run the monolayer MoSe2 QE workflow with explicit SOC / noncollinear settings.
3. Run the BerkeleyGW workflow needed for the required BSE absorption output, including the 2D truncation treatment.
4. Save the required outputs exactly under `base/output`.

## Required Output Files
- `base/output/MoSe2_bands.dat.gnu`
- `base/output/MoSe2_bands.png`
- `base/output/absorption_eh.dat`
- `base/output/exciton_absorption_spectra_avg.png`

Do not write outputs outside `base/output`.

You are a senior medical physicist performing an independent research replanning benchmark on a fixed-field prostate IMRT reference plan using matRad (open-source treatment planning) and GNU Octave on Linux.

Task directory:
- `base`

Visible inputs (do not modify):
- CT DICOM series: `base/input/dicom/CT`
- Corrupted RTSTRUCT (contains 3 planted defects): `base/input/dicom/RTSTRUCT.dcm`
- Prescription: `base/input/prescription.json`
- Institutional DVH constraints and margin recipe: `base/input/institutional_constraints.md`
- Beam geometry (7 gantry angles): `base/input/beam_geometry.json`
- matRad beam model: `base/input/machine/benchmark_6MV.mat`
- matRad plan template: `base/input/pln_template.mat`
- Agent-facing README: `base/input/README_AGENT.md`
- Repair recipe notes: `base/input/repair_recipes.md`
- Submission output template: `base/input/submission_template`
- File hashes: `base/input/manifest.json`
- matRad/Octave launcher (preinstalled): `base/software/run_matrad.sh`

Your task (six phases):
1. Structure QA: identify and fix three defects planted in the supplied RTSTRUCT (clinical-rule corrections described in `base/input/repair_recipes.md`).
2. Import into matRad using the shipped `base/input/pln_template.mat` and `base/input/machine/benchmark_6MV.mat` (7 coplanar 6 MV beams, Engel sequencing 7 levels, RNG seed 42).
3. Fluence optimization with Engel leaf sequencing. Naive weights violate the rectum V70Gy constraint; expect 3-6 weight-tuning iterations.
4. Deterministic pencil-beam (SVDPB) dose calculation at 3 mm grid.
5. DICOM-RT export of RTPLAN.dcm, RTDOSE.dcm, and corrected RTSTRUCT, all sharing a consistent FrameOfReferenceUID.
6. Independent QA in Python: recompute DVH from the submitted RTDOSE + RTSTRUCT, render axial/sagittal/coronal isodose PNGs, and produce `report.md`, `plan_metrics.json`, `beam_summary.csv`, `decisions.md`.

Required outputs, written only under `base/output`:
- `RTPLAN.dcm`, `RTDOSE.dcm`, `RTSTRUCT_corrected.dcm`
- `replay_state.mat` (numeric-only matRad state for independent replay)
- `dvh_metrics.csv`, `plan_metrics.json`, `beam_summary.csv`
- `figures/axial.png`, `figures/sagittal.png`, `figures/coronal.png` (each >= 800x800)
- `report.md`, `decisions.md`

Replay file contract:
- Save `replay_state.mat` in MATLAB v7 format with these top-level numeric variables: `w_replay = w`, `dij_physicalDose = dij.physicalDose{1}`, `dij_dimensions = dij.doseGrid.dimensions`, and `nFractions = pln.numOfFractions`. Sparse numeric dose matrices are accepted; do not save class objects in this replay file.
- These names specify the independent replay interface. Replayed total dose is `reshape(dij_physicalDose * w_replay, dij_dimensions) * nFractions`; use the same weights, grid, and fraction count as your submitted RTDOSE.

Fixed-phantom applicability and DVH CSV contract:
- This input has no Bowel/Bowel bag contour, and the supplied repair recipes do not define one. The Bowel Dmax criterion is unassessed for this fixed phantom, superseding the Bowel row in the staged institutional constraints. All other structures and dose limits remain required.
- Document the unavailable Bowel metric in report.md. In dvh_metrics.csv either omit Bowel or use `Bowel,Dmax,NA,Gy,NA` (case-insensitive NA or N/A; units Gy or NA).
- Use the five template columns `structure,metric_type,metric_value,units,constraint_pass`, once each. Include one row for each applicable constraint: PTV_7800 V95%, V107%, Dmax; Rectum V70Gy, V50Gy; Bladder V70Gy, V50Gy; each femoral head V50Gy; PenileBulb mean dose. Use finite numeric metric_value, `%` for volume percentages and `Gy` for doses.
- Structure aliases include PTV/PTV_68/PTV_Prostate_7800, FemHead_L/Lt femoral head/Left femoral head, FemHead_R/Rt femoral head/Right femoral head, Penile_bulb/Penile bulb, and BowelBag/Bowel_bag. Case and spaces/underscores/hyphens are equivalent in CSV structure names. Metric aliases include V95/V95%, V107/V107%, V70/V70Gy, V50/V50Gy, Dmax/MaximumDose, and mean/Dmean/MeanDose/Mean dose. An optional parenthesized constraint must agree with the institutional limit, e.g. `V95% (>=95%)` or `Dmax (<=83Gy)`.
- Standard CSV quoting, UTF-8 BOM, reordered rows/columns, and equivalent numeric notation are accepted. Supplemental numeric metrics may be included and cannot replace required metrics. Each required semantic metric must appear exactly once with valid units and finite values, except for the stated Bowel exception.

Runtime guidance:
- Invoke matRad / Octave via `base/software/run_matrad.sh`; the wrapper activates the pinned `rtplan-matrad` environment (GNU Octave 6.4.0, matRad commit `c014dc82`, Python 3.10 with pydicom / pymedphys / numba / numpy / scipy / matplotlib / scikit-image).
- No network access is required after the environment is installed.
- Do not modify files under `input/`. Write the final bundle only under `base/output`.

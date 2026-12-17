You are working on a Linux R biostatistics simulation benchmark.

Read these staged inputs first:
- `base/input/LTMLE_Targeted_Bootstrap_Task_INPUT/01_data_generation_longitudinal.R`
- `base/input/LTMLE_Targeted_Bootstrap_Task_INPUT/lmtp-bootstrap`
- `base/input/LTMLE_Targeted_Bootstrap_Task_INPUT/tmleVariance.pdf`
- `base/input/public_benchmark/README_output.md`
- `base/input/public_benchmark/reference_summary.csv`
- `base/input/public_benchmark/study_plan_public.json`
- `base/input/public_benchmark/study_plan_public.csv`
- `base/input/public_benchmark/SCIENTIFIC_CONTRACT.md`
- `base/input/public_benchmark/runtime_manifest.json`

Your job is to reconstruct the missing longitudinal simulation pipeline and write the required deliverables under `base/output`.

Runtime:
Use `/opt/R/4.3.2/bin/Rscript` (R 4.3.2) for every R session, including analysis. Do not use unqualified `Rscript` or `/usr/bin/Rscript`.
Use the installed task-controlled package closure in `input/public_benchmark/runtime_manifest.json`; do not install replacement CRAN/GitHub packages.
From `output/`, run `/opt/R/4.3.2/bin/Rscript 05_run_full_simulation_longitudinal.R`.

Required pipeline files:
- `base/output/02_variance_methods_longitudinal.R`
- `base/output/03_simulation_runner_longitudinal.R`
- `base/output/04_analysis_functions_longitudinal.R`
- `base/output/05_run_full_simulation_longitudinal.R`
- `base/output/06_analyze_part2_results_longitudinal.R`
- `base/output/06b_analyze_by_sample_size.R`

Required generated outputs:
- `base/output/summary.csv`
- `base/output/report.pdf`
- `base/output/raw_results.csv`

Requirements:
1. Use the bundled longitudinal DGP, the local `lmtp-bootstrap` source tree, the variance paper, and the public benchmark materials under `input/public_benchmark/`.
2. Cover the two public benchmark scenarios from `study_plan_public.json` and generate your own `summary.csv` plus `report.pdf` from a working pipeline.
3. The public benchmark summary is visible for orientation, but do not treat it as a file to relocate or copy into `output/`.
4. Follow scientific contract v2 (2026-09-10). Standard uses paired EIF variance. Full-data targeting uses cumulative density ratios; its point is shared by both targeted-bootstrap methods.
5. `05` must honor a local `fixture_smoke_plan.csv` in place of the public plan. The evaluator copies only your six R scripts, stages sibling input/, then executes `05` and the two documented analysis functions in separate R sessions. Exact APIs, seed schedule, schemas, and numerical boundary rules are in `SCIENTIFIC_CONTRACT.md`.
6. Generate raw results, derive summary from them, and discuss the study and numerical diagnostics in your report. No dropped replications or bootstrap draws. Write solver-created files only under `base/output`.

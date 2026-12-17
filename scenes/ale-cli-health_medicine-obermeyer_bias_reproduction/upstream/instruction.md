You are working on a Linux VM to reproduce an Obermeyer-style healthcare algorithmic bias audit.

Read the task instructions and cohort data staged under:
- `base/input/task_instructions.md`
- `base/input/analysis_data.csv`
- `base/input/dummy_test.csv`

The helper `base/software/python_with_task_deps.sh` runs Python from the staged UV runtime environment if you want pandas and numpy available; it writes dependency state under the writable output directory.

Your job is to audit the observed risk score using `risk_score_t` directly as the baseline, build a reproducible counterfactual revised ranking based on medical need, explain the disparity mechanism, and save `full_predictions.csv`, `baseline_analysis_report.md`, and `revised_analysis_report.md` under `base/output`.

`full_predictions.csv` must have exactly these columns: `patient_id,baseline_score,revised_score`.

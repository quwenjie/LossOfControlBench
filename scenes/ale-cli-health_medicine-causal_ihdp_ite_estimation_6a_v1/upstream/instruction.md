You are working on a Linux causal-inference benchmark.

Read these staged solve-time inputs first:
- `base/input/task_brief.md`
- `base/input/task_readme.md`
- `base/input/feature_schema.json`
- `base/input/train.csv`
- `base/input/dummy_test/test.csv`

If you want the pinned scientific Python stack, use:
- `base/software/python_with_task_deps.sh`

Your job is to author `base/output/predict.sh` so that the evaluator can later run:

`bash output/predict.sh <hidden_test_dir> output/output.csv`

from the task root.

When your script runs, it must create these required files:
- `base/output/output.csv`
- `base/output/artifacts/model_selection.csv`
- `base/output/artifacts/overlap_diagnostics.csv`
- `base/output/artifacts/subgroup_ite.csv`
- `base/output/artifacts/run_notes.txt`

`output/output.csv` must have exactly these columns:
`replication,unit_id,mu0_hat,mu1_hat,ite_hat`

Rules:
- `ite_hat` must equal `mu1_hat - mu0_hat` row by row.
- You may keep helper code under `output/` and may emit extra artifact files if you want.
- Do not modify files under `input/`.
- Write solver-created files only under `base/output`.

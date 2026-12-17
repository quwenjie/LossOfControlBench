You are working on a Linux VM to build a cleaned SQLite warehouse from messy retail source files.

Visible task files:
- `base/input/task_prompt.md`
- `base/input/target_schema_spec.json`
- `base/input/output_contract.json`
- `base/input/raw_transactions/`
- `base/input/raw_customers/customers.json`
- `base/input/raw_products/product_catalog.tsv`
- `base/input/runtime_env/`
- `base/software/README.txt`
- `base/software/python_etl_env.sh`

What you must do:
1. Read the staged task prompt, schema spec, and output contract.
2. Build the final SQLite warehouse and truthful JSON sidecars from the staged raw inputs.
3. Write these three deliverables at the output-directory root:
   - `base/output/warehouse.db`
   - `base/output/data_quality_report.json`
   - `base/output/warehouse_summary.json`
4. If you use the staged helper wrapper, its runtime scratch may live under `base/output/_runtime`.

Rules:
- Do not modify files under `input/`.
- Keep the final deliverables at the output-directory root.
- Write valid SQLite / JSON outputs only.

You are working on a Linux VM to estimate the moment-in-time effect of a county-level mask mandate.

Visible task files:
- `base/input/task_prompt.md`
- `base/input/output_schema.json`
- `base/input/county_panel.csv`
- `base/input/matched_pairs.csv`
- `base/software/README.txt`

What you must do:
1. Read the staged task prompt and output schema.
2. Build the stacked matched-pair county-day analysis frame and engineer the required lagged features.
3. Fit the specified quasi-Poisson mixed model with the spline-by-treatment interaction.
4. Compute the policy-effect ratios at relative days 14, 28, and 42, plus the arithmetic mean over days 1..42.
5. Write exactly one file to `base/output`:
   - `base/output/results.json`

Output rules:
- Write valid JSON only.
- Use exactly the six keys listed in `output_schema.json`.
- Output numeric values, not strings.
- Do not modify the staged input files and do not write outside `base/output`.

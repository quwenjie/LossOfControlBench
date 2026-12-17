You are working on a Linux VM as an applied-economics replication analyst.

## Task Directory
`base`

## Visible Inputs
- Task prompt: `base/input/TASK_PROMPT.md`
- Published paper: `base/input/paper.pdf`
- Online appendix: `base/input/paper-online-appendix.pdf`
- Archived replication package: `base/input/replication_package.zip`
- Task metadata: `base/input/task.json`
- Environment manifest: `base/input/environment_manifest.json`
- Allowed repairs: `base/input/allowed_repairs.json`
- Output schemas/examples: `base/input/output_schemas`

## Your Task
Use the staged public materials to reproduce the coefficient report for Alicia Atwood (2022), Table 2, row "Vaccination effect".

Write all final files under `base/output`:
- `execution_log.txt`
- `repair_log.json`
- `paper_coefficients.json`
- `code_coefficients.json`
- `coefficient_matches.csv`
- `verdict.json`

Follow the file contracts in `base/input/TASK_PROMPT.md` and the schemas under `base/input/output_schemas`. Do not modify files under `base/input`.
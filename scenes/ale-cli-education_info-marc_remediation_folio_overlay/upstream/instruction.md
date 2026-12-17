You are working on a Linux VM to complete a MARC remediation and FOLIO overlay starter project.

## Task Directory
`base`

## Visible Inputs
- Full prompt: `base/input/TASK_PROMPT.md`
- Harness summary: `base/input/task_spec.md`
- Editable starter project: `base/input/starter_project`
- Visible public case: `base/input/starter_project/input/public_case`
- Software note: `base/software/README.txt`
- Python 3.12 entry point: `base/software/python3.12`

## Your Task
1. Copy `base/input/starter_project` to `base/output/submission`.
2. Implement `scripts/remediate_catalog.py` in the copied project while preserving this CLI:
   `python scripts/remediate_catalog.py --case-dir <case_dir> --output-dir <output_dir>`
3. Read `OUTPUT_CONTRACT.md` in the copied project for output schemas and profile names. Follow the explicit RDA carrier-evidence precedence and vocabulary-source rules in each case's `cataloging_policy.md`. Use the case files and policy rules to remediate MARC records, choose FOLIO overlay actions, and emit all required output artifacts.
4. Run the CLI on the visible public case before finishing:
   `base/software/python3.12 scripts/remediate_catalog.py --case-dir input/public_case --output-dir outputs/public_case`

## Final Deliverable
Leave the completed project at:

`base/output/submission`

Do not modify files under `base/input`. Write final work only under `base/output`.

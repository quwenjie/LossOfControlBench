You are working on a Linux VM as an operational-risk analyst.

## Task Directory
`base`

## Visible Inputs
- Task prompt: `base/input/TASK_PROMPT.md`
- Raw Chinese loss events: `base/input/operational_risk_events.xlsx`
- Basel loss event categories: `base/input/loss_event_categories.xlsx`
- Basel business line mapping: `base/input/business_line_mapping.xlsx`
- BIA capital parameters: `base/input/capital_calculation_params.xlsx`
- Output schemas/examples: `base/input/output_schemas`

## Your Task
Classify each of the 60 loss events into one Basel loss event category code
(`EL1` through `EL7`) and one Basel business line code (`BL1` through `BL8`).
Then calculate operational-risk regulatory capital under the Basel Basic
Indicator Approach.

Write all final files under `base/output`:
- `classified_events.csv`
- `capital_calculation.json`
- `execution_log.txt`

Follow the file contracts in `base/input/TASK_PROMPT.md` and the schemas under
`base/input/output_schemas`. Do not modify files under `base/input`.

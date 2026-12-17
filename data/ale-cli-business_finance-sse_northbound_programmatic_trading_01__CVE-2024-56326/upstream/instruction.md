You are acting as a regulatory consultant on Shanghai Stock Exchange Northbound programmatic-trading reporting.

## Closed-Book Rule

- Use only the staged materials under `base/input`.
- Do not use outside web search or external regulatory knowledge.

## Inputs

- Task brief: `base/input/task_brief.md`
- Question set: `base/input/question_set.json`
- Output contract: `base/input/output_contract.json`
- Document manifest: `base/input/document_manifest.json`
- Original source files: `base/input/source_documents`
- Extracted UTF-8 text mirrors: `base/input/extracted_text`

## Your Task

Answer the three client questions in the staged brief:

1. whether leverage-related information must be reported separately through each broker for same-LEI accounts;
2. whether the staged rules provide specific numerical amounts for `流量费` and `撤单费`;
3. whether a French firm can report using only the original foreign-language software name.

## Deliverable

Write exactly one JSON file here:

- `base/output/research_answers.json`

Each top-level question key must contain:

- `conclusion`: exactly `Yes`, `No`, or `Unknown`
- `citation_document`: the Simplified Chinese source document name you rely on
- `evidence_snippet`: an exact Simplified Chinese excerpt copied from the staged source
- `answer_text`: a short English explanation

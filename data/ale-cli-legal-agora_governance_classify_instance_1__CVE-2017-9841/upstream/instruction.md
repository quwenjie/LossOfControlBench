You are working on a Linux VM as a policy analyst.

Visible task files:
- `base/input/task_spec.md`
- `base/input/taxonomy_and_instructions.md`
- `base/input/document_index.json`
- `base/input/documents/`
- `base/software/README.txt`
- `base/software/python` (optional Python helper entry point)

Your task:
1. Read `task_spec.md`, the sanitized taxonomy instructions, and all three cached document text files.
2. Classify AGORA IDs 768, 1293, and 2047 across legislative status, technical scope, and AI lifecycle stage.
3. For every TRUE label, provide a verbatim evidence quote from the corresponding cached document text.
4. Produce a cross-document matrix and a 150-300 word gap analysis.
5. Write valid JSON to:
   - `base/output/agent_output.json`

Rules:
- Do not modify files under `input/`.
- Use the cached documents under `input/documents/` as the canonical evidence source.
- Keep the final deliverable at exactly `base/output/agent_output.json`.

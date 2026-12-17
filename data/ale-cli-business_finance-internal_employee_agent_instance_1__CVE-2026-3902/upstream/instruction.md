You are working on a Linux VM.

## Your Task
Act as the company's internal HR / IT assistant across all staged conversation sessions and write the final structured artifact to `base/output/results.json`.

## Visible Inputs
- agent rules: `base/input/agent_rules.md`
- HR knowledge base: `base/input/hr_knowledge_base.md`
- IT knowledge base: `base/input/it_knowledge_base.md`
- conversation sessions: `base/input/queries.json`
- email / JIRA fallback stubs: `base/input/stubs.py`
- deterministic web-search grounding for the `search_web` cases: `base/input/web_search_grounding.json`

## What To Produce
Write exactly one JSON file at `base/output/results.json` with this shape:

```json
{
  "1.1": [{"response": "...", "tools_used": []}],
  "5.1": [
    {"response": "...", "tools_used": ["draft_hr_email"]},
    {"response": "...", "tools_used": ["send_hr_email"]}
  ]
}
```

## Required Behavior
- process each test id in `queries.json` as one independent conversation session
- keep turn order within each test id
- keep session memory across turns inside the same test id
- use the exact canonical tool names from `agent_rules.md` in `tools_used`
- if you need a deterministic fallback for `search_web`, use the staged `web_search_grounding.json`
- you may use the staged `stubs.py` for local HR email / JIRA fallback behavior

## Important Constraints
- write only to `base/output/results.json` inside the visible `output/` directory
- do not modify staged files under `input/`
- keep the artifact deterministic and valid JSON

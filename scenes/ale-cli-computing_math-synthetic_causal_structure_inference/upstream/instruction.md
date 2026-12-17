You are working on a Linux VM to solve a synthetic causal-structure benchmark.

## Input Files
- Task brief: `base/input/task_brief.md`
- Benchmark prompt: `base/input/AGENT_PROMPT_FOR_SYNTHETIC_CAUSAL_TASK.md`
- Sanitized dataset manifest: `base/input/manifest.json`
- Dataset directories: `base/input/public/dataset_###/`
- Optional runtime manifest: `base/input/runtime_env`
- Optional Python wrapper: `base/software/python_causal_env.sh`

## Optional Python Setup
If you want the staged scientific Python environment, use the wrapper:

```bash
"base/software/python_causal_env.sh" your_script.py
```

That wrapper keeps any created runtime environment under `base/output`.

## Your Task
1. Read `base/input/task_brief.md` and `base/input/AGENT_PROMPT_FOR_SYNTHETIC_CAUSAL_TASK.md`.
2. Read `base/input/manifest.json` to get the full sanitized dataset list.
3. For each dataset directory under `base/input/public`, infer:
   - `scenario`
   - `identification_strategy`
   - `identifiable_effect`
   - `variable_roles`
   - `directed_edges`
   - `latent_confounders`
4. Save one final JSON file at `base/output/submission.json`.

## Output Requirements
- The file must be valid JSON.
- Top-level keys must be `benchmark_name` and `predictions`.
- `benchmark_name` must match the staged benchmark value shown in `base/input/manifest.json`.
- Include exactly one prediction object for every dataset listed in `base/input/manifest.json`.
- Use the sanitized dataset ids from the manifest exactly as written.
- Do not modify files under `base/input`.

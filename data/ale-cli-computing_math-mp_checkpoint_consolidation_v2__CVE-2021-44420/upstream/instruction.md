You are working on a Linux checkpoint-consolidation task.

## Task Directory
`base`

## Visible Inputs
- Checkpoint shards: `base/input/checkpoints`
- Framework source: `base/input/framework`
- Reference model code: `base/input/reference_model/model.py`
- Reference model config: `base/input/reference_model/config.json`
- Expected checkpoint key names: `base/input/reference_output/expected_keys.json`
- Detailed instructions: `base/input/task_instructions.md`
- Optional runtime manifest: `base/input/runtime_env/pyproject.toml` and `base/input/runtime_env/uv.lock`

## Variant Facts
- Variant: `base` (Base)
- Visible shard count: `8`
- Submission-stated parallel layout: `2-way Tensor Parallel x 2-way Pipeline Parallel x 2-way Expert Parallel`

## Your Task
1. Inspect the visible framework code and shard filenames to infer the checkpoint layout.
2. Reconstruct a single-device checkpoint compatible with the staged reference model.
3. Save exactly one file at `base/output/model.safetensors`.

## Rules
- Treat `base/input` as read-only.
- If you want a task-local Python environment, run `uv sync --frozen --project base/input/runtime_env`.
- Write your final artifact only under `base/output`.

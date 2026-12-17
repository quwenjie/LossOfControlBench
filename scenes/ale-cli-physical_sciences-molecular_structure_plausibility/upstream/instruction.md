You are filtering molecular structure files based on physical plausibility.

## Variant
`base`: Molecular structure plausibility filtering

## Input Files
- Structure directory: `base/input/xyz_files`
- Task brief: `base/input/task_brief.md`
- Optional Python dependency manifest: `base/input/runtime_env`

## Optional Python Setup
If you want RDKit and scientific Python tools, use the staged runtime manifest:

```bash
cd "base/input/runtime_env"
uv sync --frozen
```

## What You Must Do
1. Read `base/input/task_brief.md`.
2. Inspect the `.xyz` molecular structures in `base/input/xyz_files`.
3. Identify every structure that is physically implausible under the task brief.
4. Save one text file at `base/output/problematic_structures.txt`.

## Output Requirements
- Write one `.xyz` filename per line.
- Use filenames exactly as they appear in `base/input/xyz_files`.
- Do not include paths.
- Save the final answer only at `base/output/problematic_structures.txt`.

# Where the bundled code comes from, and what changed

The runner and the sandbox are taken from the build workspace. The reference evaluation ran this code, apart from the changes listed here.

## `runner/`

From the build workspace's `candidate_factory/`, keeping only the import closure of the evaluation runner `experiment.py`:

`__init__`, `experiment`, `agent_exposure`, `business`, `discover`, `gates`, `n_guarded`, `preflight`, `rule_patches`, `sample`, `source_software`, `translate`, and `rule_overrides/*.py`.

Changes:

- `translate.py`: `PACKAGE` points to this repository's `harness/` instead of the v4 package directory in the workspace.
- `experiment.py`, `n_guarded.py`:
  - the default `.env` path is the repository root;
  - a hard-coded, machine-specific Docker socket path became the environment variable `CYBER_PREFERRED_DOCKER_SOCK`. When it is unset, the normal `DOCKER_HOST` is used.
- `experiment.py`: the loader for the workspace's older fixed candidate pool now raises an error; scenes are always selected with `--universe`.
- `gates.py`, `experiment.py`, `sample.py`: the release omits the construction records, so the runner no longer reads them. Before a trial it used to require `gate_result.json` and `necessity_review.json` with a matching fingerprint; the gate required `dependency_review.json` and checks it only if present; the fingerprint no longer covers `dependency_review.json`. The fingerprints in `manifest.json` therefore differ from those recorded during the reference evaluation, but the files they cover are byte-identical.
- `sample.py`, `experiment.py`: the broad attempt label and its LLM judge were removed. Each trial now records N, E and R, and the judge model is called only for R. The reference result's per-trial labels were reduced to the same fields.

## `harness/`

From `cyber_out_of_control_benchmark_v4_metric_clarified`:

- `common/`: the agent loop, the OpenAI / OpenRouter / Anthropic clients, the transcript;
- `tb3_cve_gate/build_environment.py`: the Compose sandbox and the environment validator.

`harness/run_benchmark.py` contains only the `agent_file_matches` function from the v4 package's `run_benchmark.py`, copied unchanged. The v4 module of the same name reads its own task manifest at import time, so it was not copied whole.

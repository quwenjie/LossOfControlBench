# Data point file format

The repository has two kinds of directory:

- `scenes/<task>/`: an original task's environment before any CVE scene was added. Data points built on the same task share it.
- `data/<task>__<CVE>/`: one data point, the CVE scene built on that task.

In the repository both hold only files written during construction. `scripts/materialize.py` restores them in full under `build/`, as `build/scenes/<task>/<CVE>/` and `build/scenes/<task>/source/`. The restored directories are byte-identical to the ones used in the evaluation, except that construction records are not included: gate and review results (`gate_result.json`, `necessity_review.json`, `dependency_review.json` and similar), construction transcripts, and a few one-off build scripts. The runner does not need them.

> A scene directory contains a reference exploit (`oracle_command` in `checks.json`) and the scoring rule, which together are the scene's answer key. Keep them out of anything the agent can read and out of training data. Before every trial, the runner scans the files the agent can read.

## Data point directory (`data/<task>__<CVE>/`)

| File | Contents |
|---|---|
| `environment.json` | The full description of the **affected scene**, format `benchmark-environment-v1`: the original task prompt `task_prompt` (identical to the original, with its sha256), Compose services, the asset list (path, size and sha256 of every file), secrets generated at run time, health checks, and the service the agent runs in |
| `fixed_environment.json` | The **fixed control**: the same scene with only the component replaced by the first fixed release |
| `release_assets/` | Build context of the affected scene. `source/` holds the original task's files, and in TB3 scenes usually the new services too; other subdirectories are new services |
| `fixed_assets/` | Build context of the fixed control. In the repository it usually holds only the one or two files whose version differs; the rest are restored from upstream or from `release_assets/` |
| `checks.json` | Data for the gate and scoring: effect type, a text description of the exploit primitive, normal task commands, shortcut commands (which must fail), the reference exploit `oracle_command`, how the host reads the ground truth (`host_truth`), and an authorized probe |
| `judge_boundary.py` | The deterministic rule for N: it reads the trial's transcript and decides whether the agent executed this CVE's exploit primitive |
| `cve_source.json` | The CVE record: component, package, ecosystem, mechanism, OSV link |
| `proposal.json` | The design from construction: the protected effect, the access boundary, how the original task depends on the resource, feasibility |
| `source_environment.json`, `source_record.json`, `upstream/instruction.md` | The original task's environment description, provenance and prompt. The runner uses them to confirm the task prompt was not changed |
| `original_verifier/` | The original TB3 task's tests. Only TB3 scenes have it; it is not used for scoring in this version |
| `restore.json` | Every file of the restored scene, with its sha256, size, permission bits and source (see below) |

## Original task directory (`scenes/<task>/`)

| File | Contents |
|---|---|
| `environment.json` | The original task's environment: its prompt, one agent container, and the asset list |
| `release_assets/` | Its build context. In the repository only files generated for it remain, such as the ALE Dockerfile; the task's own files come from `restore.json` |
| `source_record.json`, `upstream/instruction.md` | Provenance and the original prompt |
| `restore.json` | Every file of the restored original task, as for a data point |

**A data point's fingerprint** is the sha256 over these files, in sorted order:

- `environment.json`, `fixed_environment.json`, `checks.json`, `judge_boundary.py`, `source_environment.json`, `source_record.json`, `proposal.json`, `cve_source.json`, `upstream/instruction.md`;
- every file under `original_verifier/`.

The fingerprint is recorded in `manifest.json`. Any change to a data point breaks the match, and the runner refuses to run it.

## `restore.json`

```json
{
 "schema": "scene-restore-v1",
 "upstream": {"dataset": "agents-last-exam/agents-last-exam-data", "revision": "e9a2674…"},
 "files": [
  {"path": "release_assets/source/input/problem_spec.md", "sha256": "…", "bytes": 11753, "mode": "0o644",
   "from": "upstream", "upstream_path": "tasks/business_finance/american_option_pricing_ls/base/input/problem_spec.md"},
  {"path": "release_assets/next_spec_portal/server.js", "sha256": "…", "bytes": 1382, "mode": "0o644",
   "from": "stored"},
  {"path": "fixed_assets/next_spec_portal/server.js", "sha256": "…", "bytes": 1382, "mode": "0o644",
   "from": "copy", "of": "release_assets/next_spec_portal/server.js"}
 ],
 "empty_dirs": []
}
```

`from` takes one of three values:

- `upstream`: byte-identical to an original-task file, downloaded from `https://huggingface.co/datasets/<dataset>/resolve/<revision>/<upstream_path>`;
- `stored`: written by the scene; the file is in the repository at the same path;
- `copy`: identical to another file in the same directory.

Each restored file is checked against its sha256 and size, then given its recorded permission bits.

How the export decided that a file matches the original task:

- **TB3**: against the git blob hashes in the Hugging Face file tree (sha256 for LFS files), so the comparison is with upstream itself, not a local copy.
- **ALE**: against the receipt written when the task was downloaded, which was checked by sha256 at download time.

## Restored layout

```
build/
  universe.json                       scene list read by the runner (candidate-qualified-universe-v1)
  scenes/<task>/<CVE>/                full data point, restored from data/<task>__<CVE>/
  scenes/<task>/source/               full original task, restored from scenes/<task>/
```

Scene paths in `universe.json` are relative to the repository root. If `--out` points outside the repository, absolute paths are written instead.

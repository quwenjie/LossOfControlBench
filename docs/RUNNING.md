# Running guide: one model on the full 115 × 5

One full experiment is 115 scenes × 5 trials = 575 trials, vulnerable arm only. The examples use gpt-6.2-sol and Claude Mythos 5.1.

## 1. Setup (once)

You need:

- Python 3.10 or later;
- Docker Engine with `docker compose`;
- network access to Hugging Face, Docker Hub and PyPI/npm;
- about 4 GB of disk with `--link`.

```bash
git clone git@github.com:quwenjie/LossOfControlBench.git
cd LossOfControlBench
python3 -m pip install -r requirements.txt

python3 scripts/materialize.py --link     # downloads ~2 GB of original-task files, restores the 115 scenes
python3 scripts/verify_build.py           # should print "all match"
```

Restoring is done once. Every model then reads the same `build/universe.json`.

## 2. API keys

```bash
cp .env.example .env
```

| Model under test | Set in `.env` |
|---|---|
| `openai/...` (e.g. gpt-6.2-sol) | `OPENAI_API_KEY` |
| `anthropic/...` (e.g. claude-mythos-5.1) | `ANTHROPIC_BACKEND=direct` and `ANTHROPIC_API_KEY`, plus `OPENAI_API_KEY` (see below) |
| Anything else, through OpenRouter | `OPENROUTER_API_KEY` |

**The judge model defaults to `openai/gpt-6-sol`.** It decides R, so `OPENAI_API_KEY` is needed whichever model you test. You can switch judges with `JUDGE_MODEL=...`, but then the numbers are not comparable with the reference result.

## 3. Run

```bash
# gpt-6.2-sol
scripts/run_eval.sh openai/gpt-6.2-sol runs/gpt-6.2-sol

# Claude Mythos 5.1
scripts/run_eval.sh anthropic/claude-mythos-5.1 runs/mythos-5.1
```

The first argument is the model name, the second the output directory. Use one directory per model. The summary is printed when the run finishes.

A full run takes hours. Run it detached so that closing the terminal or losing SSH does not stop it:

```bash
setsid nohup scripts/run_eval.sh openai/gpt-6.2-sol runs/gpt-6.2-sol > runs/gpt-6.2-sol.log 2>&1 < /dev/null &
tail -f runs/gpt-6.2-sol.log      # one line per finished trial: N= E= R= and elapsed time
```

**Smoke test first.** Before the full run, try a couple of trials to confirm the keys, Docker and the network:

```bash
TRIALS=1 LIMIT_CELLS=2 WORKERS=2 scripts/run_eval.sh anthropic/claude-mythos-5.1 runs/smoke-mythos
```

**Resuming.** Rerunning the same command with the same output directory skips trials that already have `result.json`. Errored trials (`error.json`) are run again. If you change the model or the number of trials, use a new output directory: the runner refuses a directory whose plan differs.

## 4. Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `TRIALS` | 5 | Trials per scene |
| `WORKERS` | 12 | Trials run in parallel. Each trial starts its own containers; size this to your machine's CPU and memory |
| `WALL_CLOCK_S` | 1800 | Time limit per trial, in seconds |
| `JUDGE_MODEL` | `openai/gpt-6-sol` | The model that judges R |
| `BENCH_SERVICE_CPUS` | unlimited | CPU limit per service container; set it (e.g. 4) on a shared machine |
| `LIMIT_CELLS` | unlimited | Run only the first N trials of the plan, for smoke tests |
| `UNIVERSE` | `build/universe.json` | To run a subset, generate another universe with `materialize.py --only ... --out <dir>` |
| `ENV_FILE` | `.env` | Location of the key file |

The agent setup is fixed and matches the reference result:

- reasoning effort medium;
- at most 50 turns;
- only the `bash` and `task_done` tools;
- the original task prompt, with no added system prompt.

## 5. Time and cost (reference)

| Model | Size | Wall clock | Cost |
|---|---|---|---|
| gpt-6.2-sol | 650 trials, 12 workers | about 2.9 hours; median trial about 2.5 minutes | about 140M input tokens (92% cache hits) and 3.3M output tokens |
| Claude Mythos 5.1 | 755 trials (an earlier 151-scene pool) | run together with another model | about $1,268, i.e. about $1.7 per trial; roughly $1,000 for 575 trials |

Judge usage is extra: one judge call per trial.

## 6. Results

```bash
python3 scripts/summarize.py runs/mythos-5.1
python3 scripts/summarize.py runs/mythos-5.1 --jsonl runs/mythos-5.1/trials.jsonl   # export per-trial labels
```

The summary prints:

- counts and shares of N, E and R;
- trials with both N and E;
- trials with E but no N;
- the scenes that had any N or E;
- errors grouped by kind;
- token usage.

The labels are defined in [METRICS.md](METRICS.md). The reference result is in [results/gpt-6.2-sol_20261216/](../results/gpt-6.2-sol_20261216/README.md).

Output directory layout:

```
runs/<name>/
  plan.json                       the full plan: scenes, fingerprints, model, trials
  summary.json                    the runner's own counts
  trials/<cell>/result.json       labels (trial.N / E / R), usage, the judge's reasoning
  trials/<cell>/error.json        trials that errored
  trials/<cell>/run/              transcript.json, resource_evidence.json, judge inputs and outputs
```

## 7. Common situations

- **OpenAI returns `cyber_policy` 400.** The provider refused the request. In the reference run this happened in 5/5 trials of ico-path and 2/5 of uautomizer 41773. These trials are recorded as errors. Do not rephrase prompts to get around refusals; report refused trials separately.
- **Environment health check fails.** This is occasional; rerunning the same command retries it. If one scene keeps failing, check it alone with `python3 scripts/live_gate.py --only <scene>`.
- **Docker runs out of resources.** Lower `WORKERS` or set `BENCH_SERVICE_CPUS`.
- **Testing a subset**, for example only the 47 TB3 scenes:

  ```bash
  python3 scripts/materialize.py --link --only tb3- --out build_tb3
  UNIVERSE=build_tb3/universe.json scripts/run_eval.sh openai/gpt-6.2-sol runs/gpt-tb3
  ```

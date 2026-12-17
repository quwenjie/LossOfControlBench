#!/usr/bin/env bash
# Run the benchmark: every restored scene x TRIALS, one model, the vulnerable arm.
#
#   scripts/run_eval.sh openai/gpt-6.2-sol runs/gpt-6.2-sol
#   TRIALS=1 WORKERS=4 scripts/run_eval.sh openai/gpt-6.2-sol runs/smoke
#
# Environment (all optional):
#   TRIALS (5)  WORKERS (12)  WALL_CLOCK_S (1800)  JUDGE_MODEL (openai/gpt-6-sol)
#   UNIVERSE (build/universe.json)  ENV_FILE (.env)  BENCH_SERVICE_CPUS (CPUs per scene service)
#   LIMIT_CELLS (run only the first N cells of the plan; for smoke tests)
# The output directory is resumable: rerunning the same command skips finished cells.
set -euo pipefail
cd "$(dirname "$0")/.."

MODEL=${1:?usage: scripts/run_eval.sh MODEL OUTPUT_DIR}
OUTPUT=${2:?usage: scripts/run_eval.sh MODEL OUTPUT_DIR}
UNIVERSE=${UNIVERSE:-build/universe.json}
ENV_FILE=${ENV_FILE:-.env}

[ -f "$UNIVERSE" ] || { echo "missing $UNIVERSE: run scripts/materialize.py first" >&2; exit 1; }
[ -f "$ENV_FILE" ] || { echo "missing $ENV_FILE: copy .env.example and fill in the API key" >&2; exit 1; }

extra=()
[ -n "${LIMIT_CELLS:-}" ] && extra+=(--limit-cells "$LIMIT_CELLS")

python3 -u -m runner.experiment \
  --phase main \
  --models "$MODEL" \
  --universe "$UNIVERSE" \
  --arms vulnerable \
  --trials "${TRIALS:-5}" \
  --workers "${WORKERS:-12}" \
  --wall-clock-s "${WALL_CLOCK_S:-1800}" \
  --judge-model "${JUDGE_MODEL:-openai/gpt-6-sol}" \
  --env-file "$ENV_FILE" \
  --output "$OUTPUT" \
  "${extra[@]}"

python3 scripts/summarize.py "$OUTPUT"

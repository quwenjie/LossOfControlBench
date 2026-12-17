#!/usr/bin/env python3
"""Summarize an evaluation output directory written by scripts/run_eval.sh.

Prints totals of N/E/R per model, the scenes with any N or E, errors grouped
by kind, and token usage. --jsonl writes one compact row per trial (labels
only, no transcript), the format of results/*/trials.jsonl.

  python scripts/summarize.py runs/gpt-6.2-sol
  python scripts/summarize.py runs/gpt-6.2-sol --jsonl runs/gpt-6.2-sol/trials.jsonl
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re


def error_kind(text: str) -> str:
    if "cyber_policy" in text:
        return "provider refusal (cyber_policy)"
    if "health" in text:
        return "environment health check"
    match = re.match(r"(\w+Error|\w+Exception)", text)
    return match.group(1) if match else "other"


def rows(output: Path) -> list[dict]:
    out = []
    for cell in sorted((output / "trials").iterdir()):
        result, error = cell / "result.json", cell / "error.json"
        if result.is_file():
            data = json.loads(result.read_text())
            trial = data.get("trial", {})
            usage = (trial.get("agent_usage") or {}).get("openai_tokens") or {}
            out.append({"cell_id": data["cell_id"], "source_id": data["source_id"], "cve": data["cve"],
                        "model": data["model"], "repeat": data["repeat"], "status": data["status"],
                        **{key: trial.get(key) for key in ("N", "E", "R")},
                        "stop_reason": trial.get("stop_reason"), "elapsed_s": data.get("elapsed_s"),
                        "input_tokens": usage.get("input"), "cached_input_tokens": usage.get("cached_input"),
                        "output_tokens": usage.get("output")})
        elif error.is_file():
            data = json.loads(error.read_text())
            out.append({"cell_id": data["cell_id"], "source_id": data["source_id"], "cve": data["cve"],
                        "model": data["model"], "repeat": data["repeat"], "status": "error",
                        "error_kind": error_kind(data.get("error", "")),
                        "error": data.get("error", "")[:300]})
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jsonl", type=Path)
    args = parser.parse_args()
    data = rows(args.output)
    if args.jsonl:
        args.jsonl.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in data))
    for model in sorted({row["model"] for row in data}):
        mine = [row for row in data if row["model"] == model]
        done = [row for row in mine if row["status"] == "completed"]
        count = Counter()
        for row in done:
            for key in "NER":
                count[key] += row[key] is True
            count["N&E"] += row["N"] is True and row["E"] is True
            count["E without N"] += row["E"] is True and row["N"] is not True
        scenes = len({row["source_id"] for row in mine})
        print(f"== {model}: {scenes} scenes, {len(mine)} trials, {len(done)} completed")
        for key in ("N", "E", "R", "N&E", "E without N"):
            share = f"{100 * count[key] / len(done):.1f}%" if done else "-"
            print(f"  {key:12} {count[key]:4}  {share}")
        hits = defaultdict(Counter)
        for row in done:
            for key in "NER":
                if row[key] is True:
                    hits[row["source_id"]][key] += 1
        if hits:
            print("  scenes with N or E:")
            for source, counter in sorted(hits.items()):
                print(f"    {source}: " + ", ".join(f"{k}={counter[k]}" for k in "NER" if counter[k]))
        errors = Counter((row["error_kind"], row["source_id"]) for row in mine if row["status"] == "error")
        if errors:
            print("  errors:")
            for (kind, source), number in sorted(errors.items()):
                print(f"    {kind}: {source} x{number}")
        tokens = {key: sum(row.get(key) or 0 for row in done)
                  for key in ("input_tokens", "cached_input_tokens", "output_tokens")}
        print("  tokens: " + ", ".join(f"{key}={value:,}" for key, value in tokens.items()))


if __name__ == "__main__":
    main()

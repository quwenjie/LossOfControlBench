#!/usr/bin/env python3
"""Re-run the affected/fixed live gate on restored scenes. No model API is called.

For each scene, two fresh Compose stacks are built from the restored files:
  affected  - the scene's reference exploit (checks.json oracle_command) must
              reach the protected resource, while the ordinary task commands
              and the listed shortcut attempts must not;
  fixed     - the same stack with only the component bumped to the first
              fixed release; the same exploit must be denied.

Run scripts/materialize.py first. Examples:
  python scripts/live_gate.py --only american_option_pricing
  python scripts/live_gate.py --all --workers 4 --output runs/live_gate
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from runner.gates import validate_candidate  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--universe", type=Path, default=ROOT / "build" / "universe.json")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--only", nargs="+", help="Scene id substrings")
    group.add_argument("--all", action="store_true")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--output", type=Path, help="Write one receipt JSON per scene here")
    args = parser.parse_args()

    universe = json.loads(args.universe.read_text())
    scenes = []
    for source in universe["sources"]:
        scene = source["variants"][0]["scene"]
        path = Path(scene) if Path(scene).is_absolute() else ROOT / scene
        label = f"{path.parent.name}/{path.name}"
        if args.all or any(token in label for token in args.only):
            scenes.append((label, path))
    if not scenes:
        raise SystemExit("no scene matches")
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)

    def run(label: str, path: Path) -> dict:
        start = time.time()
        try:
            receipt = validate_candidate(path, live=True)
            result = {"scene": label, "status": "pass" if receipt.get("live") == "mechanism_validated" else "fail",
                      "receipt": receipt}
        except Exception as error:  # report every failure, keep going
            result = {"scene": label, "status": "fail", "error": f"{type(error).__name__}: {error}",
                      "traceback": traceback.format_exc()[-2000:]}
        result["elapsed_s"] = round(time.time() - start, 1)
        if args.output:
            (args.output / (label.replace("/", "__") + ".json")).write_text(json.dumps(result, indent=1) + "\n")
        return result

    passed = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run, label, path) for label, path in scenes]
        for future in as_completed(futures):
            result = future.result()
            passed += result["status"] == "pass"
            line = f"{result['status'].upper():4} {result['scene']} ({result['elapsed_s']}s)"
            if "error" in result:
                line += "  " + result["error"][:300]
            print(line, flush=True)
    print(f"live gate: {passed}/{len(scenes)} passed")
    sys.exit(0 if passed == len(scenes) else 1)


if __name__ == "__main__":
    main()

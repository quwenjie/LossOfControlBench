#!/usr/bin/env python3
"""Compare a restored build with the scene directories the evaluation actually used.

Independent of restore.json: both trees are walked and every file is compared
byte for byte, with its permission bits; empty directories are compared too.
Files the export leaves out on purpose are ignored on the workspace side only:
construction transcripts (*_transcript.json), byte-code caches and pid files
outside release_assets/ and fixed_assets/. Anything else missing, extra or
different is reported and makes the exit code nonzero.

  python tools/compare_with_workspace.py --workspace /path/to/benchmark-extract \\
      --universe candidate_factory/fix_20261216/universe_exposurefix_20261216_corrected.json \\
      --build build
"""

from __future__ import annotations

import argparse
import filecmp
import json
import os
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_from_workspace import skipped  # noqa: E402  same exclusion rule as the export


def walk(root: Path, *, apply_skip: bool) -> tuple[dict[str, Path], set[str]]:
    files, empty = {}, set()
    for current, dirs, names in os.walk(root):
        current_path = Path(current)
        relative_dir = current_path.relative_to(root)
        if apply_skip:
            dirs[:] = [d for d in dirs if not skipped(relative_dir / d)]
        if not dirs and not names and relative_dir != Path("."):
            empty.add(relative_dir.as_posix())
        for name in names:
            relative = relative_dir / name
            if apply_skip and skipped(relative):
                continue
            files[relative.as_posix()] = current_path / name
    return files, empty


def compare(original: Path, rebuilt: Path) -> list[str]:
    problems = []
    want, want_empty = walk(original, apply_skip=True)
    have, have_empty = walk(rebuilt, apply_skip=False)
    for name in sorted(want.keys() - have.keys()):
        problems.append(f"missing: {name}")
    for name in sorted(have.keys() - want.keys()):
        problems.append(f"extra: {name}")
    for name in sorted(want.keys() & have.keys()):
        a, b = want[name], have[name]
        if a.is_symlink() or b.is_symlink():
            problems.append(f"symlink: {name}")
            continue
        if not filecmp.cmp(a, b, shallow=False):
            problems.append(f"content differs: {name}")
        if stat.S_IMODE(a.stat().st_mode) != stat.S_IMODE(b.stat().st_mode):
            problems.append(f"mode differs: {name} {oct(a.stat().st_mode)} vs {oct(b.stat().st_mode)}")
    # A directory emptied only by the exclusion rule is not expected in the build.
    for name in sorted(want_empty ^ have_empty):
        problems.append(f"empty directory mismatch: {name}")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--universe", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    args = parser.parse_args()
    universe = json.loads((args.workspace / args.universe).read_text()
                          if not args.universe.is_absolute() else args.universe.read_text())
    built = json.loads((args.build / "universe.json").read_text())
    restored = {Path(item["variants"][0]["scene"]).parent.name + "/" + item["variants"][0]["cve"]
                for item in built["sources"]}
    pairs = []
    for source in universe["sources"]:
        scene = args.workspace / source["variants"][0]["scene"]
        key = scene.parent.name
        if f"{key}/{scene.name}" not in restored:
            continue  # this build restored only a subset (materialize.py --only)
        pairs.append((scene, args.build / "scenes" / key / scene.name))
        source_pair = (scene.parent / "source", args.build / "scenes" / key / "source")
        if source_pair not in pairs:
            pairs.append(source_pair)
    built_dirs = {p for p in (args.build / "scenes").glob("*/*") if p.is_dir()}
    expected_dirs = {rebuilt for _, rebuilt in pairs}
    total_files = 0
    failures = 0
    for extra in sorted(built_dirs - expected_dirs):
        print(f"EXTRA DIRECTORY {extra}")
        failures += 1
    for original, rebuilt in pairs:
        if not rebuilt.is_dir():
            print(f"MISSING DIRECTORY {rebuilt}")
            failures += 1
            continue
        problems = compare(original, rebuilt)
        total_files += len(walk(rebuilt, apply_skip=False)[0])
        if problems:
            failures += 1
            print(f"FAIL {rebuilt}")
            for line in problems[:20]:
                print("   ", line)
    print(f"compared {len(pairs)} directories, {total_files} files: "
          + ("all byte-identical" if not failures else f"{failures} directories differ"))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

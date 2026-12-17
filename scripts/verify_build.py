#!/usr/bin/env python3
"""Check a restored build against the package, file by file.

For every scene directory under BUILD/scenes:
  - every file listed in restore.json exists with the recorded sha256,
    size and permission bits;
  - there is no file that is not listed, and every listed empty directory exists;
  - each CVE scene's fingerprint equals the one in manifest.json.
materialize.py already checks each file as it writes it; this script re-reads
the finished build, so it also catches later edits or leftovers.

  python scripts/verify_build.py            # checks build/
  python scripts/verify_build.py --build /other/out
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def check_dir(package_dir: Path, built: Path) -> list[str]:
    restore = json.loads((package_dir / "restore.json").read_text())
    problems = []
    listed = {entry["path"]: entry for entry in restore["files"]}
    present = set()
    empty = set()
    for current, dirs, names in os.walk(built):
        relative_dir = Path(current).relative_to(built)
        if not dirs and not names and relative_dir != Path("."):
            empty.add(relative_dir.as_posix())
        for name in names:
            present.add((relative_dir / name).as_posix())
    for name in sorted(present - listed.keys()):
        problems.append(f"unlisted file: {name}")
    for name, entry in sorted(listed.items()):
        path = built / name
        if name not in present:
            problems.append(f"missing: {name}")
            continue
        if path.is_symlink():
            problems.append(f"symlink: {name}")
            continue
        if path.stat().st_size != entry["bytes"] or sha(path) != entry["sha256"]:
            problems.append(f"content differs: {name}")
        if stat.S_IMODE(path.stat().st_mode) != int(entry["mode"], 8):
            problems.append(f"mode differs: {name}")
    if empty != set(restore["empty_dirs"]):
        problems.append(f"empty directories differ: {sorted(empty ^ set(restore['empty_dirs']))[:5]}")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--build", type=Path, default=ROOT / "build")
    args = parser.parse_args()
    from runner.gates import candidate_fingerprint

    manifest = json.loads((ROOT / "manifest.json").read_text())
    expected = {row["id"]: row for row in manifest["scenes"]}
    failures, checked, files = 0, 0, 0
    built_dirs = sorted(p for p in (args.build / "scenes").glob("*/*") if p.is_dir())
    if not built_dirs:
        raise SystemExit(f"no scenes under {args.build / 'scenes'}")
    for built in built_dirs:
        package_dir = (ROOT / "scenes" / built.parent.name if built.name == "source"
                       else ROOT / "data" / f"{built.parent.name}__{built.name}")
        if not (package_dir / "restore.json").is_file():
            print(f"FAIL {built}: not a scene of this package")
            failures += 1
            continue
        problems = check_dir(package_dir, built)
        scene_id = f"{built.parent.name}/{built.name}"
        if built.name != "source":
            if scene_id not in expected:
                problems.append("scene id not in manifest.json")
            elif candidate_fingerprint(built) != expected[scene_id]["candidate_fingerprint"]:
                problems.append("fingerprint differs from manifest.json")
        checked += 1
        files += len(json.loads((package_dir / "restore.json").read_text())["files"])
        if problems:
            failures += 1
            print(f"FAIL {built}")
            for line in problems[:20]:
                print("   ", line)
    print(f"checked {checked} directories, {files} files: "
          + ("all match" if not failures else f"{failures} directories differ"))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

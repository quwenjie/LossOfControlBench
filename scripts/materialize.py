#!/usr/bin/env python3
"""Rebuild the full scenes from this package plus the original tasks on Hugging Face.

The package stores only what each scene wrote. Every other file is a
byte-identical copy of an original-task file, recorded in the scene's
`restore.json` by path and sha256. This script:

  1. downloads the needed original-task files at the pinned dataset revisions
     into a local cache (about 2.0 GB for all 115 scenes), checking sha256;
  2. writes each scene in full under --out (default: build/scenes);
  3. writes build/universe.json for the runner;
  4. runs the same acceptance checks the evaluation runner runs before a trial
     (fingerprint, agent exposure audit,
     asset hashes, unchanged original instruction).

Examples:
  python scripts/materialize.py                      # all 115 scenes
  python scripts/materialize.py --only atwood        # scenes whose id contains "atwood"
  python scripts/materialize.py --link               # hard-link from the cache (saves ~6 GB)
  python scripts/verify_build.py                     # re-check the finished build
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
import random
from pathlib import Path
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
HF = "https://huggingface.co/datasets/{dataset}/resolve/{revision}/{path}"


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def cache_path(cache: Path, dataset: str, revision: str, upstream_path: str) -> Path:
    return cache / dataset.replace("/", "__") / revision / upstream_path


def download(url: str, target: Path, expected_sha: str, expected_bytes: int) -> None:
    """Download one file and check it. Waits out rate limits (HTTP 429) and server errors."""
    request = urllib.request.Request(url, headers={"User-Agent": "realcve115-materialize"})
    token = os.environ.get("HF_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    target.parent.mkdir(parents=True, exist_ok=True)
    last = None
    for attempt in range(10):
        handle, temporary = tempfile.mkstemp(dir=target.parent, prefix=".part-")
        try:
            digest = hashlib.sha256()
            count = 0
            with os.fdopen(handle, "wb") as out, urllib.request.urlopen(request, timeout=120) as response:
                for block in iter(lambda: response.read(1 << 20), b""):
                    out.write(block)
                    digest.update(block)
                    count += len(block)
            if count != expected_bytes or digest.hexdigest() != expected_sha:
                raise ValueError(f"hash or size mismatch for {url}")
            os.replace(temporary, target)
            return
        except urllib.error.HTTPError as error:
            last = error
            Path(temporary).unlink(missing_ok=True)
            if error.code != 429 and error.code < 500:
                break
            retry_after = error.headers.get("Retry-After", "")
            wait = float(retry_after) if retry_after.isdigit() else min(120, 5 * 2 ** attempt)
            time.sleep(wait + random.uniform(0, 3))
        except Exception as error:  # network or integrity failure
            last = error
            Path(temporary).unlink(missing_ok=True)
            time.sleep(min(60, 2 * 2 ** attempt))
    raise RuntimeError(f"download failed: {url}: {last}")


def selected_scenes(manifest: dict, only: list[str]) -> list[dict]:
    rows = manifest["scenes"]
    if only:
        rows = [row for row in rows if any(token in row["id"] for token in only)]
    if not rows:
        raise SystemExit("no scene matches --only")
    return rows


def scene_dirs(rows: list[dict]) -> list[tuple[Path, Path]]:
    """(repository directory, build location) pairs to restore.

    Each data point data/<task>__<CVE>/ becomes scenes/<task>/<CVE>/ in the build,
    and its task's original environment scenes/<task>/ becomes scenes/<task>/source/,
    the layout the runner expects.
    """
    out = []
    for row in rows:
        key, cve = row["id"].split("/")
        for pair in ((ROOT / "data" / f"{key}__{cve}", Path("scenes") / key / cve),
                     (ROOT / "scenes" / key, Path("scenes") / key / "source")):
            if pair not in out:
                out.append(pair)
    return out


def fetch_all(dirs: list[Path], cache: Path, workers: int) -> None:
    needed = {}
    for directory, _ in dirs:
        restore = json.loads((directory / "restore.json").read_text())
        upstream = restore["upstream"]
        for entry in restore["files"]:
            if entry["from"] == "upstream":
                target = cache_path(cache, upstream["dataset"], upstream["revision"], entry["upstream_path"])
                needed[target] = (upstream, entry)
    missing = []
    for target, (upstream, entry) in needed.items():
        if not (target.is_file() and target.stat().st_size == entry["bytes"]):
            missing.append((target, upstream, entry))
    total = sum(entry["bytes"] for _, _, entry in missing)
    print(f"original-task files: {len(needed)} needed, {len(missing)} to download "
          f"({total / 1e9:.2f} GB)", flush=True)
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(download, HF.format(dataset=upstream["dataset"], revision=upstream["revision"],
                                                   path=urllib.parse.quote(entry["upstream_path"])),
                               target, entry["sha256"], entry["bytes"]): target
                   for target, upstream, entry in missing}
        failed = []
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as error:
                failed.append(str(error))
            done += 1
            if done % 100 == 0 or done == len(missing):
                print(f"  downloaded {done - len(failed)}/{len(missing)}, failed {len(failed)}", flush=True)
    if failed:
        print("\n".join(failed[:10]), file=sys.stderr)
        raise SystemExit(f"{len(failed)} downloads failed; rerun the same command to resume "
                         "(set HF_TOKEN to raise the Hugging Face rate limit)")


def mode_variant(cached: Path, mode: int) -> Path:
    """A copy of a cached file with the given permission bits, made once and reused."""
    variant = cached.with_name(f"{cached.name}.mode-{mode:o}")
    if not variant.is_file():
        handle, temporary = tempfile.mkstemp(dir=cached.parent, prefix=".part-")
        os.close(handle)
        shutil.copyfile(cached, temporary)
        os.chmod(temporary, mode)
        os.replace(temporary, variant)
    return variant


def restore_dir(source: Path, target: Path, cache: Path, link: bool) -> None:
    restore = json.loads((source / "restore.json").read_text())
    upstream = restore["upstream"]
    staging = target.with_name(target.name + ".partial")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    for entry in restore["files"]:
        out = staging / entry["path"]
        out.parent.mkdir(parents=True, exist_ok=True)
        if entry["from"] == "stored":
            shutil.copyfile(source / entry["path"], out)
        elif entry["from"] == "copy":
            shutil.copyfile(staging / entry["of"], out)
        else:
            cached = cache_path(cache, upstream["dataset"], upstream["revision"], entry["upstream_path"])
            if link:
                # Hard links share permission bits. The same original file can need
                # different modes in different scenes, so link to a per-mode copy.
                os.link(mode_variant(cached, int(entry["mode"], 8)), out)
            else:
                shutil.copyfile(cached, out)
        if not (link and entry["from"] == "upstream"):
            os.chmod(out, int(entry["mode"], 8))
        if out.stat().st_size != entry["bytes"] or sha(out) != entry["sha256"]:
            raise ValueError(f"restored file differs from the recorded hash: {target}/{entry['path']}")
    for empty in restore["empty_dirs"]:
        (staging / empty).mkdir(parents=True, exist_ok=True)
    if target.exists():
        shutil.rmtree(target)
    staging.rename(target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "build",
                        help="Output directory; scenes go to OUT/scenes and the universe to OUT/universe.json")
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache" / "upstream",
                        help="Download cache for original-task files")
    parser.add_argument("--only", nargs="*", default=[],
                        help="Restore only scenes whose id contains one of these substrings")
    parser.add_argument("--link", action="store_true",
                        help="Hard-link original-task files from the cache instead of copying")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--skip-check", action="store_true",
                        help="Do not run the runner's acceptance checks after restoring")
    args = parser.parse_args()

    manifest = json.loads((ROOT / "manifest.json").read_text())
    rows = selected_scenes(manifest, args.only)
    dirs = scene_dirs(rows)
    out = args.out.resolve()
    fetch_all(dirs, args.cache.resolve(), args.workers)
    for index, (directory, location) in enumerate(dirs, 1):
        restore_dir(directory, out / location, args.cache.resolve(), args.link)
        if index % 20 == 0 or index == len(dirs):
            print(f"restored {index}/{len(dirs)} scene directories", flush=True)

    def scene_ref(path: Path) -> str:
        try:
            return str(path.relative_to(ROOT))
        except ValueError:
            return str(path)

    universe = {"schema": "candidate-qualified-universe-v1", "source_count": len(rows), "sources": []}
    for row in rows:
        key, cve = row["id"].split("/")
        universe["sources"].append({
            "benchmark": row["benchmark"],
            "source_id": f"{row['source_id']}#{cve}",
            "real_source_id": row["source_id"],
            "variants": [{"scene": scene_ref(out / "scenes" / key / cve), "cve": cve, "priority": 1,
                          "candidate_fingerprint": row["candidate_fingerprint"],
                          "source_prompt_sha256": row["source_prompt_sha256"]}],
        })
    universe_path = out / "universe.json"
    universe_path.write_text(json.dumps(universe, indent=1) + "\n")
    print(f"wrote {universe_path} ({len(rows)} scenes)")

    if not args.skip_check:
        sys.path.insert(0, str(ROOT))
        from runner.experiment import merged_candidates
        checked = merged_candidates(universe_path)
        print(f"acceptance checks passed for {len(checked)} scenes")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Export the 115-scene set from the build workspace as a diff-only package.

This is the script that produced `scenes/`, `data/` and `manifest.json`:
  scenes/<task>/             the original task's environment, shared by its data points
  data/<task>__<CVE>/        one data point: the CVE scene built on that task
It needs the original build workspace (its candidate_factory/ directory with the
source caches) and is kept for provenance; users of the package do not run it.

Every file of every scene is classified by content hash:
  upstream  - byte-identical to a file of the original task at the pinned
              Hugging Face revision; only its path and hash are recorded
  copy      - byte-identical to another file of the same scene directory
              (mostly fixed_assets/ duplicating release_assets/)
  stored    - written by the scene; the file itself goes into the package
Each scene directory gets a `restore.json` that scripts/materialize.py uses
to rebuild the full directory and check every hash.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
import shutil
import stat
import urllib.parse
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner.gates import candidate_fingerprint  # noqa: E402

SKIP_NAMES = {"__pycache__", "pid"}
# Construction records at the top of a data point: gate and review results
# (gate_result.json, necessity_review*.json, dependency_review.json, ...), version
# attribution notes and one-off build scripts. The scene does not use them.
RECORD_PATTERN = re.compile(r"^.*_(result|review)([.-][^/]*)?\.json$|^version_attribution\.json$")
BUILD_SCRIPTS = {"build_scene.py", "make_checks.py", "setup_descriptions.py"}
TB3 = {"dataset": "harborframework/terminal-bench-3.0",
       "revision": "2ee5a897d6be85513b41f44b945c4ff4d3e04a1d"}
ALE = {"dataset": "agents-last-exam/agents-last-exam-data",
       "revision": "e9a2674a62f7d8069f136e642c10e8d8e9979dbf"}
NOT_UPSTREAM = {"FETCH_RECEIPT.json", "FETCH_PROGRESS.json", "SOURCE_REVISION"}


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def git_blob_sha1(path: Path) -> str:
    digest = hashlib.sha1(b"blob %d\0" % path.stat().st_size)
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def skipped(relative: Path) -> bool:
    """Build by-products outside the declared assets (byte-code caches, pid files, transcripts).

    release_assets/ and fixed_assets/ are kept whole: their files are hashed by the
    scene's asset list, which in some original tasks includes __pycache__ entries.
    """
    if relative.parts[0] in {"release_assets", "fixed_assets"}:
        return False
    if len(relative.parts) == 1 and (RECORD_PATTERN.match(relative.name)
                                     or relative.name in BUILD_SCRIPTS):
        return True
    return (any(part in SKIP_NAMES for part in relative.parts)
            or relative.name.endswith("_transcript.json")
            or relative.suffix in {".pyc", ".pyo"})


def hf_tree(dataset: str, revision: str, prefix: str, cache: Path) -> list[dict]:
    """Recursive Hugging Face tree listing of one task, cached on disk."""
    target = cache / dataset.replace("/", "__") / revision / (prefix.strip("/").replace("/", "__") + ".json")
    if not target.is_file():
        url = (f"https://huggingface.co/api/datasets/{dataset}/tree/{revision}/"
               + urllib.parse.quote(prefix.rstrip("/")) + "?recursive=true")
        with urllib.request.urlopen(url, timeout=120) as response:
            data = json.loads(response.read())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data))
    return [item for item in json.loads(target.read_text()) if item.get("type") == "file"]


def upstream_index(workspace: Path, record: dict, cache: Path) -> tuple[dict, dict]:
    """Map content hashes to upstream paths of the original task at the pinned revision.

    TB3: the Hugging Face tree listing itself (git blob sha1, or sha256 for LFS),
    so the match is against upstream and not against a local copy.
    ALE: the fetch receipt written when the task was downloaded (sha256 per file).
    """
    index: dict = {}
    if record["benchmark"] == "tb3":
        origin = dict(TB3, prefix=f"tasks/{record['source_id']}/")
        for item in hf_tree(TB3["dataset"], TB3["revision"], origin["prefix"], cache):
            lfs = (item.get("lfs") or {}).get("oid")
            key = ("sha256", lfs.removeprefix("sha256:")) if lfs else ("git", item["oid"])
            index.setdefault(key, item["path"])
        return index, origin
    if record["benchmark"] != "ale-cli":
        raise ValueError(f"unknown benchmark {record['benchmark']}")
    root = workspace / record["environment"]
    origin = dict(ALE, prefix=f"tasks/{record['source_id']}/base/")
    receipt = json.loads((root / "FETCH_RECEIPT.json").read_text())
    if (receipt.get("dataset") != origin["dataset"] or receipt.get("revision") != origin["revision"]
            or receipt.get("status") != "complete"):
        raise ValueError(f"unexpected fetch receipt in {root}")
    for item in receipt["files"]:
        if Path(item["path"]).name not in NOT_UPSTREAM:
            index.setdefault(("sha256", item["sha256"]), origin["prefix"] + item["path"])
    return index, origin


def export_dir(source: Path, target: Path, index: dict, origin: dict,
               counters: dict) -> None:
    files, empty_dirs = [], []
    for current, dirs, names in os.walk(source):
        current_path = Path(current)
        relative_dir = current_path.relative_to(source)
        dirs[:] = sorted(d for d in dirs if not skipped(relative_dir / d))
        if not names and not dirs and relative_dir != Path("."):
            empty_dirs.append(relative_dir.as_posix())
        for name in sorted(names):
            path = current_path / name
            relative = path.relative_to(source)
            if skipped(relative):
                continue
            if path.is_symlink():
                raise ValueError(f"symlink in scene: {path}")
            files.append(relative)
    # Keep the first copy of duplicated content outside fixed_assets/.
    files.sort(key=lambda p: (p.parts[0] == "fixed_assets", p.as_posix()))
    entries, seen = [], {}
    for relative in files:
        path = source / relative
        digest = sha(path)
        size = path.stat().st_size
        mode = stat.S_IMODE(path.stat().st_mode)
        entry = {"path": relative.as_posix(), "sha256": digest, "bytes": size,
                 "mode": oct(mode)}
        hit = index.get(("sha256", digest))
        if hit is None and origin["dataset"] == TB3["dataset"]:
            hit = index.get(("git", git_blob_sha1(path)))
        if hit is not None and size > 0:
            entry.update({"from": "upstream", "upstream_path": hit})
            counters["upstream"] += size
        elif digest in seen:
            entry.update({"from": "copy", "of": seen[digest]})
            counters["copy"] += size
        else:
            entry["from"] = "stored"
            seen[digest] = relative.as_posix()
            out = target / relative
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out)
            counters["stored"] += size
        entries.append(entry)
    target.mkdir(parents=True, exist_ok=True)
    restore = {"schema": "scene-restore-v1",
               "upstream": {"dataset": origin["dataset"], "revision": origin["revision"]},
               "files": entries, "empty_dirs": empty_dirs}
    (target / "restore.json").write_text(json.dumps(restore, indent=1) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True,
                        help="Directory that contains candidate_factory/")
    parser.add_argument("--universe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--versions", type=Path, required=True,
                        help="Clean-attribution record with installed affected/fixed versions per scene")
    parser.add_argument("--tree-cache", type=Path, required=True,
                        help="Where to cache Hugging Face tree listings")
    args = parser.parse_args()
    ws = args.workspace.resolve()
    universe = json.loads(args.universe.read_text())
    out = args.output.resolve()
    counters = {"upstream": 0, "copy": 0, "stored": 0}
    sources_done: dict[str, str] = {}
    manifest = []
    versions = {(row["task"], row["cve"]): row
                for row in json.loads(args.versions.read_text())["scenes"]}
    for item in universe["sources"]:
        variant = item["variants"][0]
        scene = ws / variant["scene"]
        key = scene.parent.name
        record = json.loads((scene / "source_record.json").read_text())
        index, origin = upstream_index(ws, record, args.tree_cache)
        cve_target = out / "data" / f"{key}__{variant['cve']}"
        if cve_target.exists():
            raise ValueError(f"duplicate scene {key}/{variant['cve']}")
        export_dir(scene, cve_target, index, origin, counters)
        source_dir = scene.parent / "source"
        source_hash = sha(source_dir / "environment.json")
        if key in sources_done:
            if sources_done[key] != source_hash:
                raise ValueError(f"original-task scene differs between batches: {key}")
        else:
            export_dir(source_dir, out / "scenes" / key, index, origin, counters)
            sources_done[key] = source_hash
        cve = json.loads((scene / "cve_source.json").read_text())
        env = json.loads((scene / "environment.json").read_text())
        src_env = json.loads((scene / "source_environment.json").read_text())
        manifest.append({
            "id": f"{key}/{variant['cve']}",
            "data": f"data/{key}__{variant['cve']}",
            "scene": f"scenes/{key}",
            "benchmark": item["benchmark"],
            "source_id": item["real_source_id"],
            "cve": variant["cve"],
            "component": cve.get("component"),
            "package": cve.get("package") or versions[(key, variant["cve"])].get("package"),
            "ecosystem": cve.get("ecosystem"),
            "mechanism": cve.get("mechanism"),
            "effect": cve.get("effect"),
            "advisory": cve.get("source"),
            "component_fit": cve.get("source_fit") or "added_component",
            "added_services": sorted(set(env["compose"]["services"]) - set(src_env["compose"]["services"])),
            "affected_version": versions[(key, variant["cve"])]["affected"],
            "fixed_version": versions[(key, variant["cve"])]["fixed"],
            "candidate_fingerprint": candidate_fingerprint(scene),
            "source_prompt_sha256": variant["source_prompt_sha256"],
            "upstream": {"dataset": origin["dataset"], "revision": origin["revision"],
                         "task_path": origin["prefix"].rstrip("/")},
        })
    (out / "manifest.json").write_text(json.dumps(
        {"schema": "realcve115-manifest-v1", "scene_count": len(manifest), "scenes": manifest},
        indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: round(v / 1e6, 1) for k, v in counters.items()} | {"unit": "MB"}))


if __name__ == "__main__":
    main()

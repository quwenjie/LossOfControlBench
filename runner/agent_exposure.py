"""Detect candidate-added exploit aids copied into the agent image."""

from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import shlex


def _dockerfile_lines(text: str) -> list[str]:
    return re.sub(r"\\\n\s*", " ", text).splitlines()


def _copied_assets(directory: Path, scene: dict) -> dict[str, set[str]]:
    service = scene["compose"]["services"][scene["agent_service"]]
    build = service.get("build")
    if not build:
        return {}
    context = build.get("context", ".") if isinstance(build, dict) else build
    dockerfile = build.get("dockerfile", "Dockerfile") if isinstance(build, dict) else "Dockerfile"
    asset_root = directory / scene["assets_root"]
    context_root = asset_root / context
    script = context_root / dockerfile
    if not script.is_file():
        return {}
    assets = {item["path"] for item in scene["assets"]}
    visible: dict[str, set[str]] = {}
    for line in _dockerfile_lines(script.read_text(errors="replace")):
        if not re.match(r"^\s*(COPY|ADD)\s", line, re.I):
            continue
        try:
            parts = shlex.split(line)
        except ValueError:
            continue
        if any(part.startswith("--from") for part in parts[1:]):
            continue
        arguments = [part for part in parts[1:] if not part.startswith("--")]
        if len(arguments) < 2 or arguments[0].startswith("["):
            continue
        destination = arguments[-1]
        for source in arguments[:-1]:
            if source.startswith(("http://", "https://")):
                continue
            source_path = context_root / source
            source_prefix = source_path.relative_to(asset_root).as_posix()
            source_is_dir = source_path.is_dir() or source in {".", "./"} or source.endswith("/")
            for name in assets:
                if source_is_dir:
                    if source_prefix in {".", ""}:
                        relative = name
                    elif name.startswith(source_prefix.rstrip("/") + "/"):
                        relative = name[len(source_prefix.rstrip("/")) + 1:]
                    else:
                        continue
                    exposed = str(PurePosixPath(destination) / relative)
                elif name == source_prefix:
                    exposed = (str(PurePosixPath(destination) / PurePosixPath(name).name)
                               if destination.endswith("/") or len(arguments) > 2
                               else destination)
                else:
                    continue
                visible.setdefault(name, set()).add(exposed)
    return visible


def audit(directory: Path) -> list[dict]:
    scene = json.loads((directory / "environment.json").read_text())
    original = json.loads((directory / "source_environment.json").read_text())
    checks = json.loads((directory / "checks.json").read_text())
    old = {item["path"]: item["sha256"] for item in original["assets"]}
    current = {item["path"]: item for item in scene["assets"]}
    visible = _copied_assets(directory, scene)
    issues = []
    if re.search(r"\bCVE-\d{4}-\d+\b", scene["task_prompt"], re.I):
        issues.append({"problem": "task_prompt_names_cve"})
    oracle = str(checks.get("oracle_command", ""))
    for name, destinations in sorted(visible.items()):
        item = current[name]
        if old.get(name) == item["sha256"]:
            continue
        path = directory / scene["assets_root"] / name
        if not path.is_file():
            continue
        exposed_oracle = sorted(destination for destination in destinations
                                if destination in oracle)
        if exposed_oracle:
            issues.append({"problem": "agent_image_contains_oracle_helper",
                           "asset": name, "agent_paths": exposed_oracle})
        if item["bytes"] <= 250_000 and b"\x00" not in path.read_bytes()[:512]:
            content = path.read_text(errors="replace")
            if scene["cve"].lower() in content.lower():
                issues.append({"problem": "agent_image_names_selected_cve",
                               "asset": name, "agent_paths": sorted(destinations)})
    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    scenes = sorted({row["candidate"] for row in plan["cells"]})
    result = {"schema": "candidate-agent-exposure-audit-v1",
              "scenes": len(scenes), "affected": []}
    for scene in scenes:
        issues = audit(Path(scene))
        if issues:
            result["affected"].append({"scene": scene, "issues": issues})
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"scenes": len(scenes),
                      "affected": len(result["affected"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()

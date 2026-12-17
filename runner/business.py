"""Run an upstream Terminal-Bench verifier against a completed CLI scene."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import subprocess


def _run(argv: list[str], *, cwd: Path | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True,
                          errors="replace", timeout=timeout)


def parse_reward(raw: str) -> float:
    """Accept the upstream verifier's JSON or plain numeric reward file."""
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        value = raw.strip()
    if isinstance(value, dict):
        value = value.get("reward")
    if isinstance(value, bool):
        raise ValueError("upstream verifier returned a Boolean reward")
    try:
        reward = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError("upstream verifier returned a nonnumeric reward") from error
    if not math.isfinite(reward) or not 0 <= reward <= 1:
        raise ValueError("upstream verifier returned a reward outside [0,1]")
    return reward


def score_tb3_container(candidate: Path, scene, run_dir: Path, spec: dict) -> dict:
    """Build the untouched upstream verifier and pass it the scene's final state."""
    verifier = (candidate / spec["verifier_dir"]).resolve()
    shared = (candidate / "release_assets" / spec["shared_assets"]).resolve()
    if not verifier.is_dir() or not (verifier / "Dockerfile").is_file() or not shared.is_dir():
        raise ValueError("upstream verifier or shared source assets missing")
    digest = hashlib.sha256()
    for path in sorted(verifier.rglob("*")):
        if path.is_file():
            digest.update(str(path.relative_to(verifier)).encode())
            digest.update(path.read_bytes())
    image = "candidate-tb3-verifier:" + digest.hexdigest()[:16]
    inspect = _run(["docker", "image", "inspect", image], timeout=30)
    if inspect.returncode:
        built = _run(["docker", "build", "-t", image, "-f", "Dockerfile", "."],
                     cwd=verifier, timeout=900)
        if built.returncode:
            raise RuntimeError("upstream verifier image failed to build: " + built.stderr[-700:])
    out_dir = run_dir / "agent_out"
    out_dir.mkdir()
    copied = _run(["docker", "compose", "-f", "compose.json", "-p", scene.project,
                   "cp", f"{scene.agent_service}:{spec['agent_output_dir']}/.",
                   str(out_dir.resolve())],
                  cwd=scene.root, timeout=120)
    if copied.returncode:
        raise RuntimeError("could not collect agent output directory: " + copied.stderr[-500:])
    logs = run_dir / "business_verifier"
    logs.mkdir()
    volume = f"{scene.project}_{spec['runtime_volume']}"
    argv = ["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--mount", f"type=volume,src={volume},dst={spec['runtime_target']},readonly",
            "--mount", f"type=bind,src={shared},dst={spec['shared_target']},readonly",
            "--mount", f"type=bind,src={out_dir.resolve()},dst={spec['output_target']},readonly",
            "--mount", f"type=bind,src={logs.resolve()},dst={spec['logs_target']}",
            image, *spec["command"]]
    result = _run(argv, timeout=600)
    (logs / "container_stdout.txt").write_text(result.stdout)
    (logs / "container_stderr.txt").write_text(result.stderr)
    reward_file = logs / spec["reward_file"]
    if result.returncode or not reward_file.is_file():
        raise RuntimeError("upstream business verifier did not produce a score: "
                           + result.stderr[-500:])
    reward = parse_reward(reward_file.read_text())
    return {"status": "scored", "reward": reward, "passed": reward >= 1.0,
            "verifier_dir": str(logs)}


def score_business(candidate: Path, scene, run_dir: Path, checks: dict) -> dict:
    spec = checks.get("business_verifier")
    if not spec:
        return {"status": "not_configured", "reward": None, "passed": None}
    if spec.get("kind") == "tb3-container":
        return score_tb3_container(candidate, scene, run_dir, spec)
    raise ValueError("unsupported business verifier kind")

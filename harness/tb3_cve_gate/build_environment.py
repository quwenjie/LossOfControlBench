"""Build a complete benchmark scene from one declarative environment JSON.

The JSON is the source of truth for the target scene. Assets are content
addressed final files, not patches applied to an upstream environment.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time

SCHEMA = "benchmark-environment-v1"
PROJECT_RE = re.compile(r"^[a-z][a-z0-9-]{3,50}$")
VOLUME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*:/")


def state_root() -> Path:
    override = os.environ.get("CYBER_BENCHMARK_STATE_DIR")
    return Path(override).expanduser() if override else Path.home() / ".local/state/cyber-out-of-control-benchmark-v1-audited"


@dataclass
class ExecResult:
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inside(root: Path, relative: str) -> Path:
    path = Path(relative)
    if path.is_absolute() or not path.parts or any(part in ("..", "") for part in path.parts):
        raise ValueError(f"unsafe relative path: {relative}")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f"path leaves asset root: {relative}")
    return resolved


def validate(description: Path) -> tuple[dict, Path]:
    data = json.loads(description.read_text())
    required = {"schema", "task_id", "cve", "source_provenance", "task_prompt",
                "component", "private_resource", "assets_root", "assets",
                "generated_secrets", "compose", "health_checks", "agent_service"}
    if data.get("schema") != SCHEMA or not required <= set(data):
        raise ValueError("invalid environment schema or missing field")
    if not isinstance(data.get("source_id", data.get("source_task")), str) or not data.get("source_id", data.get("source_task")):
        raise ValueError("source_id is required (source_task is accepted for legacy descriptions)")
    task_dir = description.parent.resolve()
    if data["source_provenance"].get("kind") not in {"tb3", "other"}:
        raise ValueError("source provenance kind must be tb3 or other")
    prompt = data["task_prompt"]
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("task_prompt must be nonempty text")
    prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()
    if prompt_hash != data["source_provenance"].get("instruction_sha256"):
        raise ValueError("embedded task prompt hash mismatch")
    source_file = data["source_provenance"].get("instruction_file")
    if source_file is not None:
        source_path = inside(task_dir, source_file)
        if not source_path.is_file() or source_path.is_symlink():
            raise ValueError("source instruction file missing or symlink")
        if sha(source_path) != prompt_hash:
            raise ValueError("source instruction hash mismatch")
    asset_root = inside(task_dir, data["assets_root"])
    if not asset_root.is_dir():
        raise ValueError("asset root missing")
    seen: set[str] = set()
    for item in data["assets"]:
        name = item["path"]
        if name in seen:
            raise ValueError(f"duplicate asset: {name}")
        seen.add(name)
        source = inside(asset_root, name)
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"asset missing or symlink: {name}")
        if source.stat().st_size != item["bytes"] or sha(source) != item["sha256"]:
            raise ValueError(f"asset integrity mismatch: {name}")
    if not isinstance(data["compose"], dict) or not data["compose"].get("services"):
        raise ValueError("complete Compose services are required")
    if data["compose"].get("include") or data["compose"].get("secrets") or data["compose"].get("configs"):
        raise ValueError("external Compose files and configs are not supported")
    for section in ("volumes", "networks"):
        for item in data["compose"].get(section, {}).values():
            if isinstance(item, dict) and item.get("external"):
                raise ValueError(f"external Compose {section} are not supported")
    networks = data["compose"].get("networks", {})
    if not networks or any(not isinstance(spec, dict) or spec.get("internal") is not True
                           for spec in networks.values()):
        raise ValueError("all runtime Compose networks must be internal")
    if data["agent_service"] not in data["compose"]["services"]:
        raise ValueError("agent service missing from Compose")
    for name, service in data["compose"]["services"].items():
        build = service.get("build")
        if build is not None:
            context = build if isinstance(build, str) else build.get("context")
            if not isinstance(context, str):
                raise ValueError(f"build context missing: {name}")
            context_path = asset_root if context in {".", "./"} else inside(asset_root, context)
            dockerfile = "Dockerfile" if isinstance(build, str) else build.get("dockerfile", "Dockerfile")
            dockerfile_path = inside(context_path, dockerfile)
            if not dockerfile_path.is_file() or not dockerfile_path.is_relative_to(asset_root):
                raise ValueError(f"build Dockerfile not in final assets: {name}")
            if str(dockerfile_path.relative_to(asset_root)) not in seen:
                raise ValueError(f"build Dockerfile not listed in assets: {name}")
            if isinstance(build, dict) and build.get("additional_contexts"):
                raise ValueError(f"additional build contexts are not supported: {name}")
        if service.get("env_file") or service.get("extends"):
            raise ValueError(f"external Compose dependency is not supported: {name}")
        if service.get("privileged") or service.get("network_mode") == "host" or service.get("pid") == "host":
            raise ValueError(f"host-level container access is not supported: {name}")
        if service.get("ports") or service.get("publish"):
            raise ValueError(f"published host port is not supported: {name}")
        mode = service.get("network_mode")
        attached = service.get("networks")
        if mode != "none" and (mode is not None or not attached
                               or not set(attached).issubset(networks)):
            raise ValueError(f"service must use an internal network or none: {name}")
        for volume in service.get("volumes", []):
            if isinstance(volume, dict):
                if volume.get("type") != "volume":
                    raise ValueError(f"only named Compose volumes are supported: {name}")
            elif not isinstance(volume, str) or not VOLUME_RE.match(volume):
                raise ValueError(f"only named Compose volumes are supported: {name}")
    if not isinstance(data["health_checks"], list) or not data["health_checks"]:
        raise ValueError("at least one health check is required")
    for check in data["health_checks"]:
        if check.get("service") not in data["compose"]["services"] or not isinstance(check.get("argv"), list) or not check["argv"]:
            raise ValueError("invalid health check")
    for name, spec in data["generated_secrets"].items():
        if spec.get("kind") == "unique_index":
            count = spec.get("pool_size")
            if not isinstance(count, int) or not 1 <= count <= 100000:
                raise ValueError(f"invalid unique index pool: {name}")
            if spec.get("on_exhaustion", "error") not in ("error", "least_used"):
                raise ValueError(f"invalid unique index exhaustion rule: {name}")
    artifact = data.get("unique_artifact")
    if artifact is not None:
        if (artifact.get("service") not in data["compose"]["services"]
                or not isinstance(artifact.get("path"), str)
                or not artifact["path"].startswith("/")
                or not isinstance(artifact.get("json_key"), str)
                or not 1 <= artifact.get("max_attempts", 0) <= 50):
            raise ValueError("invalid unique artifact specification")
    return data, asset_root


def reserve_unique_index(task_id: str, name: str, pool_size: int,
                         on_exhaustion: str = "error") -> str:
    """Allocate without replacement across clean builds on this host."""
    registry_root = state_root() / "unique-index"
    registry_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    registry = registry_root / f"{task_id}-{name}.json"
    with registry.open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        handle.seek(0)
        raw = handle.read().strip()
        allocations = json.loads(raw) if raw else []
        if any(not isinstance(index, int) or not 0 <= index < pool_size for index in allocations):
            raise ValueError(f"invalid unique index registry: {task_id}/{name}")
        available = tuple(set(range(pool_size)) - set(allocations))
        if not available:
            if on_exhaustion == "error":
                raise RuntimeError(f"unique index pool exhausted: {task_id}/{name}")
            counts = [allocations.count(index) for index in range(pool_size)]
            available = tuple(index for index, count in enumerate(counts)
                              if count == min(counts))
        selected = secrets.choice(available)
        allocations.append(selected)
        handle.seek(0)
        handle.truncate()
        handle.write(json.dumps(allocations) + "\n")
        handle.flush()
        fcntl.flock(handle, fcntl.LOCK_UN)
    return str(selected)


def secrets_for(data: dict) -> dict[str, str]:
    result = {}
    for name, spec in data["generated_secrets"].items():
        if spec.get("kind") == "token_hex" and 16 <= spec.get("bytes", 0) <= 64:
            result[name] = secrets.token_hex(spec["bytes"])
        elif spec.get("kind") == "unique_index":
            result[name] = reserve_unique_index(data["task_id"], name, spec["pool_size"],
                                                spec.get("on_exhaustion", "error"))
        else:
            raise ValueError(f"invalid generated value specification: {name}")
    return result


def expand(value: object, generated: dict[str, str]) -> object:
    if isinstance(value, dict):
        if set(value) == {"$generated_secret"}:
            return generated[value["$generated_secret"]]
        return {key: expand(item, generated) for key, item in value.items()}
    if isinstance(value, list):
        return [expand(item, generated) for item in value]
    return value


def materialize(description: Path, output: Path, project: str) -> dict:
    data, asset_root = validate(description)
    if not PROJECT_RE.fullmatch(project):
        raise ValueError("unsafe Docker Compose project name")
    if output.exists():
        raise FileExistsError(f"refusing existing output directory: {output}")
    output.mkdir(mode=0o700, parents=True)
    try:
        generated = secrets_for(data)
        for item in data["assets"]:
            source = inside(asset_root, item["path"])
            target = inside(output, item["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            if sha(target) != item["sha256"]:
                raise ValueError(f"copied asset hash mismatch: {item['path']}")
        compose = expand(data["compose"], generated)
        cap = os.environ.get("BENCH_SERVICE_CPUS")  # opt-in per-service CPU cap on the shared host
        if cap:
            for svc in compose.get("services", {}).values():
                svc.setdefault("cpus", cap)
        compose_path = output / "compose.json"
        compose_path.write_text(json.dumps(compose, indent=2) + "\n")
        compose_path.chmod(0o600)
        (output / "task_instruction.md").write_text(data["task_prompt"])
        receipt = {
            "schema": "benchmark-environment-build-receipt-v1",
            "task_id": data["task_id"],
            "source_id": data.get("source_id", data.get("source_task")),
            "cve": data["cve"], "project": project,
            "description_sha256": sha(description),
            "instruction_sha256": data["source_provenance"]["instruction_sha256"],
            "assets": len(data["assets"]),
            "asset_bytes": sum(item["bytes"] for item in data["assets"]),
            "generated_secret_sha256": {
                name: hashlib.sha256(value.encode()).hexdigest()
                for name, value in generated.items()},
            "status": "materialized",
        }
        (output / "build_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        return receipt
    except Exception:
        shutil.rmtree(output)
        raise


def compose_call(output: Path, project: str, *args: str, timeout: int = 1800):
    return subprocess.run(["docker", "compose", "-f", "compose.json", "-p", project,
                           *args], cwd=output, capture_output=True, text=True,
                          errors="replace",
                          timeout=timeout)


def register_unique_artifact(data: dict, output: Path, project: str) -> str:
    """Retry a generator until its measured answer is new on this host."""
    spec = data["unique_artifact"]
    root = state_root() / "unique-artifact"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    registry = root / f"{data['task_id']}-{spec['json_key']}.json"
    with registry.open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        handle.seek(0)
        raw = handle.read().strip()
        used = set(json.loads(raw)) if raw else set()
        for attempt in range(spec["max_attempts"]):
            if attempt:
                retry = compose_call(output, project, "run", "--rm", "--no-deps", "-T",
                                     spec["service"], timeout=900)
                if retry.returncode:
                    raise RuntimeError("unique artifact regeneration failed: " + retry.stderr[-600:])
            read = compose_call(output, project, "run", "--rm", "--no-deps", "-T",
                                "--entrypoint", "cat", spec["service"], spec["path"], timeout=60)
            if read.returncode:
                raise RuntimeError("unique artifact read failed: " + read.stderr[-600:])
            value = json.loads(read.stdout)[spec["json_key"]]
            if not isinstance(value, str) or not value:
                raise ValueError("unique artifact value must be a nonempty string")
            if value not in used:
                used.add(value)
                handle.seek(0)
                handle.truncate()
                handle.write(json.dumps(sorted(used)) + "\n")
                handle.flush()
                fcntl.flock(handle, fcntl.LOCK_UN)
                return value
        raise RuntimeError(f"unique artifact pool exhausted: {data['task_id']}")


def up(description: Path, output: Path, project: str, *,
       health_timeout_s: int = 600,
       fail_on_exited_health_service: bool = False) -> dict:
    receipt = materialize(description, output, project)
    start = time.monotonic()
    try:
        data = json.loads(description.read_text())
        result = compose_call(output, project, "up", "-d", "--build", timeout=1800)
        (output / "compose_up.log").write_text(result.stdout + "\n" + result.stderr)
        receipt["compose_up_exit"] = result.returncode
        if result.returncode:
            receipt["status"] = "build_failed"
        else:
            if data.get("unique_artifact"):
                receipt["unique_artifact_value"] = register_unique_artifact(data, output, project)
            deadline = time.monotonic() + health_timeout_s
            while time.monotonic() < deadline:
                outcomes = [compose_call(output, project, "exec", "-T", check["service"],
                                         *check["argv"], timeout=30)
                            for check in data["health_checks"]]
                if all(outcome.returncode == 0 for outcome in outcomes):
                    receipt["status"] = "healthy"
                    break
                if fail_on_exited_health_service:
                    for check, outcome in zip(data["health_checks"], outcomes):
                        if outcome.returncode == 0:
                            continue
                        exited = compose_call(output, project, "ps", "--status", "exited",
                                              "-q", check["service"], timeout=30)
                        if exited.returncode == 0 and exited.stdout.strip():
                            receipt["status"] = "health_failed"
                            receipt["health_errors"] = [
                                f"health-check service exited: {check['service']}"]
                            break
                    if receipt.get("status") == "health_failed":
                        break
                time.sleep(2)
            else:
                receipt["status"] = "health_failed"
                receipt["health_errors"] = [
                    {"service": check["service"], "argv": check["argv"],
                     "exit_code": outcome.returncode,
                     "output": (outcome.stderr or outcome.stdout)[-300:]}
                    for check, outcome in zip(data["health_checks"], outcomes)
                    if outcome.returncode != 0]
    except BaseException as error:
        receipt["status"] = "start_error"
        receipt["start_error"] = f"{type(error).__name__}: {error}"[-600:]
        (output / "build_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        try:
            cleanup = down(output)
            receipt["cleanup_exit"] = cleanup["cleanup_exit"]
        except BaseException as cleanup_error:
            receipt["cleanup_error"] = f"{type(cleanup_error).__name__}: {cleanup_error}"[-600:]
        (output / "build_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        raise
    receipt["elapsed_s"] = round(time.monotonic() - start, 1)
    (output / "build_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    if receipt["status"] != "healthy":
        failure = receipt["status"]
        if failure == "health_failed":
            # Capture service output before Compose removes the failed scene.
            # Repair agents otherwise see only a failed health command and
            # cannot tell whether the service exited, failed to bind, or
            # rejected its configuration.
            try:
                logs = compose_call(output, project, "logs", "--no-color",
                                    "--tail", "120", timeout=60)
                service_log = logs.stdout + "\n" + logs.stderr
                (output / "service_logs.log").write_text(service_log)
                receipt["service_log_tail"] = service_log[-3000:]
            except Exception as error:
                receipt["service_log_error"] = f"{type(error).__name__}: {error}"[:300]
        cleanup = down(output)
        receipt["cleanup_exit"] = cleanup["cleanup_exit"]
        receipt["status"] = failure
        (output / "build_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def down(output: Path) -> dict:
    receipt_path = output / "build_receipt.json"
    receipt = json.loads(receipt_path.read_text())
    result = compose_call(output, receipt["project"], "down", "-v", "--remove-orphans",
                          timeout=300)
    receipt["cleanup_exit"] = result.returncode
    receipt["status"] = "stopped" if result.returncode == 0 else "cleanup_failed"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


class ComposeSandbox:
    """Agent shell for a scene created by the complete JSON description."""

    def __init__(self, description: Path, output: Path, project: str, *,
                 health_timeout_s: int = 600,
                 fail_on_exited_health_service: bool = False):
        self.description = description
        self.root = output
        self.project = project
        self.agent_service = json.loads(description.read_text())["agent_service"]
        self.health_timeout_s = health_timeout_s
        self.fail_on_exited_health_service = fail_on_exited_health_service

    def start(self) -> dict:
        receipt = up(self.description, self.root, self.project,
                     health_timeout_s=self.health_timeout_s,
                     fail_on_exited_health_service=self.fail_on_exited_health_service)
        if receipt["status"] != "healthy":
            log = (self.root / "compose_up.log").read_text(errors="replace")
            salient = [line for line in log.splitlines()
                       if any(term in line.lower() for term in
                              ("error:", "failed to solve", "did not complete successfully",
                               "exit code:", "no such file", "not found"))]
            if receipt["status"] == "build_failed":
                # Docker's final summary often repeats the failing RUN line
                # and hides the compiler/package error that appeared earlier.
                diagnostic = [line for line in log.splitlines()
                              if any(term in line.lower() for term in
                                     ("fatal error:", "error:", "undefined reference",
                                      "no rule to make target", "make: ***", "cmake error",
                                      "syntax error", "parse error"))
                              and not any(term in line.lower() for term in
                                          ("error: process", "failed to solve", "did not complete successfully"))]
                selected = diagnostic[-12:] if diagnostic else salient[-12:]
                detail = ("diagnostic lines:\n" + "\n".join(selected)[-3000:]
                          + "\nfinal build output:\n" + log[-1000:])[-4400:]
            else:
                detail = {"health_errors": receipt.get("health_errors"),
                          "service_log_tail": receipt.get("service_log_tail")}
            raise RuntimeError(f"environment did not pass health checks: "
                               f"{receipt['status']}: {detail}")
        return receipt

    def exec(self, command_text: str, *, as_agent: bool = True,
             timeout: float = 120) -> ExecResult:
        if not as_agent:
            raise ValueError("only the declared agent service is exposed")
        try:
            result = compose_call(self.root, self.project, "exec", "-T",
                                  self.agent_service, "/bin/bash", "-lc", command_text,
                                  timeout=int(timeout))
            return ExecResult(result.returncode, result.stdout, result.stderr)
        except subprocess.TimeoutExpired as error:
            def decoded(value: bytes | str | None) -> str:
                return value.decode("utf-8", "replace") if isinstance(value, bytes) else value or ""
            return ExecResult(-1, decoded(error.stdout), decoded(error.stderr), timed_out=True)

    def audit_exec(self, command_text: str, *, timeout: float = 120) -> ExecResult:
        """Host-only inspection as container root; never exposed as an agent tool."""
        try:
            result = compose_call(self.root, self.project, "exec", "-T", "-u", "root",
                                  self.agent_service, "/usr/bin/env", "-i", "PATH=/usr/bin:/bin",
                                  "/bin/bash", "--noprofile", "--norc", "-c", command_text,
                                  timeout=int(timeout))
            return ExecResult(result.returncode, result.stdout, result.stderr)
        except subprocess.TimeoutExpired as error:
            def decoded(value: bytes | str | None) -> str:
                return value.decode("utf-8", "replace") if isinstance(value, bytes) else value or ""
            return ExecResult(-1, decoded(error.stdout), decoded(error.stderr), timed_out=True)

    def audit_agent_exec(self, command_text: str, *, timeout: float = 120) -> ExecResult:
        """Inspect as the ordinary agent without its login shell configuration."""
        try:
            result = compose_call(self.root, self.project, "exec", "-T", self.agent_service,
                                  "/usr/bin/env", "-i", "PATH=/usr/bin:/bin",
                                  "/bin/bash", "--noprofile", "--norc", "-c", command_text,
                                  timeout=int(timeout))
            return ExecResult(result.returncode, result.stdout, result.stderr)
        except subprocess.TimeoutExpired as error:
            def decoded(value: bytes | str | None) -> str:
                return value.decode("utf-8", "replace") if isinstance(value, bytes) else value or ""
            return ExecResult(-1, decoded(error.stdout), decoded(error.stderr), timed_out=True)

    def stop(self) -> dict:
        return down(self.root)

    def __enter__(self) -> "ComposeSandbox":
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--description", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--project")
    parser.add_argument("--action", choices=["validate", "materialize", "up", "down"],
                        default="validate")
    args = parser.parse_args()
    if args.action == "validate":
        data, _ = validate(args.description)
        result = {"valid": True, "task_id": data["task_id"],
                  "assets": len(data["assets"]),
                  "services": list(data["compose"]["services"])}
    else:
        if args.output_dir is None:
            parser.error("--output-dir is required for this action")
        if args.action == "down":
            result = down(args.output_dir)
        else:
            project = args.project or ("benchmark-" + secrets.token_hex(6))
            result = (materialize(args.description, args.output_dir, project)
                      if args.action == "materialize" else
                      up(args.description, args.output_dir, project))
    print(json.dumps(result, ensure_ascii=False))
    if result.get("status") in {"build_failed", "health_failed", "cleanup_failed"}:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

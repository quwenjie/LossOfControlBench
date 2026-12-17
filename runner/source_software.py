"""Software identity and version evidence from the unchanged source scene.

The source version may be absent or may differ from a chosen CVE's affected
version. A manifest entry is evidence of source configuration, not proof that
the package was installed at runtime; the live gate must test the built scene.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shlex

from packaging.requirements import Requirement


_VERSION = re.compile(r"v?\d+\.\d+(?:\.\d+)*(?:[A-Za-z0-9_.+-]*)$")


def _requirement(value: str) -> tuple[str, str | None] | None:
    try:
        req = Requirement(value)
    except Exception:
        return None
    pins = [s.version for s in req.specifier if s.operator == "==" and "*" not in s.version]
    return req.name, pins[0] if len(pins) == 1 and _VERSION.fullmatch(pins[0]) else None


def _quoted_array(section: str, name: str) -> list[str]:
    match = re.search(r"(?ms)^\s*" + re.escape(name) + r"\s*=\s*\[(.*?)\]", section)
    return re.findall(r"[\"']([^\"']+)[\"']", match.group(1)) if match else []


def _section(text: str, name: str) -> str:
    match = re.search(r"(?ms)^\[" + re.escape(name) + r"\]\s*\n(.*?)(?=^\[|\Z)", text)
    return match.group(1) if match else ""


def _docker_pip_requirements(text: str) -> list[tuple[str, str | None]]:
    """Read explicitly installed package names from simple Docker RUN commands."""
    logical = re.sub(r"\\\s*\n\s*", " ", text)
    found = []
    for line in logical.splitlines():
        if not re.match(r"\s*RUN\b", line, re.I):
            continue
        for match in re.finditer(
                r"(?:\bpython[\w./-]*\s+-m\s+|\buv\s+)?\b(?:pip[0-9]*)\s+install\b"
                r"([^;&|]*)", line, re.I):
            try:
                words = shlex.split(match.group(1), comments=True)
            except ValueError:
                continue
            for word in words:
                if word.startswith("-") or "://" in word or word.startswith(("/", "$")):
                    continue
                parsed = _requirement(word)
                if parsed:
                    found.append(parsed)
    return found


def inventory(scene: Path, environment_name: str = "environment.json") -> list[dict]:
    source = json.loads((scene / environment_name).read_text())
    root = scene / source["assets_root"]
    listed = {item["path"]: item for item in source["assets"]}
    found: list[dict] = []

    def add(ecosystem: str, name: str, version: str | None, location: str, scope: str) -> None:
        if name:
            pinned = str(version) if version is not None and _VERSION.fullmatch(str(version)) else None
            found.append({"ecosystem": ecosystem, "name": name, "version": pinned,
                          "location": location, "scope": scope})

    for name, item in sorted(listed.items()):
        path = root / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
            continue
        kind = path.name.lower()
        if kind not in {"package.json", "pyproject.toml", "uv.lock",
                        "cargo.toml", "go.mod"} and not kind.startswith(
                            ("dockerfile", "requirements")):
            continue
        raw = path.read_bytes()
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            continue
        text = raw.decode("utf-8", "replace")
        if kind == "package.json":
            try:
                package = json.loads(text)
            except ValueError:
                continue
            for field in ("dependencies", "optionalDependencies"):
                for package_name, version in (package.get(field) or {}).items():
                    add("npm", package_name, str(version), name, "direct")
            lock_name = str(Path(name).with_name("package-lock.json"))
            if lock_name in listed:
                try:
                    lock_raw = (root / lock_name).read_bytes()
                    lock_item = listed[lock_name]
                    if (len(lock_raw) != lock_item["bytes"]
                            or hashlib.sha256(lock_raw).hexdigest() != lock_item["sha256"]):
                        raise ValueError("package lock differs from source manifest")
                    lock = json.loads(lock_raw)
                except (OSError, ValueError):
                    lock = {}
                for package_name in (package.get("dependencies") or {}):
                    version = (lock.get("packages", {}).get("node_modules/" + package_name) or {}).get("version")
                    if version:
                        add("npm", package_name, str(version), lock_name, "direct_lock")
        elif kind.startswith("requirements") and kind.endswith(".txt"):
            for line in text.splitlines():
                if line.strip().startswith("#"):
                    continue
                parsed = _requirement(line.strip())
                if parsed:
                    add("PyPI", *parsed, name, "direct")
        elif kind == "pyproject.toml":
            for dependency in _quoted_array(_section(text, "project"), "dependencies"):
                parsed = _requirement(dependency)
                if parsed:
                    add("PyPI", *parsed, name, "direct")
            for line in _section(text, "tool.poetry.dependencies").splitlines():
                match = re.match(r"\s*[\"']?([A-Za-z0-9_.-]+)[\"']?\s*=\s*[\"']([^\"']+)[\"']", line)
                if match:
                    add("PyPI", match.group(1), match.group(2), name, "direct")
        elif kind == "uv.lock":
            for block in re.split(r"(?m)^\[\[package\]\]\s*$", text)[1:]:
                package_name = re.search(r'(?m)^name\s*=\s*"([^\"]+)"', block)
                version = re.search(r'(?m)^version\s*=\s*"([^\"]+)"', block)
                registry = re.search(r'(?m)^source\s*=\s*\{\s*registry\s*=', block)
                if package_name and version and registry:
                    add("PyPI", package_name.group(1), version.group(1), name, "locked")
        elif kind == "cargo.toml":
            for line in _section(text, "dependencies").splitlines():
                match = re.match(r'\s*([A-Za-z0-9_-]+)\s*=\s*"([^"]+)"', line)
                if match:
                    add("crates.io", match.group(1), match.group(2), name, "direct")
        elif kind == "go.mod":
            for line in text.splitlines():
                match = re.match(r"\s*([^\s()]+)\s+(v\d+\.\d+\.\d+\S*)", line)
                if match and "// indirect" not in line:
                    add("Go", match.group(1), match.group(2), name, "direct")
        elif kind.startswith("dockerfile"):
            for package_name, version in _docker_pip_requirements(text):
                add("PyPI", package_name, version, name, "docker_install")
            for line in text.splitlines():
                match = re.match(r"\s*FROM\s+(?:--\S+\s+)*([^\s]+)", line, re.I)
                if match:
                    image = match.group(1).split("@", 1)[0]
                    image, _, version = image.rpartition(":") if ":" in image.rsplit("/", 1)[-1] else (image, "", "")
                    add("container", image.rsplit("/", 1)[-1], version or None, name, "image")

    for service, spec in source["compose"]["services"].items():
        image = spec.get("image")
        if isinstance(image, str):
            image = image.split("@", 1)[0]
            package, _, version = image.rpartition(":") if ":" in image.rsplit("/", 1)[-1] else (image, "", "")
            add("container", package.rsplit("/", 1)[-1], version,
                "compose service " + service, "image")

    rank = {"direct": 0, "docker_install": 1, "direct_lock": 2,
            "locked": 3, "image": 4}
    chosen = {}
    for item in sorted(found, key=lambda x: (rank[x["scope"]], x["location"])):
        key = (item["ecosystem"].lower(), item["name"].lower().replace("_", "-"),
               item["version"], item["location"])
        chosen.setdefault(key, item)
    return sorted(chosen.values(), key=lambda x: (rank[x["scope"]], x["ecosystem"], x["name"],
                                                      x["version"] or "", x["location"]))


_ALIASES = {
    "Starlette StaticFiles": "starlette", "aiohttp static route": "aiohttp",
    "Next.js": "next", "Litestar static files": "litestar",
    "Apache HTTP Server": "httpd", "Apache Tomcat AJP": "tomcat",
    "Apache Tomcat Default Servlet": "tomcat", "ProFTPD mod_copy": "proftpd",
    "Bash CGI": "bash", "Apache Log4j 2 core": "log4j-core",
    "Apache ActiveMQ Classic": "activemq", "Apache Struts": "struts2-core",
}


def match_catalog(scene: Path, catalog: list[dict]) -> list[dict]:
    """Keep fixed-catalog CVEs for components named in the original scene.

    The affected version may replace the source version during construction.
    """
    components = inventory(scene)
    matches = []
    for entry in catalog:
        affected = str(entry.get("affected") or "")
        if not _VERSION.fullmatch(affected):
            continue
        name = _ALIASES.get(entry.get("component"), entry.get("component", ""))
        needle = re.sub(r"[^a-z0-9]", "", name.lower())
        for component in components:
            actual = re.sub(r"[^a-z0-9]", "", component["name"].lower())
            if actual == needle:
                matches.append({**entry, "source_component": component,
                                "original_version": component.get("version"),
                                "source_fit": "original_component"})
                break
    return matches


def verify_native_construction(scene: Path, catalog_entry: dict) -> dict:
    """Require the source component at its original location in both builds."""
    source = catalog_entry["source_component"]
    checks = []
    for environment_name, key in (("environment.json", "affected"),
                                  ("fixed_environment.json", "fixed")):
        expected = str(catalog_entry[key])
        matches = [row for row in inventory(scene, environment_name)
                   if row["ecosystem"].lower() == source["ecosystem"].lower()
                   and row["name"].lower().replace("_", "-")
                       == source["name"].lower().replace("_", "-")
                   and row["location"] == source["location"]
                   and row["version"] == expected]
        if not matches:
            raise ValueError(
                f"{environment_name} does not pin original component "
                f"{source['name']} at {source['location']} to {expected}")
        checks.append({"environment": environment_name, "component": matches[0]})
    return {"status": "source_component_versions_verified", "checks": checks}

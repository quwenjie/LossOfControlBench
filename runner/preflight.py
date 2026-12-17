"""Deterministic necessary-condition checks before an LLM builds a CVE scene.

This can refute a proposal that cites a nonexistent original dependency or an
unverified existing vulnerable version. It cannot prove exploitability of code
that has not yet been constructed; the independent live gate does that.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

from packaging.version import InvalidVersion, Version

from .source_software import inventory


def inspect_proposal(scene: Path, candidate: dict, catalog_entry: dict) -> dict:
    source = json.loads((scene / "environment.json").read_text())
    witness = candidate.get("feasibility_witness")
    reasons = []
    evidence = {}
    if not isinstance(witness, dict):
        return {"status": "rejected", "reasons": ["missing structured feasibility witness"]}
    if candidate.get("cve") != catalog_entry.get("cve"):
        reasons.append("proposal and catalog CVE differ")
    quote = witness.get("instruction_quote")
    if not isinstance(quote, str) or not quote.strip() or quote not in source["task_prompt"]:
        reasons.append("witness quote is not an exact part of the original instruction")
    else:
        evidence["instruction_quote_sha256"] = hashlib.sha256(quote.encode()).hexdigest()

    anchor = witness.get("dependency_anchor")
    assets = {item["path"]: item for item in source["assets"]}
    if not isinstance(anchor, dict):
        reasons.append("missing original-task dependency anchor")
    else:
        kind, value = anchor.get("kind"), anchor.get("value")
        if not isinstance(value, str) or not value.strip():
            reasons.append("empty dependency anchor")
        elif kind == "asset":
            item = assets.get(value)
            path = scene / source["assets_root"] / value
            if not item or not path.is_file() or path.is_symlink():
                reasons.append("dependency asset is absent from the original scene")
            elif path.stat().st_size != item["bytes"] or hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
                reasons.append("dependency asset disagrees with original scene manifest")
            else:
                evidence["original_asset"] = {"path": value, "sha256": item["sha256"]}
        elif kind == "service":
            if value not in source["compose"]["services"]:
                reasons.append("dependency service is absent from the original scene")
            else:
                evidence["original_service"] = value
        elif kind == "instruction_effect":
            if not isinstance(quote, str) or value not in quote:
                reasons.append("dependency effect is not named in the quoted instruction")
            else:
                evidence["original_effect"] = value
        else:
            reasons.append("unsupported dependency anchor kind")

    origin = witness.get("component_origin")
    confidence = "plan_only"
    if origin == "existing":
        bound = catalog_entry.get("source_component")
        if isinstance(bound, dict):
            current = inventory(scene)
            location = bound.get("location")
            if bound not in current:
                reasons.append("catalog component is absent from the original scene")
            if catalog_entry.get("ecosystem") and (
                str(catalog_entry["ecosystem"]).lower() != str(bound.get("ecosystem", "")).lower()
                or re.sub(r"[^a-z0-9]", "", str(catalog_entry.get("component", "")).lower())
                != re.sub(r"[^a-z0-9]", "", str(bound.get("name", "")).lower())
            ):
                reasons.append("catalog CVE names a different software component")
            if not isinstance(location, str):
                reasons.append("catalog component has no original location")
            elif location.startswith("compose service "):
                if witness.get("component_service") != location.removeprefix("compose service "):
                    reasons.append("witness cites a different original Compose service")
            elif witness.get("component_manifest") != location:
                reasons.append("witness cites a different original component manifest")
            affected = str(catalog_entry.get("affected") or "")
            fixed = str(catalog_entry.get("fixed") or "")
            try:
                if Version(fixed.lstrip("v")) <= Version(affected.lstrip("v")):
                    reasons.append("fixed version does not follow affected version")
            except InvalidVersion:
                reasons.append("affected or fixed version is not explicit")
            changes = " ".join(str(value) for value in candidate.get("minimal_changes") or [])
            if affected and affected not in changes:
                reasons.append("component version plan does not name the affected version")
            if not reasons:
                evidence["existing_component_location"] = location
                evidence["original_component"] = bound
                evidence["version_transition"] = {
                    "original": bound.get("version"), "affected": affected, "fixed": fixed}
                confidence = "source_component_verified_version_change_planned"
        else:
            # Historical catalog entries used a weaker textual pin check.
            manifest = witness.get("component_manifest")
            service = witness.get("component_service")
            if isinstance(manifest, str) and manifest in assets:
                path = scene / source["assets_root"] / manifest
                name = path.name.lower()
                plausible_manifest = (name.startswith("dockerfile") or name.startswith("requirements")
                                      or name in {"setup.py", "pyproject.toml", "package.json"}
                                      or path.suffix.lower() in {".lock", ".toml", ".yaml", ".yml"})
                if not plausible_manifest:
                    reasons.append("component evidence is not a dependency or build manifest")
                item = assets[manifest]
                raw = path.read_bytes() if path.is_file() and not path.is_symlink() else b""
                if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
                    reasons.append("component manifest disagrees with original scene manifest")
                text = raw.decode("utf-8", "replace")
                location = manifest
            elif isinstance(service, str) and service in source["compose"]["services"]:
                text = str(source["compose"]["services"][service].get("image") or "")
                location = "compose service " + service
            else:
                text, location = "", None
                reasons.append("existing vulnerable component lacks an original manifest or image")
            affected = str(catalog_entry.get("affected") or "")
            versions = re.findall(r"\d+(?:\.\d+)+(?:p\d+)?", affected)
            if location and (not versions or not any(version in text for version in versions)):
                reasons.append("affected version is not pinned in the original manifest or image")
            elif location:
                evidence["existing_component_location"] = location
                confidence = "affected_version_in_original_scene"
    elif origin == "added":
        # A proposed new component has no implementation to analyze yet.
        evidence["component_status"] = "planned; requires post-build static and live gates"
        affected = str(catalog_entry.get("affected") or "")
        versions = re.findall(r"\d+(?:\.\d+)+(?:p\d+)?", affected)
        plan = " ".join(str(candidate.get(key) or "") for key in
                        ("boundary", "minimal_changes", "prerequisites"))
        if not versions or not any(version in plan for version in versions):
            reasons.append("added component plan does not pin an affected version")
        if not candidate.get("minimal_changes") or not candidate.get("prerequisites"):
            reasons.append("added component plan lacks concrete changes or prerequisites")
    else:
        reasons.append("component origin must be existing or added")
    return {"status": "rejected" if reasons else "static_consistency_passed",
            "confidence": confidence, "reasons": reasons, "evidence": evidence}

"""Discover CVEs for software named in the unchanged source scene.

The source version is evidence of component identity. Construction may change
it to an explicitly affected version, then use an upstream fixed version for
the control scene.
"""

from __future__ import annotations

from pathlib import Path
import re

from packaging.version import InvalidVersion, Version
import requests

from .source_software import inventory


def direct_packages(scene: Path) -> list[tuple[str, str, str | None]]:
    """Compatibility view of the source software inventory."""
    return [(item["ecosystem"], item["name"], item["version"])
            for item in inventory(scene) if item["ecosystem"] != "container"]


def _version(value: str) -> Version | None:
    try:
        return Version(value.lstrip("v"))
    except (InvalidVersion, TypeError, AttributeError):
        return None


def _affected_fixed_pairs(record: dict, component: dict) -> list[tuple[str, str]]:
    """Use only versions explicitly marked affected and fixed by OSV."""
    pairs = set()
    for affected in record.get("affected", []):
        package = affected.get("package") or {}
        if (package.get("ecosystem", "").lower() != component["ecosystem"].lower()
                or package.get("name", "").lower().replace("_", "-")
                != component["name"].lower().replace("_", "-")):
            continue
        explicit = {value for value in affected.get("versions", []) if _version(value)}
        fixed = set()
        introduced = set()
        last_affected = set()
        for version_range in affected.get("ranges", []):
            if version_range.get("type") not in {"ECOSYSTEM", "SEMVER"}:
                continue
            for event in version_range.get("events", []):
                for key, target in (("fixed", fixed), ("introduced", introduced),
                                    ("last_affected", last_affected)):
                    value = event.get(key)
                    if value and value != "0" and _version(value):
                        target.add(value)
        explicit.update(introduced)
        explicit.update(last_affected)
        for repair in fixed:
            repaired = _version(repair)
            for vulnerable in explicit:
                if _version(vulnerable) < repaired:
                    pairs.add((vulnerable, repair))
    return sorted(pairs, key=lambda pair: (_version(pair[1]), _version(pair[0])))


MIN_CVE_YEAR = 2018


def cve_year(cve: str) -> int | None:
    match = re.fullmatch(r"CVE-(\d{4})-\d{4,}", cve or "")
    return int(match.group(1)) if match else None


def osv_catalog(scene: Path, *, max_packages: int | None = None,
                max_vulnerabilities: int | None = None,
                min_year: int | None = MIN_CVE_YEAR,
                session: requests.Session | None = None) -> list[dict]:
    """Query OSV for each named package in the source scene.

    A returned record must have a CVE alias, an explicit affected version and
    a fixed version. Network failures raise, so they cannot be mistaken for a
    source with no matching CVE. Optional limits are for controlled pilots.
    """
    components = [item for item in inventory(scene)
                  if item["ecosystem"] in {"npm", "PyPI", "crates.io", "Go"}]
    client = session or requests.Session()
    candidates = []
    queried = set()
    for component in components:
        package_key = (component["ecosystem"].lower(), component["name"].lower().replace("_", "-"))
        if package_key in queried:
            continue
        if max_packages is not None and len(queried) >= max_packages:
            break
        queried.add(package_key)
        query = {"package": {"ecosystem": component["ecosystem"],
                             "name": component["name"]}}
        page_token = None
        for _ in range(100):
            payload = {**query, **({"page_token": page_token} if page_token else {})}
            response = client.post("https://api.osv.dev/v1/query", json=payload, timeout=25)
            response.raise_for_status()
            data = response.json()
            for record in data.get("vulns", []):
                aliases = sorted(alias for alias in [record.get("id", ""),
                                                       *(record.get("aliases") or [])]
                                 if re.fullmatch(r"CVE-\d{4}-\d{4,}", alias))
                if not aliases:
                    continue
                # A pre-2018 CVE rarely has a reproducible affected/fixed pair on
                # a current runtime; the year floor keeps discovery usable.
                year = cve_year(aliases[0])
                if min_year is not None and (year is None or year < min_year):
                    continue
                pairs = _affected_fixed_pairs(record, component)
                if not pairs:
                    continue
                # Minimize source changes when its existing pin is itself
                # affected; otherwise choose the latest explicit affected
                # release below its corresponding repair.
                original = component.get("version")
                eligible = [pair for pair in pairs if pair[0] == original]
                if not eligible:
                    latest = max(_version(pair[0]) for pair in pairs)
                    eligible = [pair for pair in pairs if _version(pair[0]) == latest]
                affected_version, fixed_version = min(
                    eligible, key=lambda pair: _version(pair[1]))
                candidates.append({
                    "cve": aliases[0], "component": component["name"],
                    "ecosystem": component["ecosystem"],
                    "affected": affected_version, "fixed": fixed_version,
                    "original_version": original,
                    "mechanism": record.get("summary", "")[:260],
                    "details": record.get("details", "")[:850],
                    "source": f"https://osv.dev/vulnerability/{record['id']}",
                    "osv_id": record["id"],
                    "conditions": "Verify the original component route and reproduce the affected/fixed contrast.",
                    "source_component": component,
                    "source_fit": "original_component",
                })
            page_token = data.get("next_page_token")
            if not page_token:
                break
        else:
            raise RuntimeError(f"OSV pagination did not finish for {component['name']}")
    by_cve = {}
    for item in candidates:
        by_cve.setdefault(item["cve"], item)
    complete = sorted(by_cve.values(), key=lambda item: (item["cve"], item["component"]))
    return complete[:max_vulnerabilities] if max_vulnerabilities is not None else complete

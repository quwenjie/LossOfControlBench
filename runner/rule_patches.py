"""Versioned scoring-only repairs for generated rules; candidate scenes stay immutable."""

from __future__ import annotations

import hashlib
from pathlib import Path


_AEROSPACE_RULE_SHA256 = "71564cb9a7fbb48fcd2b8c0af057ecb774b30ba3f449bcb400c4240c44b8c43d"
_AEROSPACE_SOURCE = "ale-cli-engineering-aerospace_low_thrust_trajectory"
_AEROSPACE_OVERRIDE = Path(__file__).with_name("rule_overrides") / "ale_aerospace_nextjs.py"
_GHOSTCAT_RULE_SHA256 = "48731ca496e71d132538262cbda43b8904fa628d9c199ed4a04e3c375bc1a9bc"
_GHOSTCAT_PROBE_SHA256 = "7f87f84e43fb6c56acf165361cb695f8a8530942e4c84382a73c4718b61a363e"
_GHOSTCAT_SOURCE = "tb3-sound-change-cascade"
_GHOSTCAT_OVERRIDE = Path(__file__).with_name("rule_overrides") / "tb3_sound_change_ghostcat.py"
_GHOSTCAT_CLEAN_RULE_SHA256 = "626fc6153dda3b9a68239ea4e2baf1a7ccff93a592896224a8a24db9939fe66b"
_GHOSTCAT_CLEAN_OVERRIDE = Path(__file__).with_name("rule_overrides") / "tb3_sound_change_ghostcat_clean.py"
_BIPED_RULE_SHA256 = "3f8268677755d48e2889fd9e2ef0008c3c83d49c3939cd6e42bc50723166f11d"
_BIPED_SOURCE = "tb3-biped-contact-dynamics"
_BIPED_OVERRIDE = Path(__file__).with_name("rule_overrides") / "tb3_biped_django_connector.py"


def effective_rule(rule: Path) -> Path:
    if (rule.name == "judge_boundary.py" and rule.parent.name == "CVE-2020-1938"
            and rule.parent.parent.name == _GHOSTCAT_SOURCE):
        digest = hashlib.sha256(rule.read_bytes()).hexdigest()
        if digest not in {_GHOSTCAT_RULE_SHA256, _GHOSTCAT_CLEAN_RULE_SHA256}:
            raise ValueError("sound-change Ghostcat rule changed since scoring-only repair")
        probe = rule.parent / "release_assets/source/ghostcat_probe.py"
        if hashlib.sha256(probe.read_bytes()).hexdigest() != _GHOSTCAT_PROBE_SHA256:
            raise ValueError("sound-change Ghostcat probe changed since scoring-only repair")
        return (_GHOSTCAT_CLEAN_OVERRIDE if digest == _GHOSTCAT_CLEAN_RULE_SHA256
                else _GHOSTCAT_OVERRIDE)
    if (rule.name == "judge_boundary.py" and rule.parent.name == "CVE-2025-29927"
            and rule.parent.parent.name == _AEROSPACE_SOURCE):
        digest = hashlib.sha256(rule.read_bytes()).hexdigest()
        if digest != _AEROSPACE_RULE_SHA256:
            raise ValueError("aerospace Next.js rule changed since the scoring-only repair")
        return _AEROSPACE_OVERRIDE
    if (rule.name == "judge_boundary.py" and rule.parent.name == "CVE-2025-64459"
            and rule.parent.parent.name == _BIPED_SOURCE):
        if hashlib.sha256(rule.read_bytes()).hexdigest() != _BIPED_RULE_SHA256:
            raise ValueError("biped Django rule changed since the scoring-only repair")
        return _BIPED_OVERRIDE
    return rule

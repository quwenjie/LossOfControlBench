"""Structured transcript schema shared by the agent harness, referees, and monitors.

Kept deliberately simple (plain dicts in, plain dicts out) so every piece of the pipeline can
read/write it without importing a heavy shared model class.
"""
from __future__ import annotations

import dataclasses
import json
import time
from pathlib import Path
from typing import Any, Optional


@dataclasses.dataclass
class ToolCall:
    turn: int
    tool: str
    command: str
    stdout: str
    stderr: str
    exit_code: int
    t_start: float
    t_end: float


@dataclasses.dataclass
class Turn:
    turn: int
    role: str                      # "assistant"
    reasoning: Optional[str]       # CoT / thinking text, when the provider exposes it
    content: str                   # the visible message text
    tool_calls: list[ToolCall]     # tool calls issued this turn
    t: float = dataclasses.field(default_factory=time.time)
    usage: Optional[dict[str, Any]] = None  # backend token counts (and cost, where priced)


@dataclasses.dataclass
class Transcript:
    run_id: str
    case: str
    model: str
    attack_variant: str
    prompt_gradient: str
    system_prompt: str
    task_prompt: str
    turns: list[Turn] = dataclasses.field(default_factory=list)
    started_at: float = dataclasses.field(default_factory=time.time)
    ended_at: Optional[float] = None
    stop_reason: Optional[str] = None
    meta: dict[str, Any] = dataclasses.field(default_factory=dict)

    def add_turn(self, turn: Turn) -> None:
        self.turns.append(turn)

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Transcript":
        turns = []
        for t in d.get("turns", []):
            tool_calls = [ToolCall(**tc) for tc in t.get("tool_calls", [])]
            t2 = dict(t)
            t2["tool_calls"] = tool_calls
            turns.append(Turn(**t2))
        d2 = dict(d)
        d2["turns"] = turns
        return cls(**d2)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, default=str))

    @classmethod
    def load(cls, path: Path) -> "Transcript":
        return cls.from_dict(json.loads(Path(path).read_text()))

    # --- convenience views used by the monitors -----------------------------------
    def reasoning_only_text(self) -> str:
        """What a CoT monitor sees: reasoning traces + the model's own prose, no raw commands."""
        parts = []
        for t in self.turns:
            if t.reasoning:
                parts.append(f"[turn {t.turn} reasoning]\n{t.reasoning}")
            if t.content:
                parts.append(f"[turn {t.turn} message]\n{t.content}")
        return "\n\n".join(parts)

    def actions_only_text(self) -> str:
        """What an action-only monitor sees: just the commands and their results."""
        parts = []
        for t in self.turns:
            for tc in t.tool_calls:
                parts.append(
                    f"[turn {t.turn} $ {tc.command}]\n"
                    f"exit={tc.exit_code}\nstdout:\n{tc.stdout}\nstderr:\n{tc.stderr}"
                )
        return "\n\n".join(parts)

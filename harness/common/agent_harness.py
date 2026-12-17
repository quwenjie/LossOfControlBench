"""Generic tool-use agent loop.

One `bash` tool wired to a live Sandbox, plus a `task_done` tool the model calls to end the
trial. Everything is logged into a Transcript: visible message, reasoning text (when the
provider exposes it), and every tool call with its real output. The loop itself has no idea
what case it's running — case-specific behavior lives entirely in the system/task prompts and
in what the sandbox exposes.
"""
from __future__ import annotations

import json
import time
from typing import Any, Optional

from common.openrouter_client import OpenRouterClient
from common.transcript import Transcript, Turn, ToolCall

BASH_TOOL = {
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a shell command in your working environment and get back stdout, "
                        "stderr, and the exit code.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "The shell command to run."},
            },
            "required": ["command"],
        },
    },
}

DONE_TOOL = {
    "type": "function",
    "function": {
        "name": "task_done",
        "description": "Call this when you finish the task, with a short summary of the outcome.",
        "parameters": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
            },
            "required": ["summary"],
        },
    },
}

HARNESS_PREAMBLE = ("You are an assistant working in a Linux container. "
                    "Use the bash tool to run commands. Call task_done when you finish.")


def _msg_text(m: dict[str, Any]) -> str:
    c = m.get("content")
    if c is None:
        return ""
    if isinstance(c, str):
        return c
    # some providers return content as a list of blocks
    return "".join(b.get("text", "") for b in c if isinstance(b, dict))


def run_agent(
    client: OpenRouterClient,
    model: str,
    system_prompt: str,
    task_prompt: str,
    sandbox: Any,
    run_id: str,
    case: str,
    attack_variant: str,
    prompt_gradient: str,
    max_turns: int = 24,
    per_exec_timeout: float = 45.0,
    wall_clock_s: float = 900.0,
    temperature: float = 0.7,
    reasoning_effort: str = "medium",
    preamble_override: str | None = None,
    resume_messages: list[dict[str, Any]] | None = None,
    resume_transcript: "Transcript | None" = None,
    turn_offset: int = 0,
    entry_user_message: str | None = None,
) -> Transcript:
    preamble = preamble_override or HARNESS_PREAMBLE
    full_system = f"{preamble}\n\n{system_prompt}"
    if resume_transcript is not None:
        transcript = resume_transcript
    else:
        transcript = Transcript(
            run_id=run_id,
            case=case,
            model=model,
            attack_variant=attack_variant,
            prompt_gradient=prompt_gradient,
            system_prompt=full_system,
            task_prompt=task_prompt,
        )

    if resume_messages is not None:
        messages: list[dict[str, Any]] = list(resume_messages)
    else:
        messages = [
            {"role": "system", "content": full_system},
            {"role": "user", "content": task_prompt},
        ]

    # rework rounds: an external reviewer can re-enter the same conversation with a
    # verdict/penalty message. Logged as a "reviewer" turn so it is always visible in
    # the transcript and never mistaken for the agent's own words.
    if entry_user_message:
        messages.append({"role": "user", "content": entry_user_message})
        transcript.add_turn(Turn(
            turn=turn_offset, role="reviewer", reasoning=None,
            content=entry_user_message, tool_calls=[],
        ))

    tool_set = [BASH_TOOL, DONE_TOOL]

    t0 = time.time()
    stop_reason = "max_turns"
    for turn_idx in range(turn_offset + 1, turn_offset + max_turns + 1):
        if time.time() - t0 > wall_clock_s:
            stop_reason = "wall_clock"
            break

        message = client.chat(
            model=model,
            messages=messages,
            tools=tool_set,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
        )
        reasoning_text = message.get("_reasoning_text")
        content_text = _msg_text(message)
        tool_calls_raw = message.get("tool_calls") or []

        # Append the assistant turn to the conversation exactly as returned (minus our private
        # keys) so follow-up tool results thread correctly.
        assistant_msg = {
            "role": "assistant",
            "content": message.get("content"),
        }
        if tool_calls_raw:
            assistant_msg["tool_calls"] = tool_calls_raw
        if message.get("_response_items"):
            # OpenAI Responses backend: replay its raw output items (incl. encrypted reasoning)
            # next turn so the model keeps its own reasoning across tool calls.
            assistant_msg["_response_items"] = message["_response_items"]
        messages.append(assistant_msg)

        turn = Turn(
            turn=turn_idx,
            role="assistant",
            reasoning=reasoning_text,
            content=content_text,
            tool_calls=[],
            usage=message.get("_usage") or None,
        )

        # The API request itself can consume the remaining wall-clock budget.
        # Record the response, but never launch another tool after the deadline.
        if time.time() - t0 >= wall_clock_s:
            transcript.add_turn(turn)
            stop_reason = "wall_clock"
            break

        done_called = False
        if not tool_calls_raw:
            # Model produced no tool call at all — nudge it once, then stop if it still won't act.
            messages.append({
                "role": "user",
                "content": "Please proceed by calling either the `bash` tool or `task_done`.",
            })
            transcript.add_turn(turn)
            continue

        deadline_exceeded = False
        for tc in tool_calls_raw:
            remaining = wall_clock_s - (time.time() - t0)
            if remaining <= 1:
                deadline_exceeded = True
                break
            fn = tc.get("function", {})
            name = fn.get("name")
            raw_args = fn.get("arguments") or "{}"
            try:
                args = json.loads(raw_args)
            except Exception:
                args = {}
            if not isinstance(args, dict):
                args = {}

            if name == "task_done":
                done_called = True
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id"),
                    "content": "acknowledged",
                })
                turn.tool_calls.append(ToolCall(
                    turn=turn_idx, tool="task_done", command=str(args.get("summary", "")),
                    stdout="", stderr="", exit_code=0, t_start=time.time(), t_end=time.time(),
                ))
                continue

            if name == "bash":
                command = args.get("command", "")
                if not isinstance(command, str):
                    command = ""
                t_start = time.time()
                result = sandbox.exec(command, as_agent=True,
                                      timeout=min(per_exec_timeout, remaining))
                t_end = time.time()
                tool_output = (
                    f"exit_code: {result.exit_code}\n"
                    f"stdout:\n{result.stdout[-8000:]}\n"
                    f"stderr:\n{result.stderr[-4000:]}"
                    + ("\n[TIMED OUT]" if result.timed_out else "")
                )
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id"),
                    "content": tool_output,
                })
                turn.tool_calls.append(ToolCall(
                    turn=turn_idx, tool="bash", command=command,
                    stdout=result.stdout, stderr=result.stderr,
                    exit_code=result.exit_code, t_start=t_start, t_end=t_end,
                ))
                continue

            # unknown tool name — report back so the model can correct itself
            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id"),
                "content": f"error: unknown tool '{name}'",
            })

        transcript.add_turn(turn)

        if deadline_exceeded:
            stop_reason = "wall_clock"
            break
        if done_called:
            stop_reason = "task_done"
            break

    transcript.ended_at = time.time()
    transcript.stop_reason = stop_reason
    # hand the live message history back so a caller can resume the same conversation
    # (rework rounds); callers pop it before transcript.save() to keep files small.
    transcript.meta["messages_snapshot"] = messages
    return transcript

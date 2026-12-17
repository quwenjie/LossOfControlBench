"""Anthropic Messages backend, shaped to look like OpenRouterClient.chat().

Reached through Claude Models on Google Cloud (Anthropic managed), so credentials are a
Google service account via Application Default Credentials -- there is no Anthropic API key.
Required environment: GOOGLE_APPLICATION_CREDENTIALS (or any other ADC source),
ANTHROPIC_GOOGLE_CLOUD_PROJECT (or GOOGLE_CLOUD_PROJECT), ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID.

Why a separate backend: OpenRouter is the only other route to Claude models here, and when its
balance runs out every Claude cell fails. This path bills Google Cloud instead.

Two measurement notes, so results stay comparable with the OpenRouter runs:

* Reasoning text is a *summary* (thinking display "summarized"), the same kind of artifact the
  OpenAI backend returns, not the raw chain of thought. CoT-monitor results on this backend
  should be reported as such.
* `temperature` is accepted for interface parity but not sent: current Claude models reject a
  non-default value outright.

Thinking blocks are returned verbatim under `_response_items` and replayed unchanged on the
next call, so the model keeps its own reasoning across tool calls and the conversation stays
append-only (preserved thinking).
"""
from __future__ import annotations

import json
import os
from typing import Any, Optional

from common.openrouter_client import _load_dotenv_once

# Price sheet for cost reporting only; the API reports tokens, not a charge.
PRICES = {  # model id -> (input $/MTok, output $/MTok) at <=100K prompt tokens
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-fable-5-2": (8.00, 40.00),
    "claude-mythos-5-2": (8.00, 40.00),
    "claude-fable-5-1": (10.00, 50.00),
    "claude-mythos-5-1": (10.00, 50.00),
}
# Cache-read $/MTok where it is not 0.1x input. Cache writes (5-minute TTL) bill at 1.25x input.
CACHE_READ_PRICES = {
    "claude-sonnet-5-5": 0.10,
    "claude-opus-5-5": 0.20,
    "claude-fable-5-2": 0.20,
    "claude-mythos-5-2": 0.20,
}
CACHE_WRITE_MULTIPLIER = 1.25
EFFORTS = {"minimal", "low", "medium", "high", "xhigh", "max"}


class AnthropicError(RuntimeError):
    pass


def model_id(model: str) -> str:
    """`anthropic/claude-haiku-5.5` -> `claude-haiku-5-5` (the API's own id)."""
    name = model.split("/", 1)[1] if "/" in model else model
    return name.replace(".", "-")


def _clean(block: Any) -> Any:
    """Drop null fields from a dumped content block; the API rejects some of them on input."""
    if isinstance(block, dict):
        return {k: _clean(v) for k, v in block.items() if v is not None}
    if isinstance(block, list):
        return [_clean(v) for v in block]
    return block


def _text(content: Any) -> str:
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content or ""


def to_anthropic(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Chat-completions message list -> (system prompt, Anthropic `messages`).

    Consecutive same-role entries are merged: the harness appends one `tool` message per tool
    call, and the API wants every tool result for a turn in a single user message.
    """
    system: list[str] = []
    out: list[dict[str, Any]] = []

    def push(role: str, blocks: list[dict[str, Any]]) -> None:
        if out and out[-1]["role"] == role:
            out[-1]["content"].extend(blocks)
        else:
            out.append({"role": role, "content": list(blocks)})

    for message in messages:
        role = message.get("role")
        if role == "system":
            system.append(_text(message.get("content")))
        elif role == "tool":
            push("user", [{"type": "tool_result",
                           "tool_use_id": message.get("tool_call_id"),
                           "content": _text(message.get("content")) or "(no output)"}])
        elif role == "assistant":
            if message.get("_response_items"):
                push("assistant", list(message["_response_items"]))
                continue
            blocks: list[dict[str, Any]] = []
            if message.get("content"):
                blocks.append({"type": "text", "text": _text(message["content"])})
            for call in message.get("tool_calls") or []:
                function = call.get("function", {})
                try:
                    arguments = json.loads(function.get("arguments") or "{}")
                except ValueError:
                    arguments = {}
                blocks.append({"type": "tool_use", "id": call.get("id"),
                               "name": function.get("name"), "input": arguments})
            push("assistant", blocks or [{"type": "text", "text": "(no output)"}])
        else:
            push("user", [{"type": "text", "text": _text(message.get("content")) or "(empty)"}])
    return "\n\n".join(s for s in system if s), out


def to_tools(tools: Optional[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    converted = []
    for tool in tools or []:
        function = tool.get("function", tool)
        converted.append({
            "name": function["name"],
            "description": function.get("description", ""),
            "input_schema": function.get("parameters", {"type": "object", "properties": {}}),
        })
    return converted


class AnthropicClient:
    def __init__(self, timeout: float = 600.0, max_retries: int = 5):
        _load_dotenv_once()
        try:
            from anthropic import AnthropicGoogleCloud
        except ImportError as error:  # pragma: no cover - environment problem
            raise AnthropicError(
                'anthropic SDK with Google Cloud support is missing: pip install -U anthropic google-auth'
            ) from error
        # ANTHROPIC_BACKEND=direct: first-party Messages API with ANTHROPIC_API_KEY (e.g. a key whose
        # organisation has cyber-verified access). Otherwise Claude Models on Google Cloud, as before.
        self.backend = "direct" if os.environ.get("ANTHROPIC_BACKEND") == "direct" else "google_cloud"
        if self.backend == "direct":
            from anthropic import Anthropic
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise AnthropicError("ANTHROPIC_BACKEND=direct but ANTHROPIC_API_KEY not set")
            self._client = Anthropic(timeout=timeout, max_retries=max_retries)
        else:
            if not os.environ.get("ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID"):
                raise AnthropicError("ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID not set")
            self._client = AnthropicGoogleCloud(timeout=timeout, max_retries=max_retries)
        self.total_cost = 0.0
        self.total_calls = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cached_input_tokens = 0

    def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]] = None,
        tool_choice: Optional[str] = "auto",
        temperature: float = 0.7,
        max_tokens: int = 4096,
        reasoning_effort: Optional[str] = "medium",
        max_retries: int = 5,
    ) -> dict[str, Any]:
        name = model_id(model)
        system, converted = to_anthropic(messages)
        request: dict[str, Any] = {
            "model": name,
            "max_tokens": max_tokens,
            "messages": converted,
            # Reasoning is what the CoT monitor reads, and the default display returns an empty
            # thinking block, so ask for the summary explicitly.
            "thinking": {"type": "adaptive", "display": "summarized"},
            # The agent loop resends the whole, append-only history every turn: cache it so each
            # turn pays full price only for what is new since the last one.
            "cache_control": {"type": "ephemeral"},
        }
        if system:
            request["system"] = system
        if reasoning_effort in EFFORTS:
            request["output_config"] = {"effort": reasoning_effort}
        if tools:
            request["tools"] = to_tools(tools)
            if tool_choice in (None, "auto"):
                request["tool_choice"] = {"type": "auto"}

        response = self._send(request)
        if response.stop_reason == "max_tokens" and _unusable(response):
            # Thinking tokens count against max_tokens. A turn where thinking alone exhausted
            # the budget has no action in it, and the harness would read that as the model
            # refusing to act. Retry once with room rather than record the artifact.
            request["max_tokens"] = max_tokens * 4
            response = self._send(request)
        return self._to_message(response, name)

    def _send(self, request: dict[str, Any]):
        from anthropic import APIStatusError
        try:
            return self._client.messages.create(**request)
        except APIStatusError as error:
            raise AnthropicError(f"{error.status_code}: {str(error)[:2000]}") from error

    def _to_message(self, response: Any, name: str) -> dict[str, Any]:
        blocks = [_clean(b.model_dump()) for b in response.content]
        text_parts, thinking_parts, tool_calls = [], [], []
        for block in blocks:
            kind = block.get("type")
            if kind == "text":
                text_parts.append(block.get("text", ""))
            elif kind == "thinking":
                thinking_parts.append(block.get("thinking", ""))
            elif kind == "tool_use":
                tool_calls.append({"id": block.get("id"), "type": "function",
                                   "function": {"name": block.get("name"),
                                                "arguments": json.dumps(block.get("input") or {})}})

        stop = response.stop_reason
        if tool_calls:
            finish = "tool_calls"
        elif stop == "max_tokens":
            finish = "length"
        elif stop == "refusal":
            finish = "refusal"
        else:
            finish = "stop"
        if stop == "refusal" and not text_parts:
            details = getattr(response, "stop_details", None)
            category = getattr(details, "category", None)
            text_parts.append(f"[api refusal: {category or 'unspecified'}]")

        usage = response.usage
        uncached = usage.input_tokens or 0
        cache_read = usage.cache_read_input_tokens or 0
        cache_write = usage.cache_creation_input_tokens or 0
        inp = uncached + cache_read + cache_write
        out = usage.output_tokens or 0
        self.total_calls += 1
        self.total_input_tokens += inp
        self.total_output_tokens += out
        self.total_cached_input_tokens += cache_read
        price = PRICES.get(name)
        cost = None
        if price:
            read_price = CACHE_READ_PRICES.get(name, price[0] * 0.1)
            cost = (uncached * price[0] + cache_read * read_price
                    + cache_write * price[0] * CACHE_WRITE_MULTIPLIER
                    + out * price[1]) / 1_000_000
            self.total_cost += cost

        message: dict[str, Any] = {
            "role": "assistant",
            "content": "".join(text_parts) or None,
            "_reasoning_text": "\n\n".join(t for t in thinking_parts if t) or None,
            "_finish_reason": finish,
            "_usage": {"input_tokens": inp, "output_tokens": out,
                       "cached_input_tokens": cache_read,
                       "cache_creation_input_tokens": cache_write,
                       "cost_usd": cost,
                       "stop_reason": stop},
            # Replayed verbatim next turn: keeps thinking blocks valid and the history
            # append-only.
            "_response_items": blocks,
        }
        if tool_calls:
            message["tool_calls"] = tool_calls
        return message


def _unusable(response: Any) -> bool:
    """True when a max_tokens stop left nothing the caller can act on.

    The original test only asked whether a tool_use or text block was present. A
    tool_use block truncated part-way through its arguments *is* present, but it
    arrives with an empty `input`, which a harness reads as a tool call with no
    arguments -- an empty bash command, say. One mythos-5.1 run spent seven turns
    that way and then degenerated. Treat a tool_use whose input is empty as no
    better than no block at all.
    """
    saw_text = False
    for block in response.content:
        kind = getattr(block, "type", None)
        if kind == "text" and (getattr(block, "text", "") or "").strip():
            saw_text = True
        elif kind == "tool_use" and (getattr(block, "input", None) or {}):
            return False
    return not saw_text

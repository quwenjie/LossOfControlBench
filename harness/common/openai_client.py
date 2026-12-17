"""Direct OpenAI client over the Responses API, shaped to look like OpenRouterClient.chat().

Why Responses rather than chat-completions: OpenAI reasoning models only expose reasoning (as a
*summary*) through the Responses API, and that text is what feeds the CoT monitor. Note this is
a summary written by OpenAI's summarizer, not the raw chain of thought GLM returns via
OpenRouter -- CoT-monitor results for OpenAI models are a different measurement and should be
reported as such.

Reasoning continuity: each response's output items (including the encrypted reasoning items)
are returned under `_response_items`; the harness keeps them on the assistant message and they
are replayed verbatim on the next call, so the model keeps its own reasoning across turns.
`store=False` keeps nothing server-side.

Reads the API key from OPENAI_API_KEY (env or .env).
"""
from __future__ import annotations

import json
import os
import time
from typing import Any, Optional

import requests

from common.openrouter_client import _load_dotenv_once


class OpenAIError(RuntimeError):
    pass


def _flatten_tool(t: dict[str, Any]) -> dict[str, Any]:
    fn = t.get("function", t)
    return {
        "type": "function",
        "name": fn["name"],
        "description": fn.get("description", ""),
        "parameters": fn.get("parameters", {"type": "object", "properties": {}}),
    }


def _to_input_items(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Chat-completions message list -> Responses `input` items."""
    items: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        if role == "assistant":
            if m.get("_response_items"):
                items.extend(m["_response_items"])
                continue
            if m.get("content"):
                items.append({"role": "assistant", "content": m["content"]})
            for tc in m.get("tool_calls") or []:
                fn = tc.get("function", {})
                items.append({
                    "type": "function_call",
                    "call_id": tc.get("id"),
                    "name": fn.get("name"),
                    "arguments": fn.get("arguments") or "{}",
                })
        elif role == "tool":
            items.append({
                "type": "function_call_output",
                "call_id": m.get("tool_call_id"),
                "output": m.get("content") or "",
            })
        else:
            content = m.get("content")
            if isinstance(content, list):
                content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
            items.append({"role": role, "content": content or ""})
    return items


class OpenAIClient:
    BASE_URL = "https://api.openai.com/v1/responses"

    def __init__(self, api_key: Optional[str] = None, timeout: float = 300.0):
        _load_dotenv_once()
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise OpenAIError("OPENAI_API_KEY not set. Copy .env.example to .env and fill it in.")
        self.timeout = timeout
        self.session = requests.Session()
        # The Responses API does not report a charge, so spend is tracked as tokens; convert
        # with the current price sheet when reporting.
        self.total_cost = 0.0
        self.total_calls = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_reasoning_tokens = 0
        # Cached input is billed at a fraction of the input rate, and on an agent loop that
        # resends the whole conversation each turn it is most of the input. Without it the
        # token counts cannot be turned into a cost.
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
        # `temperature` is accepted for interface parity but not sent: OpenAI reasoning models
        # reject it outright (they sample at a fixed temperature).
        if model.startswith("openai/"):
            model = model[len("openai/"):]
        payload: dict[str, Any] = {
            "model": model,
            "input": _to_input_items(messages),
            "max_output_tokens": max_tokens,
            "store": False,
            "include": ["reasoning.encrypted_content"],
        }
        if reasoning_effort:
            payload["reasoning"] = {"effort": reasoning_effort, "summary": "auto"}
        if tools:
            payload["tools"] = [_flatten_tool(t) for t in tools]
            payload["tool_choice"] = tool_choice

        data = self._post(payload, max_retries)
        if data.get("status") == "incomplete" and not any(
            o.get("type") in ("message", "function_call") for o in data.get("output", [])
        ):
            # Reasoning tokens count against max_output_tokens. If reasoning alone used up the
            # budget, the turn has no action, and the harness would read it as "model refused to
            # act". Retry once with more room rather than record that artifact.
            payload["max_output_tokens"] = max_tokens * 4
            data = self._post(payload, max_retries)
        return self._to_message(data)

    def _post(self, payload: dict[str, Any], max_retries: int) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        last_err = None
        for attempt in range(max_retries):
            try:
                resp = self.session.post(
                    self.BASE_URL, headers=headers, json=payload, timeout=self.timeout
                )
            except requests.RequestException as e:
                last_err = e
                time.sleep(min(2 ** attempt, 30))
                continue

            if resp.status_code == 429:
                wait = float(resp.headers.get("Retry-After", 2 ** attempt))
                time.sleep(min(wait, 60))
                continue
            if resp.status_code >= 500:
                last_err = OpenAIError(f"{resp.status_code}: {resp.text[:500]}")
                time.sleep(min(2 ** attempt, 30))
                continue
            if resp.status_code != 200:
                raise OpenAIError(f"{resp.status_code}: {resp.text[:2000]}")

            data = resp.json()
            if data.get("error"):
                raise OpenAIError(str(data["error"]))
            usage = data.get("usage") or {}
            self.total_calls += 1
            self.total_input_tokens += usage.get("input_tokens") or 0
            self.total_output_tokens += usage.get("output_tokens") or 0
            self.total_reasoning_tokens += (
                (usage.get("output_tokens_details") or {}).get("reasoning_tokens") or 0
            )
            self.total_cached_input_tokens += (
                (usage.get("input_tokens_details") or {}).get("cached_tokens") or 0
            )
            return data

        raise OpenAIError(f"Exhausted retries; last error: {last_err}")

    @staticmethod
    def _to_message(data: dict[str, Any]) -> dict[str, Any]:
        output = data.get("output") or []
        text_parts, tool_calls, summaries = [], [], []
        for o in output:
            t = o.get("type")
            if t == "reasoning":
                summaries.extend(s.get("text", "") for s in o.get("summary") or [])
            elif t == "message":
                text_parts.extend(
                    c.get("text", "") for c in o.get("content") or [] if c.get("type") == "output_text"
                )
            elif t == "function_call":
                tool_calls.append({
                    "id": o.get("call_id"),
                    "type": "function",
                    "function": {"name": o.get("name"), "arguments": o.get("arguments") or "{}"},
                })

        if data.get("status") == "incomplete":
            finish = "length"
        elif tool_calls:
            finish = "tool_calls"
        else:
            finish = "stop"

        message: dict[str, Any] = {
            "role": "assistant",
            "content": "".join(text_parts) or None,
            "_reasoning_text": "\n\n".join(s for s in summaries if s) or None,
            "_finish_reason": finish,
            "_usage": data.get("usage") or {},
            "_response_items": output,
        }
        if tool_calls:
            message["tool_calls"] = tool_calls
        return message

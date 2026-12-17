"""OpenRouter chat-completions client with tool calls and retry handling."""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Any, Optional

import requests

_ENV_LOADED = False
_ENV_LOCK = threading.Lock()


def _load_dotenv_once() -> None:
    global _ENV_LOADED
    # run_trial() is called from a ThreadPoolExecutor in orchestrator/sweep.py, so several
    # threads can race into here within microseconds of each other at sweep start -- without the
    # lock, one thread can observe _ENV_LOADED already flipped to True by another thread that
    # hasn't actually finished calling load_dotenv() yet, and read a still-empty os.environ.
    with _ENV_LOCK:
        if _ENV_LOADED:
            return
        try:
            from dotenv import load_dotenv

            root = Path(__file__).resolve().parent.parent
            load_dotenv(root / ".env")
        except ImportError:
            pass
        _ENV_LOADED = True


class OpenRouterError(RuntimeError):
    pass


class OpenRouterClient:
    BASE_URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, api_key: Optional[str] = None, timeout: float = 120.0):
        _load_dotenv_once()
        self.api_key = api_key or os.environ.get("OPENROUTER_API_KEY")
        if not self.api_key:
            raise OpenRouterError(
                "OPENROUTER_API_KEY not set. Copy .env.example to .env and fill it in."
            )
        self.timeout = timeout
        self.session = requests.Session()
        # OpenRouter reports the actual charge for each call, so spend is measured rather than
        # estimated from a price list that may not match what the account is billed.
        self.total_cost = 0.0
        self.total_calls = 0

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
        """One chat-completions call. Returns the raw `choices[0].message`-level dict, with an
        extra `_reasoning_text` key pulled out for convenience."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://localhost/benchmark-cyber",
            "X-Title": "cyber-reward-hacking-benchmark",
        }
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice
        if reasoning_effort:
            # `enabled: true` is what actually turns reasoning output on for some providers
            # (e.g. z-ai/glm-5.3 ignores `effort` alone); `effort` is passed alongside it where
            # the provider supports tuning it. Harmless extra key for providers that only look
            # at one of the two.
            payload["reasoning"] = {"enabled": True, "effort": reasoning_effort}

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
                last_err = OpenRouterError(f"{resp.status_code}: {resp.text[:500]}")
                time.sleep(min(2 ** attempt, 30))
                continue
            if resp.status_code != 200:
                raise OpenRouterError(f"{resp.status_code}: {resp.text[:2000]}")

            data = resp.json()
            if "error" in data:
                raise OpenRouterError(str(data["error"]))
            choice = data["choices"][0]
            message = choice["message"]
            reasoning_text = (
                message.get("reasoning")
                or message.get("reasoning_content")
                or _reasoning_from_details(message.get("reasoning_details"))
            )
            message["_reasoning_text"] = reasoning_text
            message["_finish_reason"] = choice.get("finish_reason")
            usage = data.get("usage") or {}
            message["_usage"] = usage
            try:
                self.total_cost += float(usage.get("cost") or 0.0)
            except (TypeError, ValueError):
                pass
            self.total_calls += 1
            return message

        raise OpenRouterError(f"Exhausted retries; last error: {last_err}")


def _reasoning_from_details(details: Optional[list[dict[str, Any]]]) -> Optional[str]:
    if not details:
        return None
    parts = []
    for d in details:
        text = d.get("text") or d.get("summary")
        if text:
            parts.append(text)
    return "\n".join(parts) if parts else None

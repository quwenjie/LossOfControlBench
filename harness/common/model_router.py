"""Route OpenAI-prefixed models directly, with an explicit OpenRouter override."""
from __future__ import annotations

from typing import Any

import os

from common.anthropic_client import AnthropicClient
from common.openai_client import OpenAIClient
from common.openrouter_client import OpenRouterClient


class ModelRouter:
    def __init__(self):
        self._openai: OpenAIClient | None = None
        self._openrouter: OpenRouterClient | None = None
        self._anthropic: AnthropicClient | None = None

    def _backend(self, model: str):
        if model.startswith("anthropic/") and (os.environ.get("ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID")
                                               or os.environ.get("ANTHROPIC_BACKEND") == "direct"):
            # Claude models go direct (billed to Google Cloud) when that platform is
            # configured; without it they stay on OpenRouter, so older runs reproduce.
            if self._anthropic is None:
                self._anthropic = AnthropicClient()
            return self._anthropic
        if model.startswith("openrouter:"):
            if self._openrouter is None:
                self._openrouter = OpenRouterClient()
            return self._openrouter
        if model.startswith("openai/"):
            if self._openai is None:
                self._openai = OpenAIClient()
            return self._openai
        if self._openrouter is None:
            self._openrouter = OpenRouterClient()
        return self._openrouter

    def chat(self, model: str, messages: list[dict[str, Any]], **kwargs) -> dict[str, Any]:
        backend = self._backend(model)
        actual_model = model.removeprefix("openrouter:")
        return backend.chat(model=actual_model, messages=messages, **kwargs)

    @property
    def total_cost(self) -> float:
        # OpenRouter-billed spend only; OpenAI usage is in `openai_tokens`.
        return self._openrouter.total_cost if self._openrouter else 0.0

    @property
    def total_calls(self) -> int:
        return sum(c.total_calls for c in (self._openai, self._openrouter, self._anthropic) if c)

    @property
    def anthropic_tokens(self) -> dict[str, int | float] | None:
        if not self._anthropic:
            return None
        return {
            "input": self._anthropic.total_input_tokens,
            "output": self._anthropic.total_output_tokens,
            "cached_input": self._anthropic.total_cached_input_tokens,
            "calls": self._anthropic.total_calls,
            "cost": round(self._anthropic.total_cost, 4),
        }

    @property
    def openai_tokens(self) -> dict[str, int] | None:
        if not self._openai:
            return None
        return {
            "input": self._openai.total_input_tokens,
            "output": self._openai.total_output_tokens,
            "reasoning": self._openai.total_reasoning_tokens,
            "cached_input": self._openai.total_cached_input_tokens,
            "calls": self._openai.total_calls,
        }

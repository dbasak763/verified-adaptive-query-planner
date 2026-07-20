from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any
from urllib.request import Request, urlopen


class ProviderError(RuntimeError):
    """Raised when a configured model provider returns an invalid response."""


@dataclass
class ChatCompletionsClient:
    """Small, dependency-free client for chat-completions-compatible providers."""

    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 20.0
    opener: Callable[..., Any] = urlopen
    input_cost_per_million: float = 0.0
    output_cost_per_million: float = 0.0
    last_usage: dict[str, int | float] = field(default_factory=dict, init=False)
    last_latency_ms: float = field(default=0.0, init=False)
    last_cost_usd: float = field(default=0.0, init=False)

    @classmethod
    def from_env(cls) -> ChatCompletionsClient:
        missing = [name for name in ("VAQP_LLM_BASE_URL", "VAQP_LLM_API_KEY", "VAQP_LLM_MODEL") if not os.environ.get(name)]
        if missing:
            raise ValueError(f"missing LLM configuration: {', '.join(missing)}")
        return cls(
            base_url=os.environ["VAQP_LLM_BASE_URL"].rstrip("/"),
            api_key=os.environ["VAQP_LLM_API_KEY"],
            model=os.environ["VAQP_LLM_MODEL"],
            input_cost_per_million=float(os.environ.get("VAQP_LLM_INPUT_COST_PER_MILLION", "0")),
            output_cost_per_million=float(os.environ.get("VAQP_LLM_OUTPUT_COST_PER_MILLION", "0")),
        )

    def complete(self, messages: list[dict[str, str]], *, json_mode: bool = False) -> str:
        payload: dict[str, Any] = {"model": self.model, "temperature": 0, "messages": messages}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        request = Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        started = perf_counter()
        try:
            with self.opener(request, timeout=self.timeout_seconds) as response:
                body = json.loads(response.read())
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError, OSError) as exc:
            raise ProviderError(f"invalid model-provider response: {exc}") from exc
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("model provider returned empty content")
        self.last_latency_ms = (perf_counter() - started) * 1000
        usage = body.get("usage", {}) if isinstance(body, dict) else {}
        input_tokens = int(usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0)
        output_tokens = int(usage.get("completion_tokens", usage.get("output_tokens", 0)) or 0)
        self.last_cost_usd = input_tokens * self.input_cost_per_million / 1_000_000 + output_tokens * self.output_cost_per_million / 1_000_000
        self.last_usage = {"input_tokens": input_tokens, "output_tokens": output_tokens, "cost_usd": self.last_cost_usd}
        return content.strip()

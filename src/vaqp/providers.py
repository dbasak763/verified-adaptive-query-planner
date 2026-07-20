from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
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

    @classmethod
    def from_env(cls) -> ChatCompletionsClient:
        missing = [name for name in ("VAQP_LLM_BASE_URL", "VAQP_LLM_API_KEY", "VAQP_LLM_MODEL") if not os.environ.get(name)]
        if missing:
            raise ValueError(f"missing LLM configuration: {', '.join(missing)}")
        return cls(
            base_url=os.environ["VAQP_LLM_BASE_URL"].rstrip("/"),
            api_key=os.environ["VAQP_LLM_API_KEY"],
            model=os.environ["VAQP_LLM_MODEL"],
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
        try:
            with self.opener(request, timeout=self.timeout_seconds) as response:
                body = json.loads(response.read())
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError, OSError) as exc:
            raise ProviderError(f"invalid model-provider response: {exc}") from exc
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("model provider returned empty content")
        return content.strip()

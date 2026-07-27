"""ModelProvider abstraction — see 设计框架.md §11.

Every concrete provider must expose the same OpenAI-compatible chat.completions +
tools surface, so the Agent Loop kernel (core/agent_loop.py) never needs to know which
provider it is talking to.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class ModelResponse:
    message: dict[str, Any]      # raw OpenAI-shaped message (role, content, tool_calls)
    finish_reason: str           # "stop" | "tool_calls" | "length"
    usage: dict[str, int]        # prompt_tokens / completion_tokens / (thinking_tokens if present)


class ModelProvider(ABC):
    @abstractmethod
    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 32768,
        **kwargs: Any,
    ) -> ModelResponse:
        """Single non-streaming chat call. Retries/rate-limiting live in core/, not here."""
        raise NotImplementedError

"""Intern-S2-Preview provider — the ONLY provider allowed in the final demo/evaluation run.

See 设计框架.md §11 and 资料.md §2 for the API contract (thinking_mode via extra_body,
tool_calls parsing caveats, CoT field location uncertainty — handled defensively in
core/agent_loop.py, not here).
"""
from __future__ import annotations

from typing import Any

from openai import AsyncOpenAI

from config.settings import InternS2Settings
from src.providers.base import ModelProvider, ModelResponse


class InternS2Provider(ModelProvider):
    def __init__(self, settings: InternS2Settings | None = None) -> None:
        self.settings = settings or InternS2Settings.from_env()
        self._client = AsyncOpenAI(api_key=self.settings.api_key, base_url=self.settings.base_url)

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 32768,
        **kwargs: Any,
    ) -> ModelResponse:
        # thinking_mode is not a standard OpenAI field -> must travel via extra_body
        # (资料.md §2.2). Defaults to True; a caller can still force it off via
        # kwargs={"extra_body": {"thinking_mode": False}}.
        extra_body = dict(kwargs.pop("extra_body", None) or {})
        extra_body.setdefault("thinking_mode", True)

        request: dict[str, Any] = {
            "model": self.settings.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "extra_body": extra_body,
            **kwargs,
        }
        if tools:
            request["tools"] = tools

        response = await self._client.chat.completions.create(**request)
        choice = response.choices[0]
        # .model_dump() keeps the raw shape (incl. any non-standard fields like
        # reasoning_content) instead of us guessing which attributes exist ahead of
        # the Phase 0 empirical check (see LESSONS.md for where CoT actually landed).
        message = choice.message.model_dump()
        usage = response.usage.model_dump() if response.usage is not None else {}
        return ModelResponse(message=message, finish_reason=choice.finish_reason, usage=usage)

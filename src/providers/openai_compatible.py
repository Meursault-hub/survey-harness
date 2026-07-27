"""Dev-time provider for any OpenAI-compatible endpoint. Never used in the final demo —
MODEL_PROVIDER must default back to intern_s2 (see .env, 设计框架.md §11)."""
from __future__ import annotations

import os
from typing import Any

from src.providers.base import ModelProvider, ModelResponse


class OpenAICompatibleProvider(ModelProvider):
    def __init__(self) -> None:
        self.api_key = os.environ.get("OPENAI_COMPATIBLE_API_KEY", "")
        self.base_url = os.environ.get("OPENAI_COMPATIBLE_BASE_URL", "")
        self.model = os.environ.get("OPENAI_COMPATIBLE_MODEL", "")

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 32768,
        **kwargs: Any,
    ) -> ModelResponse:
        raise NotImplementedError("Same shape as InternS2Provider, without thinking_mode.")

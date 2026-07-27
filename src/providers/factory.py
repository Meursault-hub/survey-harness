"""Selects the configured ModelProvider per MODEL_PROVIDER (设计框架.md §11). Every
agent module obtains its provider through get_default_provider() rather than
constructing InternS2Provider() directly, so MODEL_PROVIDER=openai_compatible (dev-time
only, see .env) can swap the whole pipeline's model backend without touching any agent
code — the whole point of the ModelProvider abstraction in the first place.
"""
from __future__ import annotations

from config.settings import HarnessSettings
from src.providers.base import ModelProvider
from src.providers.intern_s2 import InternS2Provider
from src.providers.openai_compatible import OpenAICompatibleProvider


def get_default_provider() -> ModelProvider:
    provider_name = HarnessSettings.from_env().model_provider
    if provider_name == "intern_s2":
        return InternS2Provider()
    if provider_name == "openai_compatible":
        return OpenAICompatibleProvider()
    raise ValueError(
        f"Unknown MODEL_PROVIDER={provider_name!r} in .env — expected 'intern_s2' (default, "
        "the only provider allowed in the final demo) or 'openai_compatible' (dev-time only)."
    )

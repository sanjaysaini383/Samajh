"""LLM provider factory."""
from __future__ import annotations

from ..config import Settings
from .base import LLMError, LLMProvider, LLMRefusal, UsageCounter


def make_provider(settings: Settings, *, model: str | None = None) -> LLMProvider:
    if settings.provider == "mock":
        from .mock_provider import MockProvider

        return MockProvider(model=model or "mock-model")
    if settings.provider == "gemini":
        from .gemini_provider import GeminiProvider

        return GeminiProvider(model=model or settings.model)
    from .anthropic_provider import AnthropicProvider

    return AnthropicProvider(model=model or settings.model)


__all__ = ["make_provider", "LLMProvider", "LLMError", "LLMRefusal", "UsageCounter"]

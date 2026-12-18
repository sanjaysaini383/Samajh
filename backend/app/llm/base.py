"""Provider-agnostic interface so the pipeline can run on Claude or on a deterministic mock."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator, Callable, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """Any failure to obtain a usable model response."""


class LLMRefusal(LLMError):
    """The model declined the request (stop_reason == 'refusal')."""


@dataclass
class UsageCounter:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0

    def add(self, *, input_tokens: int = 0, output_tokens: int = 0, cache_read_tokens: int = 0) -> None:
        self.calls += 1
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.cache_read_tokens += cache_read_tokens

    def merge(self, other: "UsageCounter") -> None:
        self.calls += other.calls
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_tokens += other.cache_read_tokens


class LLMProvider(ABC):
    name: str = "base"
    model: str = ""

    @abstractmethod
    async def structured(
        self,
        *,
        system: str,
        user: str,
        schema: type[T],
        effort: str = "medium",
        max_tokens: int = 16000,
        usage: UsageCounter | None = None,
    ) -> T:
        """One structured-output call. Returns a validated instance of `schema`."""

    @abstractmethod
    def stream_text(
        self,
        *,
        system: str,
        messages: list[dict],
        effort: str = "low",
        max_tokens: int = 4000,
        on_usage: Callable[[UsageCounter], None] | None = None,
    ) -> AsyncIterator[str]:
        """Yield text chunks of a plain-text answer."""

    @abstractmethod
    async def ocr_image(self, data: bytes, media_type: str, usage: UsageCounter | None = None) -> str:
        """Transcribe a photographed page."""

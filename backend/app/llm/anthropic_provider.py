"""Claude provider built on the official `anthropic` SDK.

Design notes
* Structured outputs use `client.messages.parse(..., output_format=PydanticModel)`, which validates
  the response against the schema server-side and client-side.
* Thinking is left at the model default (adaptive on Claude 5.5-family models); depth is controlled
  with `output_config.effort`.
* The stable system prompt carries a cache breakpoint; the per-call content goes in the user turn.
* `stop_reason == "refusal"` is surfaced as LLMRefusal so the pipeline can report it honestly.
"""
from __future__ import annotations

import base64
from typing import AsyncIterator, Callable

import anthropic

from ..prompts import OCR_PROMPT
from .base import LLMError, LLMProvider, LLMRefusal, T, UsageCounter


def _record(usage: UsageCounter | None, api_usage) -> None:
    if usage is None or api_usage is None:
        return
    usage.add(
        input_tokens=getattr(api_usage, "input_tokens", 0) or 0,
        output_tokens=getattr(api_usage, "output_tokens", 0) or 0,
        cache_read_tokens=getattr(api_usage, "cache_read_input_tokens", 0) or 0,
    )


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, model: str, timeout: float = 240.0, max_retries: int = 3) -> None:
        self.model = model
        # Credentials resolve from ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN, or an `ant auth login` profile.
        self.client = anthropic.AsyncAnthropic(timeout=timeout, max_retries=max_retries)

    @staticmethod
    def _system_block(system: str) -> list[dict]:
        return [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]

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
        try:
            response = await self.client.messages.parse(
                model=self.model,
                max_tokens=max_tokens,
                system=self._system_block(system),
                messages=[{"role": "user", "content": user}],
                output_format=schema,
                output_config={"effort": effort},
            )
        except anthropic.AuthenticationError as exc:
            raise LLMError("Anthropic authentication failed: set ANTHROPIC_API_KEY or run `ant auth login`") from exc
        except anthropic.RateLimitError as exc:
            raise LLMError("Anthropic rate limit hit after retries; try again in a minute") from exc
        except anthropic.APIStatusError as exc:
            raise LLMError(f"Anthropic API error {exc.status_code}: {exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError("Could not reach the Anthropic API (network)") from exc

        _record(usage, response.usage)
        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            category = getattr(details, "category", None) if details else None
            raise LLMRefusal(f"Model declined this content (category: {category or 'unspecified'})")
        if response.stop_reason == "max_tokens":
            raise LLMError("Response truncated at max_tokens; split the section and retry")
        parsed = response.parsed_output
        if parsed is None:
            raise LLMError("Model returned no parsable structured output")
        return parsed

    async def stream_text(
        self,
        *,
        system: str,
        messages: list[dict],
        effort: str = "low",
        max_tokens: int = 4000,
        on_usage: Callable[[UsageCounter], None] | None = None,
    ) -> AsyncIterator[str]:
        try:
            async with self.client.messages.stream(
                model=self.model,
                max_tokens=max_tokens,
                system=self._system_block(system),
                messages=messages,
                output_config={"effort": effort},
            ) as stream:
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
        except anthropic.AuthenticationError as exc:
            raise LLMError("Anthropic authentication failed: set ANTHROPIC_API_KEY or run `ant auth login`") from exc
        except anthropic.RateLimitError as exc:
            raise LLMError("Anthropic rate limit hit; try again in a minute") from exc
        except anthropic.APIStatusError as exc:
            raise LLMError(f"Anthropic API error {exc.status_code}: {exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError("Could not reach the Anthropic API (network)") from exc
        if on_usage is not None:
            counter = UsageCounter()
            _record(counter, final.usage)
            on_usage(counter)
        if final.stop_reason == "refusal":
            raise LLMRefusal("Model declined this question")

    async def ocr_image(self, data: bytes, media_type: str, usage: UsageCounter | None = None) -> str:
        encoded = base64.standard_b64encode(data).decode("utf-8")
        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=16000,
                output_config={"effort": "low"},
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": encoded}},
                            {"type": "text", "text": OCR_PROMPT},
                        ],
                    }
                ],
            )
        except anthropic.APIStatusError as exc:
            raise LLMError(f"Anthropic API error {exc.status_code}: {exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError("Could not reach the Anthropic API (network)") from exc
        _record(usage, response.usage)
        if response.stop_reason == "refusal":
            raise LLMRefusal("Model declined to transcribe this image")
        return "".join(block.text for block in response.content if block.type == "text").strip()

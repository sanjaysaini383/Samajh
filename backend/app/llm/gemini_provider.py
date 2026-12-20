"""Gemini provider built on the official `google-genai` SDK.

Design notes
* Structured outputs: the Pydantic schema's JSON Schema goes in `response_json_schema` with
  `response_mime_type="application/json"`, and the returned text is validated client-side with the
  same Pydantic schema, so the pipeline sees exactly the objects it sees from the other providers.
* Thinking depth follows the pipeline's effort through `thinking_level` (low / medium / high).
* A blocked prompt or a candidate stopped for safety is surfaced as LLMRefusal; a truncated answer
  as LLMError, so a failed section is reported rather than silently empty.
* Credentials: GEMINI_API_KEY (or GOOGLE_API_KEY) in the environment; the SDK reads it on its own.
  A key from Google AI Studio works on the free tier, within its per-project rate limits.
"""
from __future__ import annotations

from typing import AsyncIterator, Callable

from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from ..prompts import OCR_PROMPT
from .base import LLMError, LLMProvider, LLMRefusal, T, UsageCounter

# Finish reasons that mean the model (or the safety layer) declined, as opposed to failed.
BLOCKING_FINISH = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "IMAGE_SAFETY", "IMAGE_PROHIBITED_CONTENT"}
THINKING_LEVEL = {"low": "LOW", "medium": "MEDIUM", "high": "HIGH"}
RETRY_STATUS = [429, 500, 502, 503, 504]


def _record(usage: UsageCounter | None, meta) -> None:
    if usage is None or meta is None:
        return
    # Thinking tokens are billed as output on Gemini, so they count as output here too.
    usage.add(
        input_tokens=getattr(meta, "prompt_token_count", 0) or 0,
        output_tokens=(getattr(meta, "candidates_token_count", 0) or 0) + (getattr(meta, "thoughts_token_count", 0) or 0),
        cache_read_tokens=getattr(meta, "cached_content_token_count", 0) or 0,
    )


def _finish_reason(response) -> str:
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return ""
    reason = getattr(candidates[0], "finish_reason", None)
    name = getattr(reason, "name", None) or (str(reason) if reason else "")
    return name.upper()


def _text(response) -> str:
    """Concatenates the answer's text parts, leaving thought summaries out."""
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return ""
    content = getattr(candidates[0], "content", None)
    parts = getattr(content, "parts", None) or []
    return "".join(p.text for p in parts if getattr(p, "text", None) and not getattr(p, "thought", False))


def _check(response, what: str) -> None:
    feedback = getattr(response, "prompt_feedback", None)
    if feedback is not None and getattr(feedback, "block_reason", None):
        detail = getattr(feedback, "block_reason_message", None) or feedback.block_reason
        raise LLMRefusal(f"Model declined {what} (prompt blocked: {detail})")
    reason = _finish_reason(response)
    if reason in BLOCKING_FINISH:
        raise LLMRefusal(f"Model declined {what} (finish reason {reason})")
    if reason == "MAX_TOKENS":
        raise LLMError("Response truncated at max_output_tokens; split the section and retry")
    if not (getattr(response, "candidates", None) or []):
        raise LLMError("Model returned no candidates")


def _wrap(exc: Exception) -> LLMError:
    if isinstance(exc, errors.APIError):
        code = getattr(exc, "code", None)
        message = getattr(exc, "message", None) or str(exc)
        if code in (401, 403) or "api key not valid" in message.lower():  # Google answers a bad key with 400
            return LLMError("Gemini authentication failed: put a valid Google AI Studio key in backend/.env as GEMINI_API_KEY")
        if code == 429:
            return LLMError("Gemini rate limit hit after retries; on the free tier set SAMAJH_MAX_CONCURRENCY=1 and try again in a minute")
        if code == 404:
            return LLMError(f"Gemini model not found: {message}. Run `python scripts/gemini_models.py` to list the models your key can use")
        return LLMError(f"Gemini API error {code}: {message}")
    return LLMError(f"Could not reach the Gemini API: {exc}")


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, model: str, *, client=None, timeout: float = 240.0, max_retries: int = 6) -> None:
        self.model = model
        if client is None:
            options = types.HttpOptions(
                timeout=int(timeout * 1000),
                # The free tier allows 5 requests a minute per model, so the backoff must be able to wait out a full minute.
                retry_options=types.HttpRetryOptions(attempts=max_retries, initial_delay=3.0, max_delay=60.0, http_status_codes=RETRY_STATUS),
            )
            try:
                client = genai.Client(http_options=options)
            except Exception as exc:  # the SDK raises when no key is configured
                raise LLMError("Gemini needs GEMINI_API_KEY in backend/.env (a key from Google AI Studio)") from exc
        self.client = client

    def _config(self, system: str, effort: str, max_tokens: int, **extra) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            system_instruction=system or None,
            max_output_tokens=max_tokens,
            thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL.get(effort, "MEDIUM")),
            **extra,
        )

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
        config = self._config(system, effort, max_tokens, response_mime_type="application/json", response_json_schema=schema.model_json_schema())
        try:
            response = await self.client.aio.models.generate_content(model=self.model, contents=user, config=config)
        except Exception as exc:
            raise _wrap(exc) from exc
        _record(usage, getattr(response, "usage_metadata", None))
        _check(response, "this content")
        text = _text(response)
        if not text.strip():
            raise LLMError("Model returned no text for the structured output")
        try:
            return schema.model_validate_json(text)
        except ValidationError as exc:
            first = "; ".join(f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors()[:3])
            raise LLMError(f"Model output did not match the schema: {first}") from exc

    async def stream_text(
        self,
        *,
        system: str,
        messages: list[dict],
        effort: str = "low",
        max_tokens: int = 4000,
        on_usage: Callable[[UsageCounter], None] | None = None,
    ) -> AsyncIterator[str]:
        contents = [
            types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part(text=m["content"])])
            for m in messages
        ]
        config = self._config(system, effort, max_tokens)
        last = None
        try:
            stream = await self.client.aio.models.generate_content_stream(model=self.model, contents=contents, config=config)
            async for chunk in stream:
                last = chunk
                feedback = getattr(chunk, "prompt_feedback", None)
                if feedback is not None and getattr(feedback, "block_reason", None):
                    raise LLMRefusal("Model declined this question")
                text = _text(chunk)
                if text:
                    yield text
        except LLMError:
            raise
        except Exception as exc:
            raise _wrap(exc) from exc
        if last is None:
            raise LLMError("Model returned an empty stream")
        if on_usage is not None:
            counter = UsageCounter()
            _record(counter, getattr(last, "usage_metadata", None))
            on_usage(counter)
        if _finish_reason(last) in BLOCKING_FINISH:
            raise LLMRefusal("Model declined this question")

    async def ocr_image(self, data: bytes, media_type: str, usage: UsageCounter | None = None) -> str:
        contents = [types.Part.from_bytes(data=data, mime_type=media_type), OCR_PROMPT]
        config = self._config("", "low", 16000)
        try:
            response = await self.client.aio.models.generate_content(model=self.model, contents=contents, config=config)
        except Exception as exc:
            raise _wrap(exc) from exc
        _record(usage, getattr(response, "usage_metadata", None))
        _check(response, "to transcribe this image")
        return _text(response).strip()

"""The Gemini provider against a fake SDK client: no network, no key."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest
from google.genai import errors
from pydantic import BaseModel

from app.config import get_settings
from app.llm import LLMError, LLMRefusal, UsageCounter, make_provider
from app.llm.gemini_provider import GeminiProvider


class Out(BaseModel):
    answer: str
    n: int


def _usage(i=100, o=20, t=5, c=0):
    return NS(prompt_token_count=i, candidates_token_count=o, thoughts_token_count=t, cached_content_token_count=c)


def _response(text, finish="STOP", block=None, thought=None):
    parts = []
    if thought is not None:
        parts.append(NS(text=thought, thought=True))
    if text is not None:
        parts.append(NS(text=text, thought=False))
    feedback = NS(block_reason=block, block_reason_message=None) if block else None
    return NS(candidates=[NS(finish_reason=NS(name=finish), content=NS(parts=parts))], prompt_feedback=feedback, usage_metadata=_usage())


class FakeModels:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    async def generate_content(self, **kw):
        self.calls.append(kw)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    async def generate_content_stream(self, **kw):
        self.calls.append(kw)
        chunks = self.responses.pop(0)

        async def gen():
            for c in chunks:
                yield c

        return gen()


def _provider(responses):
    models = FakeModels(responses)
    return GeminiProvider("gemini-test", client=NS(aio=NS(models=models))), models


@pytest.mark.asyncio
async def test_structured_validates_json_and_records_usage():
    p, models = _provider([_response('{"answer": "yes", "n": 3}', thought="(thinking)")])
    usage = UsageCounter()
    out = await p.structured(system="sys", user="doc", schema=Out, effort="low", max_tokens=500, usage=usage)
    assert out == Out(answer="yes", n=3)
    assert (usage.calls, usage.input_tokens, usage.output_tokens, usage.cache_read_tokens) == (1, 100, 25, 0), "thinking tokens count as output"
    cfg = models.calls[0]["config"]
    assert cfg.response_mime_type == "application/json" and cfg.response_json_schema["properties"]["n"]["type"] == "integer"
    assert cfg.system_instruction == "sys" and cfg.max_output_tokens == 500
    assert str(cfg.thinking_config.thinking_level).endswith("LOW")
    assert models.calls[0]["contents"] == "doc"


@pytest.mark.asyncio
async def test_blocked_prompt_safety_stop_and_truncation_are_reported():
    p, _ = _provider([_response(None, block="PROHIBITED_CONTENT")])
    with pytest.raises(LLMRefusal):
        await p.structured(system="s", user="u", schema=Out)
    p, _ = _provider([_response("", finish="SAFETY")])
    with pytest.raises(LLMRefusal):
        await p.structured(system="s", user="u", schema=Out)
    p, _ = _provider([_response('{"answer": "cut', finish="MAX_TOKENS")])
    with pytest.raises(LLMError, match="truncated"):
        await p.structured(system="s", user="u", schema=Out)
    p, _ = _provider([_response('{"answer": "yes"}')])
    with pytest.raises(LLMError, match="did not match the schema"):
        await p.structured(system="s", user="u", schema=Out)


@pytest.mark.asyncio
async def test_api_errors_become_readable_llm_errors():
    p, _ = _provider([errors.ClientError(429, {"error": {"message": "quota exceeded", "status": "RESOURCE_EXHAUSTED"}})])
    with pytest.raises(LLMError, match="rate limit"):
        await p.structured(system="s", user="u", schema=Out)
    p, _ = _provider([errors.ClientError(403, {"error": {"message": "bad key", "status": "PERMISSION_DENIED"}})])
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        await p.structured(system="s", user="u", schema=Out)
    # What Google actually returns for a wrong key (seen on 20 Dec 2026): 400 INVALID_ARGUMENT.
    p, _ = _provider([errors.ClientError(400, {"error": {"message": "API key not valid. Please pass a valid API key.", "status": "INVALID_ARGUMENT"}})])
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        await p.structured(system="s", user="u", schema=Out)
    p, _ = _provider([errors.ClientError(404, {"error": {"message": "models/gemini-x is not found", "status": "NOT_FOUND"}})])
    with pytest.raises(LLMError, match="gemini_models.py"):
        await p.structured(system="s", user="u", schema=Out)


@pytest.mark.asyncio
async def test_stream_maps_roles_skips_thoughts_and_reports_usage():
    chunks = [_response(None, thought="hmm"), _response("Hel"), _response("lo [P2].")]
    p, models = _provider([chunks])
    seen = []
    got = []
    async for piece in p.stream_text(system="tutor", messages=[{"role": "user", "content": "q1"}, {"role": "assistant", "content": "a1"}, {"role": "user", "content": "q2"}], on_usage=seen.append):
        got.append(piece)
    assert "".join(got) == "Hello [P2]."
    assert [c.role for c in models.calls[0]["contents"]] == ["user", "model", "user"]
    assert models.calls[0]["contents"][1].parts[0].text == "a1"
    assert seen and seen[0].input_tokens == 100


@pytest.mark.asyncio
async def test_ocr_sends_the_image_inline():
    p, models = _provider([_response("  Page text  ")])
    text = await p.ocr_image(b"\x89PNG", "image/png", usage=UsageCounter())
    assert text == "Page text"
    part = models.calls[0]["contents"][0]
    assert part.inline_data.mime_type == "image/png" and part.inline_data.data == b"\x89PNG"


def test_settings_pick_gemini_from_the_key_and_keep_model_names_matching(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LLM_PROVIDER", "SAMAJH_MODEL", "SAMAJH_REVIEW_MODEL", "GOOGLE_API_KEY", "SAMAJH_MAX_CONCURRENCY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    s = get_settings()
    assert (s.provider, s.model, s.review_model) == ("gemini", "gemini-helium", "gemini-3.5-flash-lite")
    assert s.has_credentials
    assert s.max_concurrency == 1, "one call at a time: the Gemini free tier allows 5 requests a minute per model"
    monkeypatch.setenv("SAMAJH_MODEL", "claude-opus-5-5")  # a leftover from the Claude setup
    s = get_settings()
    assert s.model == "gemini-helium", "a Claude model name is not sent to Gemini"
    monkeypatch.setenv("SAMAJH_MODEL", "gemini-3.8-flash")
    assert get_settings().model == "gemini-3.8-flash"
    provider = make_provider(get_settings())
    assert isinstance(provider, GeminiProvider) and provider.model == "gemini-3.8-flash"
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("SAMAJH_MODEL", "gemini-3.8-flash")
    assert get_settings().model == "claude-opus-5-5", "and a Gemini name is not sent to Claude"
    assert get_settings().max_concurrency == 4

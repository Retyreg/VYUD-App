"""Native structured output per provider.

The content plan used to lean on three layers of insistence that the model
return JSON (system message, prompt template, and a fence-stripping parser).
Providers that support a JSON mode should be asked natively instead; the ones
that don't must keep working unchanged rather than be sent a parameter they
would reject.
"""

import pytest

from services import ai


@pytest.fixture
def captured(monkeypatch):
    """Capture the payload each provider would POST, without any network."""
    sent = {}

    async def _post(url, headers, payload, provider, timeout=60.0, max_retries=2):
        sent["url"] = url
        sent["payload"] = payload
        sent["provider"] = provider
        # Minimal shapes each provider parser expects.
        if provider == "google":
            return {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}
        if provider == "anthropic":
            # Real blocks always carry "type"; a stub without it made the call
            # look like a text-less response and silently fall back.
            return {"content": [{"type": "text", "text": "{}"}]}
        return {"choices": [{"message": {"content": "{}"}}]}

    monkeypatch.setattr(ai, "_post_with_recovery", _post)
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_AI_API_KEY",
                 "GROQ_API_KEY", "HUGGINGFACE_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.setattr(ai, name, "test-key")
    return sent


@pytest.mark.asyncio
@pytest.mark.parametrize("fn,model", [
    (ai._openai, "gpt-4o"),
    (ai._groq, "llama-3.3-70b-versatile"),
    (ai._openrouter, "openrouter/openai/gpt-4o"),
])
async def test_openai_compatible_providers_set_response_format(captured, fn, model):
    await fn("p", model, "s", None, True)
    assert captured["payload"]["response_format"] == {"type": "json_object"}


@pytest.mark.asyncio
@pytest.mark.parametrize("fn,model", [
    (ai._openai, "gpt-4o"),
    (ai._groq, "llama-3.3-70b-versatile"),
    (ai._openrouter, "openrouter/openai/gpt-4o"),
])
async def test_response_format_absent_by_default(captured, fn, model):
    await fn("p", model, "s", None)
    assert "response_format" not in captured["payload"]


@pytest.mark.asyncio
async def test_google_sets_response_mime_type(captured):
    await ai._google("p", "gemini-2.0-flash", "s", None, True)
    assert captured["payload"]["generationConfig"]["responseMimeType"] == "application/json"


@pytest.mark.asyncio
async def test_google_keeps_existing_generation_config(captured):
    await ai._google("p", "gemini-2.0-flash", "s", None, True)
    cfg = captured["payload"]["generationConfig"]
    assert cfg["maxOutputTokens"] == ai.MAX_OUTPUT_TOKENS and cfg["temperature"] == 0.7


@pytest.mark.asyncio
async def test_google_default_has_no_mime_type(captured):
    await ai._google("p", "gemini-2.0-flash", "s", None)
    assert "responseMimeType" not in captured["payload"]["generationConfig"]


@pytest.mark.asyncio
async def test_anthropic_is_not_sent_an_unsupported_param(captured):
    """Anthropic has no response_format; json_mode must not leak into its body."""
    await ai.generate_text("p", "claude-sonnet-5", "s", None, True)
    assert "response_format" not in captured["payload"]
    assert captured["provider"] == "anthropic"


@pytest.mark.asyncio
async def test_huggingface_is_not_sent_an_unsupported_param(captured):
    await ai.generate_text("p", "Qwen/Qwen2.5-72B-Instruct", "s", None, True)
    assert "response_format" not in captured["payload"]


@pytest.mark.asyncio
async def test_json_mode_survives_the_fallback_chain(captured, monkeypatch):
    """A provider that fails must not drop json_mode for the next one."""
    calls = []
    real_dispatch = ai._dispatch

    async def _dispatch(prompt, model, system, provider, user_keys=None, json_mode=False):
        calls.append((provider, json_mode))
        if provider == "anthropic":
            raise ai.ProviderError("boom", "anthropic", 429)
        return await real_dispatch(prompt, model, system, provider, user_keys, json_mode)

    monkeypatch.setattr(ai, "_dispatch", _dispatch)
    await ai.generate_text_with_meta("p", "claude-sonnet-5", "s", None, True)
    assert len(calls) > 1
    assert all(json_mode is True for _, json_mode in calls)

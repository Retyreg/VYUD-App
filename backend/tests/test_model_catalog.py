"""Model catalogue and the output ceiling.

The Claude IDs moved to the 5 family, which changed a silent default: omitting
`thinking` used to mean no thinking, and now means adaptive thinking — with
max_tokens capping thinking AND response text together. The old 1024 ceiling
would have truncated posts. These tests pin the two things that would break
quietly: the ceiling reaching every provider, and the fallback chain pointing
at models that actually exist.
"""

import pytest

from services import ai


def test_every_fallback_model_is_in_the_catalogue():
    """A typo in the chain degrades to 'no fallback' with no error anywhere."""
    unknown = [m for m in ai._FALLBACK_MODELS if m not in ai._PROVIDER_MAP]
    assert not unknown, f"fallback models missing from AVAILABLE_MODELS: {unknown}"


def test_fallback_chain_spans_distinct_providers():
    providers = [ai._PROVIDER_MAP[m] for m in ai._FALLBACK_MODELS]
    assert len(providers) == len(set(providers)), providers


def test_catalogue_ids_are_unique():
    ids = [m["id"] for m in ai.AVAILABLE_MODELS]
    assert len(ids) == len(set(ids))


def test_every_catalogue_entry_has_a_dispatchable_provider():
    """A provider with no branch in _dispatch raises at request time, not import."""
    dispatchable = {"openai", "anthropic", "google", "groq", "huggingface", "openrouter"}
    bad = [m["id"] for m in ai.AVAILABLE_MODELS if m["provider"] not in dispatchable]
    assert not bad, bad


def test_output_ceiling_left_room_for_thinking():
    """Claude 5 thinks by default and thinking counts against max_tokens."""
    assert ai.MAX_OUTPUT_TOKENS >= 4096


def test_output_ceiling_stays_under_the_smallest_provider_cap():
    """Groq's 8B and Gemma cap completions at 8192; exceeding it is a 400."""
    assert ai.MAX_OUTPUT_TOKENS <= 8192


@pytest.fixture
def captured(monkeypatch):
    sent = {}

    async def _post(url, headers, payload, provider, timeout=60.0, max_retries=2):
        sent["payload"] = payload
        if provider == "google":
            return {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}
        if provider == "anthropic":
            return {"content": [{"type": "text", "text": "ok"}]}
        return {"choices": [{"message": {"content": "ok"}}]}

    monkeypatch.setattr(ai, "_post_with_recovery", _post)
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_AI_API_KEY",
                 "GROQ_API_KEY", "HUGGINGFACE_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.setattr(ai, name, "test-key")
    return sent


@pytest.mark.asyncio
@pytest.mark.parametrize("model", [
    "gpt-4o",
    "claude-opus-5",
    "claude-sonnet-5",
    "llama-3.3-70b-versatile",
    "Qwen/Qwen2.5-72B-Instruct",
    "openrouter/openai/gpt-4o",
])
async def test_ceiling_reaches_every_provider(captured, model):
    """Six call sites carried a hardcoded 1024; none may be left behind."""
    await ai.generate_text("p", model, "s")
    assert captured["payload"]["max_tokens"] == ai.MAX_OUTPUT_TOKENS


@pytest.mark.asyncio
async def test_ceiling_reaches_google_under_its_own_key(captured):
    """Google spells it maxOutputTokens, nested in generationConfig."""
    await ai.generate_text("p", "gemini-2.0-flash", "s")
    assert captured["payload"]["generationConfig"]["maxOutputTokens"] == ai.MAX_OUTPUT_TOKENS


@pytest.mark.asyncio
async def test_ceiling_is_env_overridable(monkeypatch):
    """Operators need a lever without a redeploy if a provider cap bites."""
    monkeypatch.setenv("LLM_MAX_OUTPUT_TOKENS", "2048")
    import importlib
    reloaded = importlib.reload(ai)
    try:
        assert reloaded.MAX_OUTPUT_TOKENS == 2048
    finally:
        monkeypatch.delenv("LLM_MAX_OUTPUT_TOKENS")
        importlib.reload(ai)

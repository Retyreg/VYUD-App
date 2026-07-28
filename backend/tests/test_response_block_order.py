"""Answer extraction must not depend on the answer being the first block.

Reading content[0]["text"] worked only while every response led with text.
Claude 5 reasons by default, and adaptive thinking decides per request — so
the same model returns ["text"] for a trivial prompt and ["thinking", "text"]
for a substantive one. The shapes below were captured from live prod responses
on 2026-07-28, which is how the deploy smoke test caught it.
"""

import pytest

from services import ai


# Verbatim from prod: "Скажи ОК одним словом." — no thinking triggered.
TRIVIAL = [{"type": "text", "text": "ОК"}]

# Verbatim from prod: the 700-1200 char post prompt — thinking triggered,
# and it lands FIRST. `thinking` blocks carry no "text" key at all.
SUBSTANTIVE = [
    {"type": "thinking", "thinking": "", "signature": "abc123"},
    {"type": "text", "text": "Мы отказались от микросервисов.\n\nВот почему."},
]


def test_text_first_still_works():
    assert ai._first_text(TRIVIAL, "anthropic") == "ОК"


def test_thinking_block_ahead_of_text_is_skipped():
    """The exact shape that broke prod."""
    out = ai._first_text(SUBSTANTIVE, "anthropic")
    assert out.startswith("Мы отказались")


def test_several_leading_non_text_blocks_are_skipped():
    blocks = [
        {"type": "thinking", "thinking": "", "signature": "s"},
        {"type": "redacted_thinking", "data": "opaque"},
        {"type": "text", "text": "ответ"},
    ]
    assert ai._first_text(blocks, "anthropic") == "ответ"


def test_empty_text_block_is_not_accepted_as_the_answer():
    blocks = [{"type": "text", "text": ""}, {"type": "text", "text": "настоящий ответ"}]
    assert ai._first_text(blocks, "anthropic") == "настоящий ответ"


@pytest.mark.parametrize("blocks", [
    [],
    None,
    [{"type": "thinking", "thinking": "", "signature": "s"}],
])
def test_no_text_block_raises_a_recoverable_provider_error(blocks):
    """A thinking-only response must fall back, not crash with KeyError.

    KeyError is not caught by generate_text_with_meta, so the whole request
    500s instead of trying the next provider — that is what widened the blast
    radius beyond users who picked Claude.
    """
    with pytest.raises(ai.ProviderError):
        ai._first_text(blocks, "anthropic")


@pytest.fixture
def captured(monkeypatch):
    sent = {}

    async def _post(url, headers, payload, provider, timeout=60.0, max_retries=2):
        sent["provider"] = provider
        if provider == "google":
            return sent["google_response"]
        return {"content": SUBSTANTIVE}

    monkeypatch.setattr(ai, "_post_with_recovery", _post)
    monkeypatch.setattr(ai, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(ai, "GOOGLE_AI_API_KEY", "test-key")
    return sent


@pytest.mark.asyncio
async def test_anthropic_end_to_end_with_a_leading_thinking_block(captured):
    out = await ai._anthropic("p", "claude-opus-5", "s")
    assert out.startswith("Мы отказались")


@pytest.mark.asyncio
async def test_google_skips_a_leading_non_text_part(captured):
    """Gemini nests the same hazard one level deeper, under parts[]."""
    captured["google_response"] = {
        "candidates": [{"content": {"parts": [
            {"thought": True},
            {"text": "ответ Gemini"},
        ]}}]
    }
    assert await ai._google("p", "gemini-2.5-flash", "s") == "ответ Gemini"


@pytest.mark.asyncio
async def test_google_with_no_text_part_raises_provider_error(captured):
    captured["google_response"] = {"candidates": [{"content": {"parts": [{"thought": True}]}}]}
    with pytest.raises(ai.ProviderError):
        await ai._google("p", "gemini-2.5-flash", "s")

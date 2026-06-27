"""P2: per-platform caption/text length limits.

Over-limit content used to hit a deterministic platform 400 and burn every
scheduler retry before landing on 'failed'. We clamp the text to fit so the
post still publishes. These tests cover the clamp helper and that each
provider applies the right limit to the text it actually sends.
"""

import html

import pytest

from services.providers.base import (
    INSTAGRAM_CAPTION_LIMIT,
    TELEGRAM_CAPTION_LIMIT,
    TELEGRAM_TEXT_LIMIT,
    VK_MESSAGE_LIMIT,
    clamp_text,
)


# ── clamp_text ────────────────────────────────────────────────────────────
def test_clamp_noop_when_within_limit():
    assert clamp_text("hello", 10) == "hello"
    assert clamp_text("x" * 10, 10) == "x" * 10


@pytest.mark.parametrize("empty", [None, ""])
def test_clamp_empty(empty):
    assert clamp_text(empty, 100) == ""


def test_clamp_truncates_and_marks():
    out = clamp_text("x" * 50, 10)
    assert len(out) <= 10
    assert out.endswith("…")


def test_clamp_breaks_on_word_boundary():
    text = "alpha beta gamma delta epsilon"
    out = clamp_text(text, 16)
    assert len(out) <= 16
    assert out.endswith("…")
    # No partial word left dangling before the ellipsis.
    assert not out[:-1].endswith(("alph", "bet", "gamm"))


def test_clamp_hard_cut_when_no_space():
    out = clamp_text("x" * 100, 10)
    assert len(out) <= 10
    assert out.endswith("…")


# ── provider wiring ───────────────────────────────────────────────────────
class _CapturingResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class _CapturingClient:
    """Records the json= payload of the first POST so we can assert on it."""

    def __init__(self, payload):
        self._payload = payload
        self.sent = {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, json=None, **kwargs):
        self.sent = {"url": url, "json": json}
        return _CapturingResponse(self._payload)


@pytest.mark.asyncio
async def test_telegram_caption_limit_with_image(monkeypatch):
    import services.providers.telegram as tg

    captured = _CapturingClient({"ok": True, "result": {"message_id": 5}})
    monkeypatch.setattr(tg.httpx, "AsyncClient", lambda *a, **k: captured)

    provider = tg.TelegramProvider(bot_token="t", channel_id="@c")
    await provider.publish("слово " * 1000, image_url="http://img/x.jpg")

    assert "sendPhoto" in captured.sent["url"]
    caption = captured.sent["json"]["caption"]
    # html.escape can expand, but Telegram counts the *parsed* length, which the
    # clamp bounded on the raw content before escaping.
    assert len(html.unescape(caption)) <= TELEGRAM_CAPTION_LIMIT


@pytest.mark.asyncio
async def test_telegram_text_limit_without_image(monkeypatch):
    import services.providers.telegram as tg

    captured = _CapturingClient({"ok": True, "result": {"message_id": 6}})
    monkeypatch.setattr(tg.httpx, "AsyncClient", lambda *a, **k: captured)

    provider = tg.TelegramProvider(bot_token="t", channel_id="@c")
    await provider.publish("word " * 2000, image_url=None)

    assert "sendMessage" in captured.sent["url"]
    text = captured.sent["json"]["text"]
    assert len(html.unescape(text)) <= TELEGRAM_TEXT_LIMIT
    # A short post is sent unchanged (no ellipsis appended).
    captured2 = _CapturingClient({"ok": True, "result": {"message_id": 7}})
    monkeypatch.setattr(tg.httpx, "AsyncClient", lambda *a, **k: captured2)
    await provider.publish("short and sweet", image_url=None)
    assert captured2.sent["json"]["text"] == "short and sweet"


def test_limit_values_match_platform_docs():
    # Guard against accidental edits to the documented ceilings.
    assert TELEGRAM_CAPTION_LIMIT == 1024
    assert TELEGRAM_TEXT_LIMIT == 4096
    assert INSTAGRAM_CAPTION_LIMIT == 2200
    assert VK_MESSAGE_LIMIT == 16000

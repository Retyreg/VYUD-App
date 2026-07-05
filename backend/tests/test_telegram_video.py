"""TelegramProvider routes video URLs to sendVideo, images to sendPhoto.

No pytest-asyncio in this repo — async calls run via asyncio.run, matching
the other tests.
"""

import asyncio
import json

import httpx
import pytest

from services.providers.telegram import TelegramProvider, _is_video_url

_REAL_ASYNC_CLIENT = httpx.AsyncClient


def test_is_video_url():
    assert _is_video_url("https://x.co/storage/reels/output.mp4")
    assert _is_video_url("https://x.co/output.MP4?token=abc")
    assert _is_video_url("https://x.co/clip.webm")
    assert not _is_video_url("https://x.co/photo.jpg")
    assert not _is_video_url("https://x.co/page.mp4.html")


@pytest.mark.parametrize(
    "url,expected_method",
    [
        ("https://x.co/reel.mp4", "sendVideo"),
        ("https://x.co/pic.png", "sendPhoto"),
        (None, "sendMessage"),
    ],
)
def test_publish_picks_telegram_method(monkeypatch, url, expected_method):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 7}})

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr("services.providers.telegram.httpx.AsyncClient", factory)

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    result = asyncio.run(provider.publish("hello", image_url=url))

    assert result.platform_post_id == "7"
    assert calls[0][0].endswith(expected_method)
    if expected_method == "sendVideo":
        assert calls[0][1]["video"] == url


def test_publish_surfaces_telegram_error_description(monkeypatch):
    """A 4xx from Telegram must carry the description (e.g. 'chat_id is
    empty') into the exception, so posts.last_error is actionable."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400, json={"ok": False, "description": "Bad Request: chat_id is empty"}
        )

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr("services.providers.telegram.httpx.AsyncClient", factory)

    provider = TelegramProvider(bot_token="t", channel_id="")
    with pytest.raises(ValueError, match="chat_id is empty"):
        asyncio.run(provider.publish("hello", image_url="https://x.co/reel.mp4"))

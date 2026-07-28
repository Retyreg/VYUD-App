"""TelegramProvider sends post attachments as sendDocument follow-ups.

No pytest-asyncio in this repo — async calls run via asyncio.run, matching
the other tests.
"""

import asyncio
import json

import httpx
import pytest

from services.providers.base import PartialPublishError
from services.providers.telegram import TelegramProvider, _filename_from_url

_REAL_ASYNC_CLIENT = httpx.AsyncClient

_ATTACHMENT = {
    "url": "https://storage.test/post-media/2f1c-uuid.md",
    "filename": "llm-audit-prompt.md",
    "size": 4096,
}


def _mock_telegram(monkeypatch, handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr("services.providers.telegram.httpx.AsyncClient", factory)


def _recorder(calls, *, document_status=200):
    """Serve the attachment download plus the Telegram API, recording calls."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "storage.test":
            return httpx.Response(200, content=b"# prompt\n")
        calls.append(request)
        if request.url.path.endswith("sendDocument"):
            if document_status != 200:
                return httpx.Response(
                    document_status,
                    json={"ok": False, "description": "Bad Request: file is too big"},
                )
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 8}})
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 7}})

    return handler


def test_filename_from_url():
    assert _filename_from_url("https://x.co/media/prompt.md?token=1") == "prompt.md"
    assert _filename_from_url("https://x.co/") == "file"


@pytest.mark.parametrize(
    "image_url,expected_first",
    [(None, "sendMessage"), ("https://x.co/pic.png", "sendPhoto")],
)
def test_attachment_sent_after_main_message(monkeypatch, image_url, expected_first):
    """The post goes out unchanged, then the file follows as its own message."""
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    result = asyncio.run(provider.publish("hello", image_url, attachments=[_ATTACHMENT]))

    # The published post is still the main message, not the document.
    assert result.platform_post_id == "7"
    assert [c.url.path.rsplit("/", 1)[-1] for c in calls] == [expected_first, "sendDocument"]

    body = calls[1].content.decode("utf-8", "replace")
    # Multipart, with the *original* name — sending by URL would have made the
    # channel display the uuid storage key instead.
    assert 'filename="llm-audit-prompt.md"' in body
    assert "reply_to_message_id" in body and "7" in body


def test_no_attachments_leaves_publish_unchanged(monkeypatch):
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    result = asyncio.run(provider.publish("hello", None, attachments=None))

    assert result.platform_post_id == "7"
    assert len(calls) == 1
    assert calls[0].url.path.endswith("sendMessage")


def test_all_attachments_sent(monkeypatch):
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    asyncio.run(provider.publish("hi", None, attachments=[_ATTACHMENT, dict(_ATTACHMENT, filename="b.pdf")]))

    assert [c.url.path.rsplit("/", 1)[-1] for c in calls] == [
        "sendMessage",
        "sendDocument",
        "sendDocument",
    ]


def test_failed_attachment_is_partial_not_retryable(monkeypatch):
    """The main message is already in the channel — a normal exception would
    send this through the scheduler's retry path and post it a second time."""
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls, document_status=400))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    with pytest.raises(PartialPublishError) as excinfo:
        asyncio.run(provider.publish("hello", None, attachments=[_ATTACHMENT]))

    # The published message id survives, so the post stays linked instead of
    # being recorded as a failure that never reached the channel.
    assert excinfo.value.partial_result.platform_post_id == "7"
    assert "file is too big" in str(excinfo.value)


def test_unfetchable_attachment_is_partial(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "storage.test":
            return httpx.Response(404, content=b"not found")
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 7}})

    _mock_telegram(monkeypatch, handler)

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    with pytest.raises(PartialPublishError, match="Could not fetch attachment"):
        asyncio.run(provider.publish("hello", None, attachments=[_ATTACHMENT]))


def test_main_message_failure_stays_a_plain_error(monkeypatch):
    """Nothing was published yet, so this must remain retryable."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"ok": False, "description": "chat_id is empty"})

    _mock_telegram(monkeypatch, handler)

    provider = TelegramProvider(bot_token="t", channel_id="")
    with pytest.raises(ValueError, match="chat_id is empty"):
        asyncio.run(provider.publish("hello", None, attachments=[_ATTACHMENT]))


def test_json_body_still_used_for_the_main_message(monkeypatch):
    """Guard against the document work leaking into the text/photo path."""
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    asyncio.run(provider.publish("hi <b>", "https://x.co/pic.png", attachments=[_ATTACHMENT]))

    sent = json.loads(calls[0].content)
    assert sent["photo"] == "https://x.co/pic.png"
    assert sent["caption"] == "hi &lt;b&gt;"

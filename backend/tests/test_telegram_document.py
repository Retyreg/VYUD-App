"""TelegramProvider sends post attachments as sendDocument follow-ups.

send_attachments() is deliberately separate from publish(): the scheduler
persists 'published' + platform_post_id first, so a crash while uploading
files can never leave an already-live post looking unpublished (which is what
would later get it published a second time). See base.py and scheduler.py.

No pytest-asyncio in this repo — async calls run via asyncio.run, matching
the other tests.
"""

import asyncio

import httpx
import pytest

from services.providers.telegram import (
    TelegramProvider,
    _filename_from_url,
    _safe_filename,
    _MAX_ATTACHMENT_BYTES,
)

_REAL_ASYNC_CLIENT = httpx.AsyncClient

# conftest sets SUPABASE_URL=https://dummy.supabase.co. Attachment URLs are
# pinned to that bucket at both ends — see services/media_urls.py.
_STORAGE = "https://dummy.supabase.co/storage/v1/object/public/post-media"

_ATTACHMENT = {
    "url": f"{_STORAGE}/2f1c-uuid.md",
    "filename": "llm-audit-prompt.md",
    "size": 4096,
}


def _mock_telegram(monkeypatch, handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr("services.providers.telegram.httpx.AsyncClient", factory)


def _recorder(calls, *, document_status=200, body=b"# prompt\n"):
    """Serve the attachment download plus the Telegram API, recording calls."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "dummy.supabase.co":
            return httpx.Response(200, content=body)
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


def test_filename_helpers():
    assert _filename_from_url("https://x.co/media/prompt.md?token=1") == "prompt.md"
    assert _filename_from_url("https://x.co/") == "file"
    # Caller-supplied names reach a multipart Content-Disposition header.
    assert _safe_filename('bad"name\r\n.md') == "badname.md"
    assert _safe_filename("../../etc/passwd") == "....etcpasswd"
    assert len(_safe_filename("x" * 500)) == 150


def test_publish_does_not_send_attachments(monkeypatch):
    """publish() must stay a single call — the files are a separate step so
    the caller can record the post as published in between."""
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    result = asyncio.run(provider.publish("hello"))

    assert result.platform_post_id == "7"
    assert len(calls) == 1
    assert calls[0].url.path.endswith("sendMessage")


def test_attachment_uploaded_multipart_as_a_reply(monkeypatch):
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    asyncio.run(provider.send_attachments([_ATTACHMENT], reply_to="7"))

    assert len(calls) == 1 and calls[0].url.path.endswith("sendDocument")
    body = calls[0].content.decode("utf-8", "replace")
    # Multipart with the *original* name — sending by URL would have made the
    # channel display the uuid storage key instead.
    assert 'filename="llm-audit-prompt.md"' in body
    assert "reply_to_message_id" in body and "7" in body
    assert "# prompt" in body


def test_all_attachments_sent(monkeypatch):
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    asyncio.run(
        provider.send_attachments([_ATTACHMENT, dict(_ATTACHMENT, filename="b.pdf")], reply_to="7")
    )

    assert [c.url.path.rsplit("/", 1)[-1] for c in calls] == ["sendDocument", "sendDocument"]


def test_empty_attachments_is_a_noop(monkeypatch):
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    asyncio.run(provider.send_attachments([], reply_to="7"))
    asyncio.run(provider.send_attachments([{"filename": "no-url.md"}], reply_to="7"))

    assert calls == []


def test_telegram_rejection_is_surfaced(monkeypatch):
    calls: list[httpx.Request] = []
    _mock_telegram(monkeypatch, _recorder(calls, document_status=400))

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    with pytest.raises(ValueError) as excinfo:
        asyncio.run(provider.send_attachments([_ATTACHMENT], reply_to="7"))

    # The message names the file, since it lands verbatim in posts.last_error.
    assert "llm-audit-prompt.md" in str(excinfo.value)
    assert "file is too big" in str(excinfo.value)


def test_unfetchable_attachment_is_reported(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "dummy.supabase.co":
            return httpx.Response(404, content=b"not found")
        raise AssertionError("Telegram should not be called when the fetch fails")

    _mock_telegram(monkeypatch, handler)

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    with pytest.raises(ValueError, match="Could not fetch attachment"):
        asyncio.run(provider.send_attachments([_ATTACHMENT], reply_to="7"))


def test_oversized_attachment_rejected_before_upload(monkeypatch):
    """The cap has to bound what we allocate, not just what we send — so it
    trips on the streamed bytes even when Content-Length lies."""
    oversized = b"x" * (_MAX_ATTACHMENT_BYTES + 1024)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "dummy.supabase.co":
            return httpx.Response(200, content=oversized, headers={"content-length": "10"})
        raise AssertionError("Telegram should not be called for an oversized file")

    _mock_telegram(monkeypatch, handler)

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    with pytest.raises(ValueError, match="over the 20MB limit"):
        asyncio.run(provider.send_attachments([_ATTACHMENT], reply_to="7"))


def test_declared_oversize_rejected_without_reading_the_body(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "dummy.supabase.co":
            return httpx.Response(
                200, content=b"tiny", headers={"content-length": str(_MAX_ATTACHMENT_BYTES + 1)}
            )
        raise AssertionError("Telegram should not be called for an oversized file")

    _mock_telegram(monkeypatch, handler)

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    with pytest.raises(ValueError, match="over the 20MB limit"):
        asyncio.run(provider.send_attachments([_ATTACHMENT], reply_to="7"))


def test_default_provider_send_attachments_is_a_noop():
    """Every non-Telegram provider inherits a no-op, so the scheduler can call
    it without knowing which platform it holds."""
    from services.providers.vk import VKProvider

    provider = VKProvider(access_token="t", owner_id="-1")
    assert asyncio.run(provider.send_attachments([_ATTACHMENT], reply_to="7")) is None


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.test/x.md",
        f"{_STORAGE}/../../../../rest/v1/publisher_accounts",
        "http://169.254.169.254/latest/meta-data/",
    ],
)
def test_attachment_outside_our_storage_is_never_fetched(monkeypatch, url):
    """Defence in depth at the line the request leaves the process: a stored
    row could predate the router guard, and httpx normalises `..` away — so
    the URL actually requested must be re-checked here."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"nothing should be fetched, got {request.url}")

    _mock_telegram(monkeypatch, handler)

    provider = TelegramProvider(bot_token="t", channel_id="@c")
    with pytest.raises(ValueError, match="not in our media storage"):
        asyncio.run(provider.send_attachments([dict(_ATTACHMENT, url=url)], reply_to="7"))

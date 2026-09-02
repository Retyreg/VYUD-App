"""Ordering guard: a post's attachments must go out only after 'published'
is durable in the DB.

The other way round, a crash mid-upload leaves a post that is already in the
channel sitting in 'publishing' with no platform_post_id — which
reconcile_stuck_publishing then marks 'failed', a status a manual publish can
still claim, so the post goes out twice. Files are therefore sent after the
status write, and a failure there is reported against the post without
touching its published status.
"""

import pytest

from services import scheduler
from services.providers.base import PostResult


class _FakeProvider:
    def __init__(self, attachment_error=None):
        self._attachment_error = attachment_error
        self.events: list = []

    async def publish(self, content, image_url=None):
        self.events.append(("publish", None))
        return PostResult(platform_post_id="99", raw={})

    async def send_attachments(self, attachments, reply_to=None):
        self.events.append(("send_attachments", reply_to))
        if self._attachment_error:
            raise self._attachment_error


def _patch(monkeypatch, provider):
    calls = {"update_post": []}

    async def fake_claim_post(post_id):
        return True

    async def fake_update_post(post_id, data):
        provider.events.append(("update_post", data.get("status")))
        calls["update_post"].append(data)

    monkeypatch.setattr(scheduler, "_claim_post", fake_claim_post)
    monkeypatch.setattr(scheduler, "_update_post", fake_update_post)
    # get_provider принимает ещё и сам пост — платформе blog нужны title/slug
    # из blog_meta, которых в плоском content нет.
    monkeypatch.setattr(
        scheduler, "get_provider", lambda platform, account, post=None: provider
    )
    return calls


_POST = {
    "id": "post-1",
    "platform": "telegram",
    "content": "hi",
    "account_id": None,
    "retry_count": 0,
    "attachments": [{"url": "https://s/post-media/a.md", "filename": "a.md"}],
}


@pytest.mark.asyncio
async def test_published_is_persisted_before_attachments_are_sent(monkeypatch):
    provider = _FakeProvider()
    calls = _patch(monkeypatch, provider)

    await scheduler._publish_post(dict(_POST))

    assert provider.events == [
        ("publish", None),
        ("update_post", "published"),
        ("send_attachments", "99"),  # replies to the message we just recorded
    ]
    assert len(calls["update_post"]) == 1


@pytest.mark.asyncio
async def test_attachment_failure_leaves_the_post_published(monkeypatch):
    provider = _FakeProvider(attachment_error=ValueError("attachment 1/1 (a.md) failed: 413"))
    calls = _patch(monkeypatch, provider)

    await scheduler._publish_post(dict(_POST))

    assert calls["update_post"][0]["status"] == "published"
    # The follow-up write records the problem and nothing else — re-sending a
    # 'failed' status here would invite a duplicate publish of a live post.
    followup = calls["update_post"][1]
    assert set(followup) == {"last_error"}
    assert "a.md" in followup["last_error"]


@pytest.mark.asyncio
async def test_no_attachments_skips_the_call(monkeypatch):
    provider = _FakeProvider()
    _patch(monkeypatch, provider)

    await scheduler._publish_post(dict(_POST, attachments=None))

    assert [e[0] for e in provider.events] == ["publish", "update_post"]

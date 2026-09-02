"""A real publish attempt is a stronger health signal than the read-only
groups.getById/users.get-style checks in accounts.check-all — those can't see
a write silently denied while reads keep succeeding (VK error 214: the wall
looks fine, only wall.post is blocked). _publish_post must persist that
outcome onto the account's last_check_ok/last_check_error, not just the
post's own status.
"""

import pytest

from services import scheduler


class _FakeProvider:
    def __init__(self, result=None, error=None):
        self._result = result
        self._error = error

    async def publish(self, content, image_url=None):
        if self._error:
            raise self._error
        return self._result


def _patch_common(monkeypatch, provider):
    calls = {"update_account": [], "update_post": []}

    async def fake_claim_post(post_id):
        return True

    async def fake_fetch_account(account_id):
        return {"id": account_id, "platform": "vk"}

    async def fake_update_post(post_id, data):
        calls["update_post"].append((post_id, data))

    async def fake_update_account(account_id, data):
        calls["update_account"].append((account_id, data))
        return True

    monkeypatch.setattr(scheduler, "_claim_post", fake_claim_post)
    monkeypatch.setattr(scheduler, "_fetch_account", fake_fetch_account)
    monkeypatch.setattr(scheduler, "_update_post", fake_update_post)
    monkeypatch.setattr(scheduler, "_update_account", fake_update_account)
    # get_provider принимает ещё и сам пост — платформе blog нужны title/slug
    # из blog_meta, которых в плоском content нет.
    monkeypatch.setattr(
        scheduler, "get_provider", lambda platform, account, post=None: provider
    )
    return calls


@pytest.mark.asyncio
async def test_successful_publish_marks_account_healthy(monkeypatch):
    from services.providers.base import PostResult

    provider = _FakeProvider(result=PostResult(platform_post_id="123", raw={}))
    calls = _patch_common(monkeypatch, provider)

    await scheduler._publish_post({
        "id": "post-1", "platform": "vk", "content": "hi",
        "account_id": "acc-1", "retry_count": 0,
    })

    assert len(calls["update_account"]) == 1
    account_id, data = calls["update_account"][0]
    assert account_id == "acc-1"
    assert data["last_check_ok"] is True
    assert data["last_check_error"] is None


@pytest.mark.asyncio
async def test_failed_publish_marks_account_unhealthy_on_first_attempt(monkeypatch):
    provider = _FakeProvider(error=ValueError("VK API error at wall.post 214: Access to adding post denied: access to the wall is closed"))
    calls = _patch_common(monkeypatch, provider)

    await scheduler._publish_post({
        "id": "post-1", "platform": "vk", "content": "hi",
        "account_id": "acc-1", "retry_count": 0,
    })

    # Retries aren't exhausted yet (retry_count 0 -> 1 < MAX_RETRIES=3), so the
    # post itself goes to "retrying" — but the account must flip unhealthy
    # immediately, not only once retries run out days later.
    assert len(calls["update_account"]) == 1
    account_id, data = calls["update_account"][0]
    assert account_id == "acc-1"
    assert data["last_check_ok"] is False
    assert "214" in data["last_check_error"]

    post_id, post_data = calls["update_post"][0]
    assert post_data["status"] == "retrying"


@pytest.mark.asyncio
async def test_partial_publish_error_marks_account_unhealthy(monkeypatch):
    from services.providers import PartialPublishError
    from services.providers.base import PostResult

    partial = PostResult(platform_post_id="42", raw={})
    provider = _FakeProvider(error=PartialPublishError(partial, "thread broke midway"))
    calls = _patch_common(monkeypatch, provider)

    await scheduler._publish_post({
        "id": "post-1", "platform": "x", "content": "hi",
        "account_id": "acc-1", "retry_count": 0,
    })

    assert len(calls["update_account"]) == 1
    account_id, data = calls["update_account"][0]
    assert account_id == "acc-1"
    assert data["last_check_ok"] is False


@pytest.mark.asyncio
async def test_no_account_id_skips_health_update(monkeypatch):
    from services.providers.base import PostResult

    provider = _FakeProvider(result=PostResult(platform_post_id="123", raw={}))
    calls = _patch_common(monkeypatch, provider)

    await scheduler._publish_post({
        "id": "post-1", "platform": "vk", "content": "hi",
        "account_id": None, "retry_count": 0,
    })

    assert calls["update_account"] == []


@pytest.mark.asyncio
async def test_account_fetch_failure_does_not_mark_health(monkeypatch):
    """A Supabase read hiccup while fetching the account isn't a platform-level
    denial — it must not be written into last_check_ok/last_check_error as if
    the VK/LinkedIn/etc credential itself were bad."""
    provider = _FakeProvider(result=None)
    calls = _patch_common(monkeypatch, provider)

    async def fake_fetch_account_boom(account_id):
        raise TimeoutError("supabase read timeout")

    monkeypatch.setattr(scheduler, "_fetch_account", fake_fetch_account_boom)

    await scheduler._publish_post({
        "id": "post-1", "platform": "vk", "content": "hi",
        "account_id": "acc-1", "retry_count": 0,
    })

    assert calls["update_account"] == []
    post_id, post_data = calls["update_post"][0]
    assert post_data["status"] == "retrying"


@pytest.mark.asyncio
async def test_health_write_failure_does_not_break_post_status(monkeypatch):
    """_mark_account_health must be pure best-effort: even if _update_account
    itself raises, the post's own status transition must already have landed
    and _publish_post must not propagate the health-write error."""
    from services.providers.base import PostResult

    provider = _FakeProvider(result=PostResult(platform_post_id="123", raw={}))
    calls = _patch_common(monkeypatch, provider)

    async def fake_update_account_boom(account_id, data):
        raise RuntimeError("supabase PATCH exploded")

    monkeypatch.setattr(scheduler, "_update_account", fake_update_account_boom)

    await scheduler._publish_post({
        "id": "post-1", "platform": "vk", "content": "hi",
        "account_id": "acc-1", "retry_count": 0,
    })

    post_id, post_data = calls["update_post"][0]
    assert post_data["status"] == "published"

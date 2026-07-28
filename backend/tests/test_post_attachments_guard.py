"""Attachments are Telegram-only and are fetched by the provider at publish
time, so the API boundary rejects anything the publisher could not actually
send: a non-Telegram platform, a malformed item, or a flood of files. These
tests pin routers/posts.py's _require_valid_attachments in both create_post
(POST /) and update_post (PATCH /{id}).
"""

import json

import httpx
import pytest

_REAL_ASYNC_CLIENT = httpx.AsyncClient

FUTURE = "2099-01-01T00:00:00+00:00"
# conftest sets SUPABASE_URL=https://dummy.supabase.co; attachments are pinned
# to the bucket /api/media/upload-document writes into.
FILE = {
    "url": "https://dummy.supabase.co/storage/v1/object/public/post-media/2f1c.md",
    "filename": "llm-audit-prompt.md",
    "size": 10,
}


@pytest.fixture(autouse=True)
def _fake_user(monkeypatch):
    async def _uid(authorization=None):
        return "test-user"

    monkeypatch.setattr("routers.posts._get_user_id", _uid)


def _patch_posts(monkeypatch, handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr("routers.api_keys.SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setattr("routers.posts.httpx.AsyncClient", factory)


def _row(platform="telegram", attachments=None, **extra):
    base = {
        "id": "p1",
        "content": "hello",
        "platform": platform,
        "status": "scheduled",
        "scheduled_at": FUTURE,
        "user_id": "test-user",
        "account_id": None,
        "image_url": None,
        "attachments": attachments,
    }
    base.update(extra)
    return base


def _reject_all(request):
    raise AssertionError("Supabase should never be called — rejected before write")


# --------------------------------------------------------------------------- #
# POST / — create_post
# --------------------------------------------------------------------------- #

def test_create_telegram_post_with_attachment_persists_it(monkeypatch, client):
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(201, json=[_row(attachments=[FILE])])

    _patch_posts(monkeypatch, handler)
    resp = client.post(
        "/api/posts/",
        json={"content": "hi", "platform": "telegram", "attachments": [FILE]},
    )
    assert resp.status_code == 201
    assert seen["body"]["attachments"] == [FILE]


def test_create_attachment_on_non_telegram_400(monkeypatch, client):
    _patch_posts(monkeypatch, _reject_all)
    resp = client.post(
        "/api/posts/",
        json={"content": "hi", "platform": "linkedin", "attachments": [FILE]},
    )
    assert resp.status_code == 400
    assert "telegram" in resp.json()["detail"].lower()


@pytest.mark.parametrize(
    "bad",
    [
        ["https://x/y.md"],                              # not an object
        [{"filename": "a.md"}],                          # no url
        [{"url": "ftp://x/y.md"}],                       # not http(s)
        [{"url": "http://169.254.169.254/latest/meta-data/"}],  # SSRF probe
        [{"url": "https://dummy.supabase.co/storage/v1/object/public/other/x.md"}],  # wrong bucket
        # Starts with the right prefix, but httpx collapses the dot-segments
        # when it builds the request — so the URL validated is not the URL
        # fetched unless the check normalises first.
        [{"url": "https://dummy.supabase.co/storage/v1/object/public/post-media/../../../../rest/v1/publisher_accounts"}],
        [{"url": "https://evil.test@dummy.supabase.co/storage/v1/object/public/post-media/x.md"}],
    ],
)
def test_create_malformed_attachment_400(monkeypatch, client, bad):
    _patch_posts(monkeypatch, _reject_all)
    resp = client.post(
        "/api/posts/", json={"content": "hi", "platform": "telegram", "attachments": bad}
    )
    assert resp.status_code in (400, 422)


def test_create_too_many_attachments_400(monkeypatch, client):
    _patch_posts(monkeypatch, _reject_all)
    resp = client.post(
        "/api/posts/",
        json={"content": "hi", "platform": "telegram", "attachments": [FILE] * 6},
    )
    assert resp.status_code == 400


# --------------------------------------------------------------------------- #
# PATCH /{id} — update_post
# --------------------------------------------------------------------------- #

def test_patch_can_clear_attachments(monkeypatch, client):
    """An empty list is the removal signal — the backend drops None fields, so
    null could never reach Supabase (same convention as image_url = '')."""
    seen = {}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(attachments=[FILE])])
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=[_row(attachments=[])])

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"attachments": []})
    assert resp.status_code == 200
    assert seen["body"]["attachments"] == []


def test_patch_switching_platform_away_from_telegram_400(monkeypatch, client):
    """The merged state is what matters: the stored files become unsendable
    even though this edit never mentions them."""

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(attachments=[FILE])])
        raise AssertionError("Supabase PATCH should never be called")

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"platform": "vk"})
    assert resp.status_code == 400
    assert "telegram" in resp.json()["detail"].lower()

"""Instagram has no text-only post type — services/providers/instagram.py's
publish() already raises on a missing image_url, but only once the scheduler
claims the post, which previously meant ~65 minutes of pointless retries (3
attempts) before landing on a terminal "failed" status (see routers/posts.py
_require_instagram_image's docstring). These tests pin the API-boundary guard
that rejects a text-only Instagram post the moment it's scheduled, in both
create_post (POST /) and update_post (PATCH /{id}).
"""

import json

import httpx
import pytest

_REAL_ASYNC_CLIENT = httpx.AsyncClient

FUTURE = "2099-01-01T00:00:00+00:00"


@pytest.fixture(autouse=True)
def _fake_user(monkeypatch):
    async def _uid(authorization=None):
        return "test-user"

    monkeypatch.setattr("routers.posts._get_user_id", _uid)


def _factory(handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    return factory


def _patch_posts(monkeypatch, handler):
    monkeypatch.setattr("routers.api_keys.SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setattr("routers.posts.httpx.AsyncClient", _factory(handler))


def _row(status="scheduled", platform="instagram", image_url=None, **extra):
    base = {
        "id": "p1",
        "content": "hello",
        "platform": platform,
        "status": status,
        "scheduled_at": FUTURE,
        "user_id": "test-user",
        "account_id": None,
        "image_url": image_url,
    }
    base.update(extra)
    return base


# --------------------------------------------------------------------------- #
# POST / — create_post
# --------------------------------------------------------------------------- #

def test_create_instagram_scheduled_without_image_400(client, monkeypatch):
    def handler(request):
        raise AssertionError("Supabase should never be called — rejected before insert")

    _patch_posts(monkeypatch, handler)
    resp = client.post(
        "/api/posts/",
        json={"content": "hi", "platform": "instagram", "status": "scheduled"},
    )
    assert resp.status_code == 400
    assert "image" in resp.json()["detail"].lower()


def test_create_instagram_scheduled_with_image_ok(client, monkeypatch):
    def handler(request):
        return httpx.Response(201, json=[_row(image_url="https://cdn/x.png")])

    _patch_posts(monkeypatch, handler)
    resp = client.post(
        "/api/posts/",
        json={
            "content": "hi",
            "platform": "instagram",
            "status": "scheduled",
            "image_url": "https://cdn/x.png",
        },
    )
    assert resp.status_code == 201


def test_create_instagram_draft_without_image_ok(client, monkeypatch):
    # Drafts are exempt — work in progress, image may not exist yet.
    def handler(request):
        return httpx.Response(201, json=[_row(status="draft")])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/", json={"content": "hi", "platform": "instagram"})
    assert resp.status_code == 201


def test_create_non_instagram_scheduled_without_image_ok(client, monkeypatch):
    def handler(request):
        return httpx.Response(201, json=[_row(platform="telegram")])

    _patch_posts(monkeypatch, handler)
    resp = client.post(
        "/api/posts/",
        json={"content": "hi", "platform": "telegram", "status": "scheduled"},
    )
    assert resp.status_code == 201


# --------------------------------------------------------------------------- #
# PATCH /{id} — update_post
# --------------------------------------------------------------------------- #

def test_patch_instagram_draft_to_scheduled_without_image_400(client, monkeypatch):
    seen = {"patched": False}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="draft", image_url=None)])
        seen["patched"] = True
        return httpx.Response(200, json=[_row()])

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"status": "scheduled"})
    assert resp.status_code == 400
    assert seen["patched"] is False


def test_patch_attaching_image_to_scheduled_instagram_post_ok(client, monkeypatch):
    # A post that's already `scheduled` (created before this guard existed, or
    # via a still-editable path) can be brought into compliance by attaching
    # an image — exactly the vyud_generate_image(post_id=...) flow.
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="scheduled", image_url=None)])
        return httpx.Response(200, json=[_row(image_url="https://cdn/x.png")])

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"image_url": "https://cdn/x.png"})
    assert resp.status_code == 200


def test_patch_already_imaged_instagram_post_content_edit_ok(client, monkeypatch):
    # Editing unrelated fields on a post that already has an image must not
    # regress — the merged final image_url comes from the current row.
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="scheduled", image_url="https://cdn/x.png")])
        return httpx.Response(200, json=[_row(content="edited", image_url="https://cdn/x.png")])

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"content": "edited"})
    assert resp.status_code == 200


def test_patch_switching_platform_to_instagram_without_image_400(client, monkeypatch):
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="scheduled", platform="telegram", image_url=None)])
        raise AssertionError("should not reach Supabase PATCH")

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"platform": "instagram"})
    assert resp.status_code == 400

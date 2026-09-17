"""Tests for the calendar post-management additions on top of trunk:
edit/reschedule status guards (409/400), revert-to-draft (explicit null), and
race-safe delete.

The handlers build their own raw httpx.AsyncClient(), so we swap in a
MockTransport. Ownership is resolved via routers.posts._get_user_id (a
Supabase-auth call), not the get_current_user_id dependency the conftest client
overrides — so we stub it to the 'test-user' the rows use.
"""

import json

import httpx
import pytest

_REAL_ASYNC_CLIENT = httpx.AsyncClient

FUTURE = "2099-01-01T00:00:00+00:00"
PAST = "2000-01-01T00:00:00+00:00"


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
    # posts.py mutations go through api_keys._service_headers(), which needs a
    # non-None SUPABASE_SERVICE_KEY or httpx fails encoding the apikey header.
    monkeypatch.setattr("routers.api_keys.SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setattr("routers.posts.httpx.AsyncClient", _factory(handler))


def _row(status="scheduled", **extra):
    base = {
        "id": "p1",
        "content": "hello",
        "platform": "telegram",
        "status": status,
        "scheduled_at": FUTURE,
        "user_id": "test-user",
        "account_id": None,
    }
    base.update(extra)
    return base


# --------------------------------------------------------------------------- #
# PATCH /{id} — edit / reschedule guards
# --------------------------------------------------------------------------- #

def test_patch_409_when_not_editable(client, monkeypatch):
    seen = {"patched": False}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="published")])
        seen["patched"] = True
        return httpx.Response(200, json=[_row()])

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"content": "edited"})
    assert resp.status_code == 409
    assert seen["patched"] is False


def test_patch_400_on_past_schedule(client, monkeypatch):
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="scheduled")])
        return httpx.Response(200, json=[_row()])

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"scheduled_at": PAST})
    assert resp.status_code == 400


def test_patch_success(client, monkeypatch):
    captured = {}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="scheduled")])
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=[_row(content="edited")])

    _patch_posts(monkeypatch, handler)
    resp = client.patch("/api/posts/p1", json={"content": "edited", "scheduled_at": FUTURE})
    assert resp.status_code == 200
    assert resp.json()["content"] == "edited"
    assert captured["body"]["content"] == "edited"


# --------------------------------------------------------------------------- #
# POST /{id}/draft — revert (must explicitly null scheduled_at)
# --------------------------------------------------------------------------- #

def test_draft_nulls_scheduled_at(client, monkeypatch):
    captured = {}

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="scheduled")])
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=[_row(status="draft", scheduled_at=None)])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/p1/draft")
    assert resp.status_code == 200
    assert captured["body"]["status"] == "draft"
    assert captured["body"]["scheduled_at"] is None


def test_draft_409_when_not_editable(client, monkeypatch):
    def handler(request):
        return httpx.Response(200, json=[_row(status="published")])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/p1/draft")
    assert resp.status_code == 409


# --------------------------------------------------------------------------- #
# DELETE /{id} — status guard + race-safe conditional delete
# --------------------------------------------------------------------------- #

def test_delete_409_when_not_editable(client, monkeypatch):
    def handler(request):
        return httpx.Response(200, json=[_row(status="publishing")])

    _patch_posts(monkeypatch, handler)
    resp = client.request("DELETE", "/api/posts/p1")
    assert resp.status_code == 409


def test_delete_success(client, monkeypatch):
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="scheduled")])
        return httpx.Response(200, json=[_row(status="scheduled")])  # deleted row echoed back

    _patch_posts(monkeypatch, handler)
    resp = client.request("DELETE", "/api/posts/p1")
    assert resp.status_code == 204


def test_delete_409_on_publish_race(client, monkeypatch):
    """Guard read sees 'scheduled' but the conditional delete matches nothing
    (scheduler claimed it in between) -> 409, not a silent 204."""
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[_row(status="scheduled")])
        return httpx.Response(200, json=[])  # conditional delete removed 0 rows

    _patch_posts(monkeypatch, handler)
    resp = client.request("DELETE", "/api/posts/p1")
    assert resp.status_code == 409

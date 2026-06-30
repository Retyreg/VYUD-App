"""Tests for scheduled-post management: edit/reschedule guards, revert-to-draft,
and immediate publish (ownership + status race).

Like test_posts_credits, the handlers build their own raw httpx.AsyncClient(),
so we monkeypatch the AsyncClient in the relevant module with a MockTransport.
- routers.posts.httpx       — PATCH/DELETE/draft (the user-JWT passthrough)
- services.scheduler.httpx  — publish_post_now's claim + reads
"""

import json

import httpx

_REAL_ASYNC_CLIENT = httpx.AsyncClient

# A schedule far enough out that _require_future always accepts it.
FUTURE = "2099-01-01T00:00:00+00:00"
PAST = "2000-01-01T00:00:00+00:00"


def _factory(handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    return factory


def _patch_posts(monkeypatch, handler):
    monkeypatch.setattr("routers.posts.httpx.AsyncClient", _factory(handler))


def _patch_scheduler(monkeypatch, handler):
    # The scheduler reads SUPABASE_SERVICE_KEY (distinct from the conftest-set
    # SUPABASE_KEY); without it _service_headers builds an apikey of None.
    monkeypatch.setattr("services.scheduler.SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setattr("services.scheduler.httpx.AsyncClient", _factory(handler))


def _row(status="scheduled", **extra):
    base = {
        "id": "p1",
        "content": "hello",
        "platform": "telegram",
        "status": status,
        "scheduled_at": FUTURE,
        "user_id": "test-user",
        "account_id": "acc-1",
    }
    base.update(extra)
    return base


# --------------------------------------------------------------------------- #
# PATCH /{id} — edit / reschedule guards
# --------------------------------------------------------------------------- #

def test_patch_409_when_not_editable(client, monkeypatch):
    """A published post can't be edited — 409, and no PATCH is issued."""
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
    # The critical assertion: scheduled_at is sent as an explicit null, not dropped.
    assert captured["body"] == {"status": "draft", "scheduled_at": None}


def test_draft_409_when_not_editable(client, monkeypatch):
    def handler(request):
        return httpx.Response(200, json=[_row(status="published")])

    _patch_posts(monkeypatch, handler)
    resp = client.post("/api/posts/p1/draft")
    assert resp.status_code == 409


# --------------------------------------------------------------------------- #
# DELETE /{id} — status guard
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
        return httpx.Response(204)

    _patch_posts(monkeypatch, handler)
    resp = client.request("DELETE", "/api/posts/p1")
    assert resp.status_code == 204


# --------------------------------------------------------------------------- #
# POST /{id}/publish — ownership + status via the atomic claim
# --------------------------------------------------------------------------- #

def test_publish_404_when_missing(client, monkeypatch):
    """Claim matches nothing and the post doesn't exist -> 404."""
    def handler(request):
        if request.method == "PATCH":      # the claim
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=[])  # disambiguation read: not found

    _patch_scheduler(monkeypatch, handler)
    resp = client.post("/api/posts/p1/publish")
    assert resp.status_code == 404


def test_publish_404_when_not_owned(client, monkeypatch):
    def handler(request):
        if request.method == "PATCH":
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=[{"id": "p1", "user_id": "someone-else", "status": "scheduled"}])

    _patch_scheduler(monkeypatch, handler)
    resp = client.post("/api/posts/p1/publish")
    assert resp.status_code == 404


def test_publish_409_when_already_publishing(client, monkeypatch):
    def handler(request):
        if request.method == "PATCH":
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=[{"id": "p1", "user_id": "test-user", "status": "publishing"}])

    _patch_scheduler(monkeypatch, handler)
    resp = client.post("/api/posts/p1/publish")
    assert resp.status_code == 409


def test_publish_success(client, monkeypatch):
    """Claim wins; _do_publish is stubbed so no real platform call is made."""
    async def _noop(post):
        return None

    monkeypatch.setattr("services.scheduler._do_publish", _noop)

    def handler(request):
        if request.method == "PATCH":      # claim succeeds
            return httpx.Response(200, json=[_row(status="publishing", user_id="test-user")])
        # final read returns the published row
        return httpx.Response(200, json=[{"id": "p1", "status": "published", "platform": "telegram", "platform_post_id": "42"}])

    _patch_scheduler(monkeypatch, handler)
    resp = client.post("/api/posts/p1/publish")
    assert resp.status_code == 200
    assert resp.json()["status"] == "published"

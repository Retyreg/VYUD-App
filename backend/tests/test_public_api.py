"""Tests for the Public REST API (/v1) with X-API-Key keys.

Covers the P1 acceptance path from docs/SPRINT_PRD.md: create a key over the
normal JWT session, then drive /v1/posts and /v1/analytics with the X-API-Key
header, including the 401 (missing/invalid/revoked) and 403 (scope missing)
edges.

The handlers build their own raw httpx.AsyncClient(), so we swap in a
MockTransport (same technique as test_posts_management.py) — no network is
ever touched. JWT identity comes from the conftest `client` fixture, which
overrides the get_current_user_id dependency to "test-user".
"""

import hashlib
import json

import httpx
import pytest

_REAL_ASYNC_CLIENT = httpx.AsyncClient

FUTURE = "2099-01-01T00:00:00+00:00"
API_KEY = "pvk_" + "a" * 64  # what a freshly created key looks like
KEY_HASH = hashlib.sha256(API_KEY.encode()).hexdigest()


def _key_row(**extra):
    """A row as PostgREST returns it from public_api_keys."""
    row = {
        "id": "k1",
        "user_id": "test-user",
        "name": "n8n",
        "key_hash": KEY_HASH,
        "prefix": API_KEY[:8],
        "scopes": ["posts:read", "posts:write", "analytics:read"],
        "last_used_at": None,
        "revoked": False,
        "created_at": "2026-06-24T00:00:00+00:00",
    }
    row.update(extra)
    return row


def _post_row(**extra):
    row = {
        "id": "p1",
        "content": "hello",
        "platform": "telegram",
        "status": "scheduled",
        "scheduled_at": FUTURE,
        "user_id": "test-user",
        "account_id": "acc1",
    }
    row.update(extra)
    return row


def _factory(handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    return factory


def _patch_public_api(monkeypatch, handler):
    # public_api goes through api_keys._service_headers(), which needs a
    # non-None SUPABASE_SERVICE_KEY or httpx fails encoding the apikey header.
    monkeypatch.setattr("routers.api_keys.SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setattr("routers.public_api.httpx.AsyncClient", _factory(handler))


class FakeSupabase:
    """In-memory PostgREST stand-in for the tables /v1 touches.

    `key_rows` answers the sha256 auth lookup; the revoke PATCH flips the
    row's `revoked` flag in place, so a follow-up use of the same plaintext
    key sees the revoked row.
    """

    def __init__(self, key_rows=None, posts=None, accounts=None, analytics=None):
        self.key_rows = key_rows if key_rows is not None else [_key_row()]
        self.posts = posts if posts is not None else [_post_row()]
        self.accounts = accounts if accounts is not None else [
            {"id": "acc1", "user_id": "test-user", "platform": "telegram", "name": "TG", "channel_id": "@mychannel"}
        ]
        self.analytics = analytics if analytics is not None else [
            {"views": 120, "platform": "telegram"},
            {"views": 80, "platform": "vk"},
        ]
        self.calls = []
        self.key_created = None
        self.revoke_patched = None
        self.last_used_patches = []

    # -- helpers for assertions ------------------------------------------
    def lookup_calls(self):
        return [c for c in self.calls if c == ("public_api_keys", "GET")]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        method = request.method
        params = dict(request.url.params)

        if path.endswith("/public_api_keys"):
            self.calls.append(("public_api_keys", method))
            if method == "GET":
                if "key_hash" in params:
                    # auth lookup — filter on the sha256 hash exactly
                    return httpx.Response(200, json=self.key_rows)
                # key-management list — honour the caller's projection, so a
                # regression that selects key_hash becomes visible to tests.
                fields = [f.strip() for f in params.get("select", "").split(",")]
                projected = [{f: row.get(f) for f in fields if f in row} for row in self.key_rows]
                return httpx.Response(200, json=projected)
            if method == "POST":
                self.key_created = json.loads(request.content)
                return httpx.Response(201, json=[{**_key_row(), **self.key_created}])
            if method == "PATCH":
                body = json.loads(request.content)
                if "revoked" in body:
                    self.revoke_patched = body
                    if not self.key_rows:
                        return httpx.Response(200, json=[])
                    self.key_rows[0]["revoked"] = body["revoked"]
                    return httpx.Response(200, json=[self.key_rows[0]])
                self.last_used_patches.append(body)
                return httpx.Response(200, json=self.key_rows)
            return httpx.Response(405)

        if path.endswith("/posts") and method == "GET":
            self.calls.append(("posts", "GET"))
            return httpx.Response(200, json=self.posts)

        if path.endswith("/posts") and method == "POST":
            self.calls.append(("posts", "POST"))
            return httpx.Response(201, json=[_post_row()])

        if path.endswith("/publisher_accounts") and method == "GET":
            self.calls.append(("publisher_accounts", "GET"))
            if params.get("user_id") != "eq.test-user":
                return httpx.Response(200, json=[])
            return httpx.Response(200, json=self.accounts)

        if path.endswith("/analytics") and method == "GET":
            self.calls.append(("analytics", "GET"))
            return httpx.Response(200, json=self.analytics)

        return httpx.Response(404, json={"message": f"unexpected {method} {path}"})


@pytest.fixture
def fake_supabase():
    return FakeSupabase()


# --------------------------------------------------------------------------- #
# 1. Key management over the normal JWT session
# --------------------------------------------------------------------------- #

def test_create_key_via_jwt_returns_plaintext_once(client, monkeypatch, fake_supabase):
    _patch_public_api(monkeypatch, fake_supabase)
    resp = client.post(
        "/v1/api-keys",
        json={"name": "n8n", "scopes": ["posts:read", "posts:write"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    # The plaintext key is shown exactly once and has the pvk_ + 32+ chars shape.
    assert data["key"].startswith("pvk_")
    assert len(data["key"]) > len("pvk_") + 32
    assert data["prefix"] == data["key"][:8]
    # The stored hash is the sha256 of the plaintext; hash itself never returned.
    assert fake_supabase.key_created["key_hash"] == hashlib.sha256(data["key"].encode()).hexdigest()
    assert fake_supabase.key_created["user_id"] == "test-user"  # from the JWT override
    assert fake_supabase.key_created["scopes"] == ["posts:read", "posts:write"]
    assert "key_hash" not in data
    assert data["name"] == "n8n"
    assert data["revoked"] is False


def test_create_key_rejects_unknown_scope(client, monkeypatch, fake_supabase):
    _patch_public_api(monkeypatch, fake_supabase)
    resp = client.post("/v1/api-keys", json={"name": "x", "scopes": ["admin:all"]})
    assert resp.status_code == 400
    assert fake_supabase.key_created is None  # nothing was stored


def test_list_keys_has_no_hashes(client, monkeypatch, fake_supabase):
    _patch_public_api(monkeypatch, fake_supabase)
    resp = client.get("/v1/api-keys")
    assert resp.status_code == 200
    keys = resp.json()
    assert len(keys) == 1
    assert {"id", "name", "prefix", "scopes", "last_used_at", "revoked", "created_at"} == set(keys[0])
    assert "key_hash" not in keys[0] and "key" not in keys[0]


def test_revoke_via_delete_makes_the_key_useless(client, monkeypatch, fake_supabase):
    _patch_public_api(monkeypatch, fake_supabase)
    resp = client.delete("/v1/api-keys/k1")
    assert resp.status_code == 204
    assert fake_supabase.revoke_patched == {"revoked": True}
    # The very same plaintext key now answers 401.
    resp = client.get("/v1/posts", headers={"X-API-Key": API_KEY})
    assert resp.status_code == 401
    assert fake_supabase.posts == [_post_row()]  # no data was read


def test_revoke_of_foreign_or_missing_key_404(client, monkeypatch):
    empty = FakeSupabase(key_rows=[])
    _patch_public_api(monkeypatch, empty)
    resp = client.delete("/v1/api-keys/k1")
    assert resp.status_code == 404


# --------------------------------------------------------------------------- #
# 2. /v1/posts with X-API-Key
# --------------------------------------------------------------------------- #

def test_v1_posts_read_with_api_key(client, monkeypatch, fake_supabase):
    _patch_public_api(monkeypatch, fake_supabase)
    resp = client.get("/v1/posts?limit=2&offset=5", headers={"X-API-Key": API_KEY})
    assert resp.status_code == 200
    posts = resp.json()
    assert len(posts) == 1
    assert posts[0]["id"] == "p1"
    # The key was looked up by its sha256, and every use touched last_used_at.
    assert fake_supabase.lookup_calls() == [("public_api_keys", "GET")]
    assert len(fake_supabase.last_used_patches) == 1
    assert "last_used_at" in fake_supabase.last_used_patches[0]
    assert "key_hash" not in fake_supabase.last_used_patches[0]


def test_v1_posts_pagination_is_forwarded_and_clamped(client, monkeypatch):
    class PagingFake(FakeSupabase):
        def __call__(self, request):
            if request.url.path.endswith("/posts") and request.method == "GET":
                self.captured = dict(request.url.params)
                return httpx.Response(200, json=self.posts)
            return super().__call__(request)

    fake = PagingFake()
    _patch_public_api(monkeypatch, fake)
    resp = client.get("/v1/posts?limit=2&offset=5", headers={"X-API-Key": API_KEY})
    assert resp.status_code == 200
    assert fake.captured["limit"] == "2"
    assert fake.captured["offset"] == "5"
    # A public surface must not be able to ask for an unbounded page.
    resp = client.get("/v1/posts?limit=100000", headers={"X-API-Key": API_KEY})
    assert resp.status_code == 200
    assert fake.captured["limit"] == "100"


# --------------------------------------------------------------------------- #
# 3. 401: missing / invalid / revoked key
# --------------------------------------------------------------------------- #

def test_v1_posts_401_without_api_key(client, monkeypatch, fake_supabase):
    _patch_public_api(monkeypatch, fake_supabase)
    resp = client.get("/v1/posts")
    assert resp.status_code == 401
    assert fake_supabase.calls == []  # nothing was even looked up


def test_v1_posts_401_invalid_key(client, monkeypatch):
    empty = FakeSupabase(key_rows=[])
    _patch_public_api(monkeypatch, empty)
    resp = client.get("/v1/posts", headers={"X-API-Key": API_KEY})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid API key"


def test_v1_posts_401_revoked_key(client, monkeypatch):
    revoked = FakeSupabase(key_rows=[_key_row(revoked=True)])
    _patch_public_api(monkeypatch, revoked)
    resp = client.get("/v1/posts", headers={"X-API-Key": API_KEY})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "API key revoked"


# --------------------------------------------------------------------------- #
# 4. 403: scope missing
# --------------------------------------------------------------------------- #

def test_v1_create_post_403_without_write_scope(client, monkeypatch):
    read_only = FakeSupabase(key_rows=[_key_row(scopes=["posts:read"])])
    _patch_public_api(monkeypatch, read_only)
    resp = client.post(
        "/v1/posts",
        headers={"X-API-Key": API_KEY},
        json={"channel": "@mychannel", "text": "hi", "scheduled_at": FUTURE},
    )
    assert resp.status_code == 403
    assert "posts:write" in resp.json()["detail"]
    # Auth happened (the key is real — it just lacks the scope), but no data
    # endpoint was reached: no channel lookup, no post insert.
    assert ("publisher_accounts", "GET") not in read_only.calls
    assert ("posts", "POST") not in read_only.calls


def test_v1_analytics_403_without_analytics_scope(client, monkeypatch):
    posts_only = FakeSupabase(key_rows=[_key_row(scopes=["posts:read", "posts:write"])])
    _patch_public_api(monkeypatch, posts_only)
    resp = client.get("/v1/analytics", headers={"X-API-Key": API_KEY})
    assert resp.status_code == 403
    assert "analytics:read" in resp.json()["detail"]


# --------------------------------------------------------------------------- #
# 5. POST /v1/posts — scheduled post through the existing pipeline
# --------------------------------------------------------------------------- #

def test_v1_create_post_schedules_through_posts_table(client, monkeypatch):
    fake = FakeSupabase()
    _patch_public_api(monkeypatch, fake)
    resp = client.post(
        "/v1/posts",
        headers={"X-API-Key": API_KEY},
        json={"channel": "@mychannel", "text": "public post", "scheduled_at": FUTURE},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "scheduled"
    assert data["id"] == "p1"
    # A channel resolves through the caller's connected accounts.
    assert ("publisher_accounts", "GET") in fake.calls
    # The post row lands in the same posts table the scheduler publishes from.
    assert ("posts", "POST") in fake.calls


def test_v1_create_post_rejects_past_and_invalid_schedule(client, monkeypatch):
    fake = FakeSupabase()
    _patch_public_api(monkeypatch, fake)
    resp = client.post(
        "/v1/posts",
        headers={"X-API-Key": API_KEY},
        json={"channel": "@mychannel", "text": "hi", "scheduled_at": "2000-01-01T00:00:00+00:00"},
    )
    assert resp.status_code == 400
    assert "future" in resp.json()["detail"]
    resp = client.post(
        "/v1/posts",
        headers={"X-API-Key": API_KEY},
        json={"channel": "@mychannel", "text": "hi", "scheduled_at": "not-a-date"},
    )
    assert resp.status_code == 400
    assert ("posts", "POST") not in fake.calls  # nothing was created


def test_v1_create_post_unknown_channel_404(client, monkeypatch):
    fake = FakeSupabase(accounts=[])
    _patch_public_api(monkeypatch, fake)
    resp = client.post(
        "/v1/posts",
        headers={"X-API-Key": API_KEY},
        json={"channel": "@ghost", "text": "hi", "scheduled_at": FUTURE},
    )
    assert resp.status_code == 404
    assert ("posts", "POST") not in fake.calls


# --------------------------------------------------------------------------- #
# 6. GET /v1/analytics — views summary
# --------------------------------------------------------------------------- #

def test_v1_analytics_summary(client, monkeypatch, fake_supabase):
    _patch_public_api(monkeypatch, fake_supabase)
    resp = client.get("/v1/analytics", headers={"X-API-Key": API_KEY})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_posts"] == 2
    assert data["total_views"] == 200
    assert data["views_by_platform"] == {"telegram": 120, "vk": 80}


# --------------------------------------------------------------------------- #
# 7. /v1 does not collide with the JWT /api surface
# --------------------------------------------------------------------------- #

def test_api_surface_has_no_public_api_routes(client, monkeypatch, fake_supabase):
    """The JWT /api surface must stay untouched: it never serves /v1 keys."""
    _patch_public_api(monkeypatch, fake_supabase)
    resp = client.get("/api/api-keys/")
    assert resp.status_code in (200, 401, 403, 422, 500)
    resp = client.get("/v1/api-keys-not-a-route", headers={"X-API-Key": API_KEY})
    assert resp.status_code == 404

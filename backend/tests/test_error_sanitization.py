"""Regression tests for P1: raw Supabase / internal errors must never reach
API clients (only generic, client-safe messages do).

Covers both layers of the fix:
  * source layer — the per-route ``except`` blocks return a generic detail
    instead of ``e.response.text`` (Supabase/PostgREST body) or ``str(e)``;
  * backstop layer — ``register_exception_handlers`` turns any *unhandled*
    exception into a generic 500 with a logged traceback.
"""

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from errors import (
    INTERNAL_ERROR_DETAIL,
    UPSTREAM_ERROR_DETAIL,
    register_exception_handlers,
)

# A realistic PostgREST error body: it names the table and carries a PG code —
# exactly the schema detail that must not leak to a client.
LEAKY_PGRST_BODY = (
    '{"code":"42P01","message":"relation \\"public.posts\\" does not exist",'
    '"hint":"Perhaps you meant the table public.publisher_accounts"}'
)


class _FakeAsyncClient:
    """Stand-in for httpx.AsyncClient whose GET yields a failing PostgREST
    response, so the route's ``except httpx.HTTPStatusError`` branch fires."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, *args, **kwargs):
        return httpx.Response(
            status_code=400,
            text=LEAKY_PGRST_BODY,
            request=httpx.Request("GET", "http://supabase.local/rest/v1/posts"),
        )


def test_supabase_error_body_does_not_leak(monkeypatch):
    """GET /api/posts must return the generic upstream message, not the raw
    PostgREST body (no table names, PG codes, or hints)."""
    import routers.posts as posts

    async def _fake_user(_auth):
        return "test-user"

    monkeypatch.setattr(posts, "_get_user_id", _fake_user)
    monkeypatch.setattr(posts.httpx, "AsyncClient", lambda *a, **k: _FakeAsyncClient())

    from main import app

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/api/posts/", headers={"Authorization": "Bearer x"})

    # Status is preserved (upstream 400), but the body is sanitized.
    assert resp.status_code == 400
    body = resp.text
    assert resp.json()["detail"] == UPSTREAM_ERROR_DETAIL
    for leaked in ("posts", "42P01", "relation", "hint", "publisher_accounts"):
        assert leaked not in body, f"leaked {leaked!r} into response: {body}"


def test_backstop_handler_sanitizes_unhandled_exception():
    """An exception that escapes a route yields a generic 500 — never str(e)."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    async def boom():
        raise RuntimeError("secret connection string postgres://user:pw@host/db")

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/boom")

    assert resp.status_code == 500
    assert resp.json()["detail"] == INTERNAL_ERROR_DETAIL
    assert "postgres://" not in resp.text
    assert "secret" not in resp.text


def test_generic_messages_carry_no_format_placeholders():
    """Guard against re-introducing an f-string leak via the shared constants."""
    from errors import (
        IMAGE_CONTENT_POLICY_DETAIL,
        IMAGE_GENERATION_ERROR_DETAIL,
        IMAGE_PROVIDER_QUOTA_DETAIL,
    )

    for msg in (
        INTERNAL_ERROR_DETAIL,
        UPSTREAM_ERROR_DETAIL,
        IMAGE_GENERATION_ERROR_DETAIL,
        IMAGE_CONTENT_POLICY_DETAIL,
        IMAGE_PROVIDER_QUOTA_DETAIL,
    ):
        assert msg and "{" not in msg and "}" not in msg


# ─── Catch-all must NOT swallow domain HTTPExceptions ──────────────────────────
# Sanitization is only correct if the deliberate, client-facing errors still
# pass through untouched on the REAL app (register_exception_handlers is
# installed in main.py): a 404 with its domain message, and the 402 paywall
# whose detail is a structured dict the frontend renders as an upsell.


class _EmptyRowsClient:
    """Supabase stand-in: query succeeds but matches no rows → the route's own
    404 'Post not found' fires (not the backstop)."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, *args, **kwargs):
        return httpx.Response(
            status_code=200,
            json=[],
            request=httpx.Request("GET", "http://supabase.local/rest/v1/posts"),
        )


def test_domain_404_passes_through_catch_all(monkeypatch):
    import routers.posts as posts

    async def _fake_user(_auth):
        return "test-user"

    monkeypatch.setattr(posts, "_get_user_id", _fake_user)
    monkeypatch.setattr(posts.httpx, "AsyncClient", lambda *a, **k: _EmptyRowsClient())

    from main import app

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/api/posts/nonexistent-id", headers={"Authorization": "Bearer x"})

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Post not found"


def test_402_upsell_dict_payload_passes_through(client, credits, monkeypatch):
    """The 402 paywall detail is a dict (error/needed/packages) that the
    frontend renders — the catch-all must not flatten it into a string."""
    monkeypatch.setenv("MONETIZATION_ENABLED", "1")

    async def _uid(_auth):
        return "test-user"

    async def _keys(_auth):
        return {}

    monkeypatch.setattr("routers.ai.get_current_user_id", _uid)
    monkeypatch.setattr("routers.ai.get_user_keys_for_request", _keys)

    credits.balance = 0
    resp = client.post("/api/ai/generate-image", json={"prompt": "a cat"})

    assert resp.status_code == 402
    detail = resp.json()["detail"]
    assert isinstance(detail, dict)
    assert detail["error"] == "insufficient_credits"
    assert "packages" in detail


# ─── Token-bearing URLs must not reach the logs either ─────────────────────────
# str(e) for an httpx error embeds the request URL; the VK and TGStat URLs
# carry a live credential as a query param. The handlers log the exception
# CLASS NAME only.


def test_vk_getbyid_error_logs_class_name_only(monkeypatch, caplog):
    import asyncio

    import routers.accounts as accounts
    from fastapi import HTTPException

    leaky_url = (
        f"{accounts._VK_API}/groups.getById"
        "?group_id=my_group&access_token=SECRET-VK-TOKEN&v=5.199"
    )

    class _FailingClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def get(self, *args, **kwargs):
            # raise_for_status() on this raises HTTPStatusError whose str()
            # embeds the full URL — token included.
            return httpx.Response(
                status_code=500,
                text="server error",
                request=httpx.Request("GET", leaky_url),
            )

    monkeypatch.setattr(accounts.httpx, "AsyncClient", lambda *a, **k: _FailingClient())

    with caplog.at_level("ERROR"):
        with pytest.raises(HTTPException) as excinfo:
            asyncio.run(accounts._resolve_vk_owner_id("SECRET-VK-TOKEN", "my_group"))

    assert excinfo.value.status_code == 502
    assert excinfo.value.detail == UPSTREAM_ERROR_DETAIL
    assert "HTTPStatusError" in caplog.text
    assert "SECRET-VK-TOKEN" not in caplog.text
    assert "access_token" not in caplog.text


def test_tgstat_error_logs_class_name_only(monkeypatch, caplog):
    import routers.analytics as analytics

    async def _fake_user(_auth):
        return "test-user"

    monkeypatch.setattr(analytics, "_get_user_id", _fake_user)
    monkeypatch.setattr(analytics, "TGSTAT_API_KEY", "SECRET-TGSTAT-KEY")

    class _RaisingClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def get(self, *args, **kwargs):
            raise httpx.ConnectError(
                "All connection attempts failed for "
                "https://api.tgstat.ru/channels/stat?token=SECRET-TGSTAT-KEY"
            )

    monkeypatch.setattr(analytics.httpx, "AsyncClient", lambda *a, **k: _RaisingClient())

    from main import app

    client = TestClient(app, raise_server_exceptions=False)
    with caplog.at_level("ERROR"):
        resp = client.get(
            "/api/analytics/tgstat/mychannel", headers={"Authorization": "Bearer x"}
        )

    assert resp.status_code == 500
    assert resp.json()["detail"] == INTERNAL_ERROR_DETAIL
    assert "ConnectError" in caplog.text
    assert "SECRET-TGSTAT-KEY" not in caplog.text

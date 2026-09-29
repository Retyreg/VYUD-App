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
    for msg in (INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL):
        assert msg and "{" not in msg and "}" not in msg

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


# ─── Passthrough: the backstop must not swallow controlled HTTPExceptions ─────


def test_controlled_401_passes_backstop_on_real_app():
    """A domain HTTPException raised inside a route reaches the client intact
    through the real `main.app` (with the backstop installed) — proves the
    catch-all only fires for genuinely unhandled exceptions."""
    from main import app

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/api/posts/")  # no Authorization header

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Missing Authorization header"


def test_402_upsell_dict_payload_passes_backstop(monkeypatch):
    """The billing paywall raises HTTPException(402) with a dict detail (the
    packages payload). The backstop must not flatten or genericize it."""
    import routers.ai as ai_router

    upsell = {"error": "insufficient_credits", "packages": [{"id": "p1", "credits": 100}]}

    async def _fake_keys(_auth):
        return {}

    async def _fake_charge(*args, **kwargs):
        from fastapi import HTTPException

        raise HTTPException(status_code=402, detail=upsell)

    monkeypatch.setattr(ai_router, "get_user_keys_for_request", _fake_keys)
    monkeypatch.setattr(ai_router, "_charge_or_402", _fake_charge)

    from main import app

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.post(
        "/api/ai/generate-image",
        json={"prompt": "a cat", "platform": "telegram"},
        headers={"Authorization": "Bearer x"},
    )

    assert resp.status_code == 402
    assert resp.json()["detail"] == upsell


# ─── Token-bearing URLs must not reach the log (VK / TGStat handlers) ─────────


def test_vk_resolve_logs_class_name_only(monkeypatch, caplog):
    """str(e) of an httpx error embeds the request URL, which carries the VK
    access_token query param — the handler must log the class name only and
    return the generic upstream message."""
    import asyncio
    import logging

    import routers.accounts as accounts
    from fastapi import HTTPException

    token = "vk1.a.SECRET_TOKEN_VALUE"

    class _Boom:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def get(self, *args, **kwargs):
            raise httpx.ConnectError(
                f"boom for url https://api.vk.com/method/groups.getById?access_token={token}"
            )

    monkeypatch.setattr(accounts.httpx, "AsyncClient", lambda *a, **k: _Boom())

    with caplog.at_level(logging.ERROR, logger="routers.accounts"):
        with pytest.raises(HTTPException) as ei:
            asyncio.run(accounts._resolve_vk_owner_id(token, "my_group"))

    assert ei.value.status_code == 502
    assert ei.value.detail == UPSTREAM_ERROR_DETAIL
    assert token not in caplog.text
    assert "access_token" not in caplog.text
    assert "ConnectError" in caplog.text  # the class name IS logged


def test_tgstat_error_logs_no_token(monkeypatch, caplog):
    """Same trap as VK: the TGStat request URL carries the token as a query
    param, so the generic-except branch logs the class name only."""
    import logging

    import routers.analytics as analytics

    token = "tgstat-SECRET-KEY"

    async def _fake_user(_auth):
        return "test-user"

    class _Boom:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def get(self, *args, **kwargs):
            raise RuntimeError(
                f"boom for url https://api.tgstat.ru/channels/stat?token={token}&channelId=x"
            )

    monkeypatch.setattr(analytics, "_get_user_id", _fake_user)
    monkeypatch.setattr(analytics, "TGSTAT_API_KEY", token)
    monkeypatch.setattr(analytics.httpx, "AsyncClient", lambda *a, **k: _Boom())

    from main import app

    with caplog.at_level(logging.ERROR, logger="routers.analytics"):
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get(
            "/api/analytics/tgstat/somechannel", headers={"Authorization": "Bearer x"}
        )

    assert resp.status_code == 500
    assert resp.json()["detail"] == INTERNAL_ERROR_DETAIL
    assert token not in resp.text
    assert token not in caplog.text
    assert "RuntimeError" in caplog.text  # the class name IS logged


def test_domain_404_passes_backstop_on_real_app(monkeypatch):
    """A domain 404 ('Post not found') raised inside a route reaches the
    client intact through the real `main.app` with the backstop installed."""
    import routers.posts as posts

    async def _fake_user(_auth):
        return "test-user"

    class _EmptyRows:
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

    monkeypatch.setattr(posts, "_get_user_id", _fake_user)
    monkeypatch.setattr(posts.httpx, "AsyncClient", lambda *a, **k: _EmptyRows())

    from main import app

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/api/posts/nonexistent-id", headers={"Authorization": "Bearer x"})

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Post not found"


def test_generate_image_upstream_failure_end_to_end(client, credits, monkeypatch):
    """The full leak sink on the real app: a leaky OpenRouter 500 must come
    out of POST /api/ai/generate-image as a 400 with the curated generic
    detail — and the up-front credit charge must be refunded."""
    import services.ai as ai_service
    from payments.credits_config import CREDIT_COSTS

    monkeypatch.setenv("MONETIZATION_ENABLED", "1")

    async def _uid(_auth):
        return "test-user"

    async def _keys(_auth):
        return {}

    monkeypatch.setattr("routers.ai.get_current_user_id", _uid)
    monkeypatch.setattr("routers.ai.get_user_keys_for_request", _keys)
    monkeypatch.setattr(ai_service, "OPENROUTER_API_KEY", "sk-or-test")

    class _LeakyOpenRouter:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, *args, **kwargs):
            return httpx.Response(
                status_code=500,
                json={"error": {"message": "key sk-or-v1-abc123 rejected at https://openrouter.ai"}},
                request=httpx.Request("POST", "https://openrouter.ai/api/v1/images"),
            )

    monkeypatch.setattr(ai_service.httpx, "AsyncClient", lambda *a, **k: _LeakyOpenRouter())

    cost = CREDIT_COSTS["image"]
    credits.balance = cost
    resp = client.post("/api/ai/generate-image", json={"prompt": "a cat"})

    assert resp.status_code == 400
    assert resp.json()["detail"] == ai_service._image_error_message(500, "")
    assert "sk-or-v1" not in resp.text
    assert "openrouter.ai" not in resp.text
    # Charged up front, refunded on failure.
    assert ("consume", "test-user", cost, "image") in credits.calls
    assert ("add", "test-user", cost, "refund:image") in credits.calls
    assert credits.balance == cost

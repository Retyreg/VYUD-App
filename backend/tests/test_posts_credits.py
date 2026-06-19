"""Credit-gating tests for POST /api/posts/.

Drafts are FREE; schedule/publish charge. The handler builds its own raw
httpx.AsyncClient(), so we monkeypatch routers.posts.httpx.AsyncClient with a
MockTransport-backed client. The mock returns the created-post dict (201) on
success, or a 500 to force the inner block to raise for the refund test.
"""

import httpx

from payments.credits_config import CREDIT_COSTS

URL = "/api/posts/"

CREATED_POST = {
    "id": "post-1",
    "content": "hello",
    "platform": "telegram",
    "status": "scheduled",
}


# Capture the real class up front so the factory doesn't recurse into the
# patched name (routers.posts.httpx is the same module object as this one).
_REAL_ASYNC_CLIENT = httpx.AsyncClient


def _make_client_factory(handler):
    """Return a drop-in for httpx.AsyncClient that uses a MockTransport.

    The handler calls `httpx.AsyncClient(**kwargs)` as an async context
    manager, so we inject the transport while preserving the call signature.
    """
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    return factory


def _ok_handler(request: httpx.Request) -> httpx.Response:
    # PostgREST returns a list with return=representation.
    return httpx.Response(201, json=[CREATED_POST])


def _fail_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(500, json={"message": "db error"})


def _patch_httpx(monkeypatch, handler):
    monkeypatch.setattr(
        "routers.posts.httpx.AsyncClient", _make_client_factory(handler)
    )


def test_draft_is_free(client, credits, monkeypatch):
    """Default/draft status: no consume call, success 201, balance unchanged."""
    credits.balance = 0  # zero balance, but a draft must still succeed
    _patch_httpx(monkeypatch, _ok_handler)

    resp = client.post(URL, json={"content": "hello", "platform": "telegram"})
    assert resp.status_code == 201
    assert resp.json() == CREATED_POST
    assert credits.consume_calls() == []  # never charged
    assert credits.balance == 0


def test_scheduled_402_on_zero_balance(client, credits, monkeypatch):
    credits.balance = 0
    _patch_httpx(monkeypatch, _ok_handler)

    resp = client.post(
        URL, json={"content": "hi", "platform": "telegram", "status": "scheduled"}
    )
    assert resp.status_code == 402
    detail = resp.json()["detail"]
    assert detail["error"] == "insufficient_credits"
    assert "packages" in detail


def test_scheduled_success_decrements(client, credits, monkeypatch):
    cost = CREDIT_COSTS["schedule"]
    credits.balance = 5
    _patch_httpx(monkeypatch, _ok_handler)

    resp = client.post(
        URL, json={"content": "hi", "platform": "telegram", "status": "scheduled"}
    )
    assert resp.status_code == 201
    assert resp.json() == CREATED_POST
    assert credits.balance == 5 - cost
    assert ("consume", "test-user", cost, "schedule") in credits.calls


def test_published_success_decrements(client, credits, monkeypatch):
    cost = CREDIT_COSTS["publish"]
    credits.balance = 5
    _patch_httpx(monkeypatch, _ok_handler)

    resp = client.post(
        URL, json={"content": "hi", "platform": "telegram", "status": "published"}
    )
    assert resp.status_code == 201
    assert credits.balance == 5 - cost
    assert ("consume", "test-user", cost, "publish") in credits.calls


def test_refund_on_handler_error(client, credits, monkeypatch):
    """Empirical proof: inner httpx fails -> credit refunded, balance restored."""
    cost = CREDIT_COSTS["schedule"]
    credits.balance = 5
    _patch_httpx(monkeypatch, _fail_handler)

    resp = client.post(
        URL, json={"content": "hi", "platform": "telegram", "status": "scheduled"}
    )
    assert resp.status_code >= 400
    assert ("consume", "test-user", cost, "schedule") in credits.calls
    assert ("add", "test-user", cost, "refund:schedule") in credits.calls
    assert credits.balance == 5  # fully restored

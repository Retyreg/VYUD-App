"""Tests for the MONETIZATION_ENABLED feature flag.

The flag is read at call time by payments.credits_config.monetization_enabled(),
so monkeypatch.setenv flips behavior per-test without reimporting anything.

  * ON  (default / "1"/"true"/"yes"): credits are consumed; zero balance -> 402.
  * OFF (anything else): every gated endpoint runs FREE — no consume, no 402,
    even at zero balance. Reading packages still works regardless.

Covers all three gating styles:
  * require_credits() dependency        -> POST /api/ai/generate-post
  * direct consume (per action)         -> POST /api/posts/ (schedule/publish)
  * direct consume (per day)            -> POST /api/ai/content-plan
"""

import json

import httpx
import pytest

from payments.credits_config import CREDIT_COSTS, monetization_enabled

# --- posts httpx mock (mirrors test_posts_credits.py) -----------------------

_REAL_ASYNC_CLIENT = httpx.AsyncClient
CREATED_POST = {"id": "p1", "content": "hi", "platform": "telegram", "status": "scheduled"}


def _patch_posts_httpx(monkeypatch):
    def _ok(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json=[CREATED_POST])

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(_ok)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr("routers.posts.httpx.AsyncClient", factory)


# --- unit: parsing ----------------------------------------------------------


def test_default_is_enabled(monkeypatch):
    monkeypatch.delenv("MONETIZATION_ENABLED", raising=False)
    assert monetization_enabled() is True


@pytest.mark.parametrize("val", ["1", "true", "TRUE", "Yes", " yes "])
def test_truthy_values_enable(monkeypatch, val):
    monkeypatch.setenv("MONETIZATION_ENABLED", val)
    assert monetization_enabled() is True


@pytest.mark.parametrize("val", ["0", "false", "no", "off", ""])
def test_other_values_disable(monkeypatch, val):
    monkeypatch.setenv("MONETIZATION_ENABLED", val)
    assert monetization_enabled() is False


# --- ON: charges and 402 at zero (explicit flag) ----------------------------


def test_on_generate_post_402_at_zero(client, credits, monkeypatch):
    monkeypatch.setenv("MONETIZATION_ENABLED", "1")
    credits.balance = 0

    async def _boom(*a, **k):
        raise AssertionError("must not generate when out of credits")

    monkeypatch.setattr("routers.ai.generate_text", _boom)
    resp = client.post("/api/ai/generate-post", json={"topic": "t", "platform": "telegram"})
    assert resp.status_code == 402


def test_on_posts_charges(client, credits, monkeypatch):
    monkeypatch.setenv("MONETIZATION_ENABLED", "1")
    credits.balance = 5
    _patch_posts_httpx(monkeypatch)
    resp = client.post("/api/posts/", json={"content": "hi", "platform": "telegram", "status": "scheduled"})
    assert resp.status_code == 201
    assert credits.balance == 5 - CREDIT_COSTS["schedule"]


# --- OFF: every gated endpoint runs free, even at zero balance --------------


def test_off_generate_post_free(client, credits, monkeypatch):
    """require_credits path: no consume, success at zero balance."""
    monkeypatch.setenv("MONETIZATION_ENABLED", "0")
    credits.balance = 0

    async def _gen(*a, **k):
        return "generated text"

    monkeypatch.setattr("routers.ai.generate_text", _gen)
    resp = client.post("/api/ai/generate-post", json={"topic": "t", "platform": "telegram"})
    assert resp.status_code == 200
    assert credits.consume_calls() == []
    assert credits.balance == 0


def test_off_posts_free(client, credits, monkeypatch):
    """direct per-action consume: scheduled post succeeds free at zero balance."""
    monkeypatch.setenv("MONETIZATION_ENABLED", "false")
    credits.balance = 0
    _patch_posts_httpx(monkeypatch)
    resp = client.post("/api/posts/", json={"content": "hi", "platform": "telegram", "status": "scheduled"})
    assert resp.status_code == 201
    assert credits.consume_calls() == []
    assert credits.add_calls() == []
    assert credits.balance == 0


def test_off_content_plan_free(client, credits, monkeypatch):
    """direct per-day consume: plan generates free at zero balance, no charge."""
    monkeypatch.setenv("MONETIZATION_ENABLED", "no")
    credits.balance = 0

    async def _gen(*a, **k):
        return json.dumps([{"day": 1, "title": "t", "content": "c", "suggested_time": "09:00"}])

    monkeypatch.setattr("routers.ai.generate_text", _gen)
    resp = client.post("/api/ai/content-plan", json={"topic": "t", "platform": "telegram", "days": 7})
    assert resp.status_code == 200
    assert resp.json()["days"] == 7
    assert credits.consume_calls() == []
    assert credits.balance == 0


def test_off_invalid_days_still_422(client, credits, monkeypatch):
    """Validation runs regardless of the flag: bad days -> 422, never generates."""
    monkeypatch.setenv("MONETIZATION_ENABLED", "0")
    credits.balance = 0

    async def _spy(*a, **k):
        raise AssertionError("must not generate for invalid days")

    monkeypatch.setattr("routers.ai.generate_text", _spy)
    resp = client.post("/api/ai/content-plan", json={"topic": "t", "platform": "telegram", "days": 99})
    assert resp.status_code == 422


def test_packages_work_when_off(client, monkeypatch):
    """Listing packages is never gated."""
    monkeypatch.setenv("MONETIZATION_ENABLED", "0")
    resp = client.get("/api/credits/packages")
    assert resp.status_code == 200
    ids = {p["id"] for p in resp.json()}
    assert ids == {"start", "pro", "agency"}

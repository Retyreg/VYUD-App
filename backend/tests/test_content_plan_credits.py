"""Credit-gating tests for POST /api/ai/content-plan (per-day charging)."""

import json

import pytest

from payments.credits_config import CREDIT_COSTS

PER_DAY = CREDIT_COSTS["content_plan_day"]
URL = "/api/ai/content-plan"
PLAN_JSON = json.dumps(
    [{"day": 1, "title": "t", "content": "c", "suggested_time": "09:00"}]
)


def _body(days: int = 7):
    return {"topic": "test", "platform": "telegram", "days": days}


def test_per_day_charge_and_contract(client, credits, monkeypatch):
    credits.balance = 10

    async def _gen(*a, **k):
        return PLAN_JSON

    monkeypatch.setattr("routers.ai.generate_text", _gen)

    resp = client.post(URL, json=_body(days=7))
    assert resp.status_code == 200
    data = resp.json()
    assert set(data.keys()) == {"plan", "is_json", "topic", "days", "model"}
    assert data["days"] == 7
    assert credits.balance == 10 - 7 * PER_DAY


def test_402_without_running_generation(client, credits, monkeypatch):
    """Insufficient balance -> 402, generation never invoked, balance unchanged."""
    credits.balance = 3  # below 7 * PER_DAY

    async def _spy(*a, **k):
        raise AssertionError("LLM must not run")

    monkeypatch.setattr("routers.ai.generate_text", _spy)

    resp = client.post(URL, json=_body(days=7))
    assert resp.status_code == 402
    detail = resp.json()["detail"]
    assert detail["error"] == "insufficient_credits"
    assert "packages" in detail
    # Spy never fired: no add (refund) call, and FakeCredits left balance intact.
    assert credits.add_calls() == []
    assert credits.balance == 3


def test_full_refund_on_generation_error(client, credits, monkeypatch):
    """Generation raises -> full per-day charge refunded, balance restored."""
    credits.balance = 10
    cost = 7 * PER_DAY

    async def _raise(*a, **k):
        raise RuntimeError("model exploded")

    monkeypatch.setattr("routers.ai.generate_text", _raise)

    resp = client.post(URL, json=_body(days=7))
    assert resp.status_code == 500
    assert ("consume", "test-user", cost, "content_plan") in credits.calls
    assert ("add", "test-user", cost, "refund:content_plan") in credits.calls
    assert credits.balance == 10  # fully restored


@pytest.mark.parametrize("days", [0, 31])
def test_invalid_days_not_charged(client, credits, monkeypatch, days):
    credits.balance = 10

    async def _spy(*a, **k):
        raise AssertionError("LLM must not run for invalid days")

    monkeypatch.setattr("routers.ai.generate_text", _spy)

    resp = client.post(URL, json=_body(days=days))
    assert resp.status_code == 422
    assert credits.consume_calls() == []
    assert credits.add_calls() == []
    assert credits.balance == 10

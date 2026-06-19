"""Credit-gating tests for POST /api/ai/generate-post."""

import pytest

from payments.credits_config import CREDIT_COSTS

ACTION = "ai_generate"
COST = CREDIT_COSTS[ACTION]
URL = "/api/ai/generate-post"
BODY = {"topic": "test", "platform": "telegram"}


def test_402_on_zero_balance(client, credits, monkeypatch):
    credits.balance = 0
    # generate_text should never be reached.
    async def _boom(*a, **k):
        raise AssertionError("generate_text called despite 402")

    monkeypatch.setattr("routers.ai.generate_text", _boom)

    resp = client.post(URL, json=BODY)
    assert resp.status_code == 402
    detail = resp.json()["detail"]
    assert detail["error"] == "insufficient_credits"
    assert "packages" in detail


def test_success_decrements_and_contract(client, credits, monkeypatch):
    credits.balance = 5

    async def _gen(*a, **k):
        return "generated text"

    monkeypatch.setattr("routers.ai.generate_text", _gen)

    resp = client.post(URL, json=BODY)
    assert resp.status_code == 200
    assert resp.json() == {
        "content": "generated text",
        "model": "llama-3.3-70b-versatile",
        "platform": "telegram",
    }
    assert credits.balance == 5 - COST


def test_refund_on_handler_error(client, credits, monkeypatch):
    """Empirical proof: handler raises -> credit refunded, balance restored."""
    credits.balance = 5

    async def _raise(*a, **k):
        raise RuntimeError("model exploded")

    monkeypatch.setattr("routers.ai.generate_text", _raise)

    resp = client.post(URL, json=BODY)
    assert resp.status_code == 500
    # Refund must have fired: one consume, one matching refund add.
    assert ("consume", "test-user", COST, ACTION) in credits.calls
    assert ("add", "test-user", COST, f"refund:{ACTION}") in credits.calls
    assert credits.balance == 5  # fully restored

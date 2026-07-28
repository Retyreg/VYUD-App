"""Every charged generation endpoint refunds when the provider fails.

The audit routed all four text endpoints through a single _generate_verified
helper, collapsing four _gen_or_refund call sites into one. That is only safe
if the refund still fires from each endpoint — a dropped refund means the user
paid and got nothing. Pinned here so the consolidation can't silently regress.
"""

import pytest

from payments.credits_config import CREDIT_COSTS
from services.ai import AllProvidersFailedError, ProviderError, _PROVIDER_MAP

MODEL = next(iter(_PROVIDER_MAP))

ENDPOINTS = [
    ("/api/ai/generate-post",
     {"topic": "t", "platform": "telegram", "model": MODEL},
     "ai_generate", CREDIT_COSTS["ai_generate"]),
    ("/api/ai/refine-post",
     {"current_text": "исходный текст", "instruction": "shorter",
      "platform": "telegram", "model": MODEL},
     "refine", CREDIT_COSTS["ai_generate"]),
    ("/api/ai/expand-plan-item",
     {"day": 1, "topic": "t", "platform": "telegram", "model": MODEL},
     "expand_plan", CREDIT_COSTS["ai_generate"]),
    ("/api/ai/content-plan",
     {"topic": "t", "platform": "telegram", "model": MODEL, "days": 7},
     "content_plan", CREDIT_COSTS["content_plan_day"] * 7),
]


def _patch(monkeypatch, gen):
    monkeypatch.setenv("MONETIZATION_ENABLED", "1")

    async def _keys(authorization):
        return {}

    async def _uid(authorization=None):
        return "test-user"

    async def _empty(*a, **k):
        return ""

    monkeypatch.setattr("routers.ai.get_user_keys_for_request", _keys)
    monkeypatch.setattr("routers.ai.get_current_user_id", _uid)
    monkeypatch.setattr("routers.ai.generate_text_with_meta", gen)
    monkeypatch.setattr("routers.ai._fetch_prompt_content", _empty)
    monkeypatch.setattr("routers.ai._fetch_system_post_prompt", _empty)
    monkeypatch.setattr("routers.ai._fetch_content_plan_prompt", _empty)


@pytest.mark.parametrize("url,body,reason,cost", ENDPOINTS,
                         ids=[e[2] for e in ENDPOINTS])
def test_provider_failure_refunds(client, credits, monkeypatch, url, body, reason, cost):
    credits.balance = 100

    async def _boom(*a, **k):
        raise AllProvidersFailedError([ProviderError("down", "groq", 429)])

    _patch(monkeypatch, _boom)
    r = client.post(url, json=body)

    assert r.status_code == 503
    assert credits.balance == 100, "charge was not returned after a provider failure"
    assert ("consume", "test-user", cost, reason) in credits.calls
    assert ("add", "test-user", cost, f"refund:{reason}") in credits.calls


@pytest.mark.parametrize("url,body,reason,cost", ENDPOINTS,
                         ids=[e[2] for e in ENDPOINTS])
def test_unexpected_error_refunds(client, credits, monkeypatch, url, body, reason, cost):
    """Not just the modelled failure — any exception must return the credits."""
    credits.balance = 100

    async def _boom(*a, **k):
        raise RuntimeError("socket closed")

    _patch(monkeypatch, _boom)
    r = client.post(url, json=body)

    assert r.status_code == 500
    assert credits.balance == 100
    assert ("add", "test-user", cost, f"refund:{reason}") in credits.calls


@pytest.mark.parametrize("url,body,reason,cost", ENDPOINTS,
                         ids=[e[2] for e in ENDPOINTS])
def test_insufficient_balance_never_calls_the_provider(client, credits, monkeypatch, url, body, reason, cost):
    credits.balance = 0

    async def _must_not_run(*a, **k):
        raise AssertionError("provider called despite a 402")

    _patch(monkeypatch, _must_not_run)
    r = client.post(url, json=body)

    assert r.status_code == 402
    assert credits.add_calls() == [], "nothing to refund — nothing was charged"

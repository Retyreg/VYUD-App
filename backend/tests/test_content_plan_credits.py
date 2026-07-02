"""Credits gating for POST /api/ai/content-plan under the BYOK-aware design.

Charged per day (content_plan_day x req.days) only when generating on OUR keys
(no BYOK key for the model's provider) and monetization is on. DB prompt fetch
and author-style lookup are stubbed so the test stays hermetic.
"""

import json

from payments.credits_config import CREDIT_COSTS
from services.ai import _PROVIDER_MAP

URL = "/api/ai/content-plan"
MODEL = next(iter(_PROVIDER_MAP))
PROVIDER = _PROVIDER_MAP[MODEL]
PER_DAY = CREDIT_COSTS["content_plan_day"]
PLAN_JSON = json.dumps({"plan": [{"day": 1, "topic": "t"}], "week_summary": "ok"})


def _body(days=7):
    return {"topic": "t", "platform": "telegram", "model": MODEL, "days": days}


def _patch(monkeypatch, *, user_keys=None, gen=None, monetization="1"):
    monkeypatch.setenv("MONETIZATION_ENABLED", monetization)

    async def _keys(authorization):
        return user_keys or {}

    async def _uid(authorization):
        return "test-user"

    async def _empty(*a, **k):
        return ""

    if gen is None:
        async def gen(*a, **k):
            return (PLAN_JSON, {"provider_used": PROVIDER, "key_source": "env"})

    monkeypatch.setattr("routers.ai.get_user_keys_for_request", _keys)
    monkeypatch.setattr("routers.ai.get_current_user_id", _uid)
    monkeypatch.setattr("routers.ai.generate_text_with_meta", gen)
    # Keep the test off the network (these hit Supabase REST otherwise).
    monkeypatch.setattr("routers.ai._fetch_content_plan_prompt", _empty)
    monkeypatch.setattr("routers.ai._resolve_author_style", _empty)


def test_per_day_charge(client, credits, monkeypatch):
    credits.balance = 10
    _patch(monkeypatch)
    r = client.post(URL, json=_body(days=5))
    assert r.status_code == 200
    assert credits.balance == 10 - 5 * PER_DAY
    assert ("consume", "test-user", 5 * PER_DAY, "content_plan") in credits.calls


def test_402_when_insufficient(client, credits, monkeypatch):
    credits.balance = 2  # < 7 * PER_DAY

    async def _boom(*a, **k):
        raise AssertionError("must not generate on 402")

    _patch(monkeypatch, gen=_boom)
    r = client.post(URL, json=_body(days=7))
    assert r.status_code == 402
    assert r.json()["detail"]["error"] == "insufficient_credits"


def test_byok_key_is_free(client, credits, monkeypatch):
    credits.balance = 0
    _patch(monkeypatch, user_keys={PROVIDER: "user-key"})
    r = client.post(URL, json=_body(days=7))
    assert r.status_code == 200
    assert credits.consume_calls() == []


def test_refund_on_generation_error(client, credits, monkeypatch):
    credits.balance = 10
    cost = 7 * PER_DAY

    async def _raise(*a, **k):
        raise RuntimeError("boom")

    _patch(monkeypatch, gen=_raise)
    r = client.post(URL, json=_body(days=7))
    assert r.status_code == 500
    assert ("consume", "test-user", cost, "content_plan") in credits.calls
    assert ("add", "test-user", cost, "refund:content_plan") in credits.calls
    assert credits.balance == 10

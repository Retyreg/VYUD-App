"""Credits gating for POST /api/ai/content-plan under the BYOK-aware design.

Charged for what the endpoint DELIVERS — a fixed PLAN_DAYS week — not for the
`days` the caller asked for, and only when generating on OUR keys (no BYOK key
for the model's provider) with monetization on. DB prompt fetch and
author-style lookup are stubbed so the test stays hermetic.
"""

import json

from payments.credits_config import CREDIT_COSTS
from routers.ai import PLAN_DAYS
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
    monkeypatch.setattr("routers.ai._fetch_prompt_content", _empty)


def test_charge_is_the_delivered_week_not_the_requested_days(client, credits, monkeypatch):
    """The prompt always yields PLAN_DAYS; the charge must match that.

    Previously the cost was content_plan_day x req.days while the plan stayed a
    fixed week, so days=30 billed 30 credits for 7 days of content — and `days`
    had no upper bound, making the overcharge unbounded.
    """
    credits.balance = 100
    _patch(monkeypatch)
    r = client.post(URL, json=_body(days=30))
    assert r.status_code == 200
    assert credits.balance == 100 - PLAN_DAYS * PER_DAY
    assert ("consume", "test-user", PLAN_DAYS * PER_DAY, "content_plan") in credits.calls


def test_charge_is_identical_for_every_requested_length(client, credits, monkeypatch):
    for days in (1, 5, 7, 30, 10_000):
        credits.balance = 100_000
        credits.calls.clear()
        _patch(monkeypatch)
        r = client.post(URL, json=_body(days=days))
        assert r.status_code == 200, days
        charged = [c for c in credits.calls if c[0] == "consume"]
        assert charged == [("consume", "test-user", PLAN_DAYS * PER_DAY, "content_plan")], days


def test_response_says_which_params_were_ignored(client, credits, monkeypatch):
    credits.balance = 100
    _patch(monkeypatch)
    body = {**_body(days=30), "posts_per_day": 3}
    note = client.post(URL, json=body).json().get("note", "")
    assert "days=30" in note and "posts_per_day=3" in note
    assert str(PLAN_DAYS) in note


def test_no_note_when_the_request_matches_what_is_delivered(client, credits, monkeypatch):
    credits.balance = 100
    _patch(monkeypatch)
    body = client.post(URL, json=_body(days=PLAN_DAYS)).json()
    assert "note" not in body
    assert body["days"] == PLAN_DAYS


def test_refund_returns_the_week_price(client, credits, monkeypatch):
    """A failed generation must return exactly what was taken."""
    credits.balance = 100

    async def _boom(*a, **k):
        raise RuntimeError("provider down")

    _patch(monkeypatch, gen=_boom)
    r = client.post(URL, json=_body(days=30))
    assert r.status_code == 500
    assert credits.balance == 100
    assert ("add", "test-user", PLAN_DAYS * PER_DAY, "refund:content_plan") in credits.calls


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

"""Credits gating for AI generation under the BYOK-aware design.

Rule (see routers/ai.py): a generation is charged ONLY when it runs on OUR keys
— i.e. monetization is enabled AND the user has no BYOK key for the model's
provider. BYOK key present, or monetization off => free. Charge happens before
generation (402 if empty) and is refunded if generation raises.

ai.py calls get_current_user_id / get_user_keys_for_request / generate_text_with_meta
directly, so we monkeypatch them on the router module (the conftest dependency
override does not apply to direct calls).
"""

from payments.credits_config import CREDIT_COSTS
from services.ai import _PROVIDER_MAP

URL = "/api/ai/generate-post"
MODEL = next(iter(_PROVIDER_MAP))
PROVIDER = _PROVIDER_MAP[MODEL]
COST = CREDIT_COSTS["ai_generate"]
BODY = {"topic": "t", "platform": "telegram", "model": MODEL}


def _patch(monkeypatch, *, user_keys=None, gen=None, monetization="1"):
    monkeypatch.setenv("MONETIZATION_ENABLED", monetization)

    async def _keys(authorization):
        return user_keys or {}

    async def _uid(authorization):
        return "test-user"

    if gen is None:
        async def gen(*a, **k):
            return ("generated", {"provider_used": PROVIDER, "key_source": "env"})

    monkeypatch.setattr("routers.ai.get_user_keys_for_request", _keys)
    monkeypatch.setattr("routers.ai.get_current_user_id", _uid)
    monkeypatch.setattr("routers.ai.generate_text_with_meta", gen)


def test_no_byok_key_charges(client, credits, monkeypatch):
    """No own key + monetization on => consume 1, generation runs on our keys."""
    credits.balance = 5
    _patch(monkeypatch)
    r = client.post(URL, json=BODY)
    assert r.status_code == 200
    assert r.json()["content"] == "generated"
    assert credits.balance == 5 - COST
    assert ("consume", "test-user", COST, "ai_generate") in credits.calls


def test_no_key_zero_balance_402(client, credits, monkeypatch):
    """No key + empty balance => 402 paywall, generation never runs."""
    credits.balance = 0

    async def _boom(*a, **k):
        raise AssertionError("generate must not run on a 402")

    _patch(monkeypatch, gen=_boom)
    r = client.post(URL, json=BODY)
    assert r.status_code == 402
    assert r.json()["detail"]["error"] == "insufficient_credits"


def test_byok_key_is_free(client, credits, monkeypatch):
    """Own key for the model's provider => no charge, even at zero balance."""
    credits.balance = 0
    _patch(monkeypatch, user_keys={PROVIDER: "user-key"})
    r = client.post(URL, json=BODY)
    assert r.status_code == 200
    assert credits.consume_calls() == []
    assert credits.balance == 0


def test_byok_key_for_other_provider_still_charges(client, credits, monkeypatch):
    """Own key for a DIFFERENT provider than the chosen model => still charged."""
    credits.balance = 5
    other = "anthropic" if PROVIDER != "anthropic" else "openai"
    _patch(monkeypatch, user_keys={other: "k"})
    r = client.post(URL, json=BODY)
    assert r.status_code == 200
    assert ("consume", "test-user", COST, "ai_generate") in credits.calls


def test_monetization_off_is_free(client, credits, monkeypatch):
    """Kill-switch off => free for everyone, no JWT/key required."""
    credits.balance = 0
    _patch(monkeypatch, monetization="0")
    r = client.post(URL, json=BODY)
    assert r.status_code == 200
    assert credits.consume_calls() == []


def test_refund_on_generation_error(client, credits, monkeypatch):
    """Charged, then generation raises => credit refunded, balance restored."""
    credits.balance = 5

    async def _raise(*a, **k):
        raise RuntimeError("model exploded")

    _patch(monkeypatch, gen=_raise)
    r = client.post(URL, json=BODY)
    assert r.status_code == 500
    assert ("consume", "test-user", COST, "ai_generate") in credits.calls
    assert ("add", "test-user", COST, "refund:ai_generate") in credits.calls
    assert credits.balance == 5

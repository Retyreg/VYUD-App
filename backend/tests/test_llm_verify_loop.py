"""End-to-end: the generate → verify → repair loop through the real endpoints.

Complements test_llm_verify.py (which unit-tests the checks in isolation) by
proving the router actually acts on them: bad output triggers a repair, a fixed
repair is what the caller receives, and a model that never converges yields a
flagged result rather than a loop or a 500.

Follows test_ai_credits.py: generate_text_with_meta is patched on the router
module, since ai.py calls it directly rather than through a dependency.
"""

from payments.credits_config import CREDIT_COSTS
from services.ai import _PROVIDER_MAP

POST_URL = "/api/ai/generate-post"
PLAN_URL = "/api/ai/content-plan"
MODEL = next(iter(_PROVIDER_MAP))
PROVIDER = _PROVIDER_MAP[MODEL]

GOOD_POST = "Мы потеряли 400 000 рублей на миграции базы. Вот что из этого вышло."
BAD_POST = "Вот ваш пост:\n\nМы потеряли 400 000 рублей на миграции."


def _plan_item(day):
    return {
        "day": day, "weekday": "Пн", "format": "кейс", "topic": f"Тема {day}",
        "hook": "Крюк", "outline": ["раз", "два"], "cta": "CTA", "hashtags": ["#a"],
    }


def _plan_json(days):
    import json
    return json.dumps(
        {"plan": [_plan_item(d) for d in range(1, days + 1)], "week_summary": "ок"},
        ensure_ascii=False,
    )


def _patch(monkeypatch, replies, *, monetization="0"):
    """Serve `replies` in order; record how many generations were requested."""
    monkeypatch.setenv("MONETIZATION_ENABLED", monetization)
    calls = []

    async def _keys(authorization):
        return {}

    async def _uid(authorization):
        return "test-user"

    async def _gen(prompt, model, system="", user_keys=None, **kw):
        calls.append(prompt)
        reply = replies[min(len(calls) - 1, len(replies) - 1)]
        return (reply, {"provider_used": PROVIDER, "key_source": "env"})

    monkeypatch.setattr("routers.ai.get_user_keys_for_request", _keys)
    monkeypatch.setattr("routers.ai.get_current_user_id", _uid)
    monkeypatch.setattr("routers.ai.generate_text_with_meta", _gen)
    return calls


# ─── Posts ────────────────────────────────────────────────────────────────────

def test_clean_output_is_not_retried(client, monkeypatch):
    calls = _patch(monkeypatch, [GOOD_POST])
    r = client.post(POST_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.status_code == 200
    body = r.json()
    assert body["content"] == GOOD_POST
    assert body["repair_attempts"] == 0
    assert body["needs_review"] is False
    assert len(calls) == 1


def test_preamble_triggers_one_repair(client, monkeypatch):
    """Known-bad first reply, clean second: caller gets the repaired text."""
    calls = _patch(monkeypatch, [BAD_POST, GOOD_POST])
    r = client.post(POST_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.status_code == 200
    body = r.json()
    assert body["content"] == GOOD_POST
    assert body["repair_attempts"] == 1
    assert body["needs_review"] is False
    assert len(calls) == 2
    # The repair prompt must name the defect and carry the original text.
    assert "не прошёл проверку" in calls[1]
    assert BAD_POST in calls[1]


def test_never_converging_is_flagged_not_looped(client, monkeypatch):
    """A model stuck on the same defect stops at the cap and is flagged."""
    calls = _patch(monkeypatch, [BAD_POST])
    r = client.post(POST_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.status_code == 200
    body = r.json()
    assert body["needs_review"] is True
    assert "preamble" in {w["code"] for w in body["warnings"]}
    # First attempt + one repair that didn't improve => stop. Never unbounded.
    assert len(calls) == 2


def test_soft_issue_reported_without_retry(client, monkeypatch):
    """Off-brief length is a warning, not a reason to spend another call."""
    calls = _patch(monkeypatch, ["коротко"])
    r = client.post(
        POST_URL,
        json={"topic": "t", "platform": "telegram", "model": MODEL, "length": "medium"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["repair_attempts"] == 0
    assert body["needs_review"] is False
    assert "too_short" in {w["code"] for w in body["warnings"]}
    assert len(calls) == 1


def test_over_platform_limit_is_repaired(client, monkeypatch):
    calls = _patch(monkeypatch, ["a" * 5000, GOOD_POST])
    r = client.post(POST_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.json()["content"] == GOOD_POST
    assert len(calls) == 2


def test_repair_failure_keeps_original_output(client, monkeypatch):
    """If the repair call itself blows up, the paid-for draft still comes back."""
    monkeypatch.setenv("MONETIZATION_ENABLED", "0")
    calls = []

    async def _keys(authorization):
        return {}

    async def _gen(prompt, model, system="", user_keys=None, **kw):
        calls.append(prompt)
        if len(calls) == 1:
            return (BAD_POST, {"provider_used": PROVIDER})
        raise RuntimeError("provider down")

    monkeypatch.setattr("routers.ai.get_user_keys_for_request", _keys)
    monkeypatch.setattr("routers.ai.generate_text_with_meta", _gen)

    r = client.post(POST_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.status_code == 200
    assert r.json()["content"] == BAD_POST
    assert r.json()["needs_review"] is True


# ─── Content plan ─────────────────────────────────────────────────────────────

def test_short_plan_is_repaired(client, monkeypatch):
    """5 days where 7 were promised is a hard failure and gets one repair."""
    calls = _patch(monkeypatch, [_plan_json(5), _plan_json(7)])
    r = client.post(PLAN_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.status_code == 200
    body = r.json()
    assert body["is_json"] is True
    assert len(body["plan"]) == 7
    assert body["needs_review"] is False
    assert len(calls) == 2


def test_plan_missing_fields_is_repaired(client, monkeypatch):
    import json
    broken = json.loads(_plan_json(7))
    for item in broken["plan"]:
        item.pop("outline")
    calls = _patch(monkeypatch, [json.dumps(broken, ensure_ascii=False), _plan_json(7)])
    r = client.post(PLAN_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.json()["needs_review"] is False
    assert len(calls) == 2
    assert "outline" in calls[1]


def test_unparseable_plan_is_flagged_not_500(client, monkeypatch):
    calls = _patch(monkeypatch, ["это не json вообще"])
    r = client.post(PLAN_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.status_code == 200
    body = r.json()
    assert body["is_json"] is False
    assert body["needs_review"] is True
    assert len(calls) == 2


def test_fenced_plan_parses_without_a_repair(client, monkeypatch):
    """A code fence is tolerated by the parser — not worth a provider call."""
    calls = _patch(monkeypatch, ["```json\n" + _plan_json(7) + "\n```"])
    r = client.post(PLAN_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.json()["is_json"] is True
    assert r.json()["repair_attempts"] == 0
    assert len(calls) == 1


# ─── The repair must not double-charge ────────────────────────────────────────

def test_repair_does_not_charge_twice(client, credits, monkeypatch):
    """One user action is one charge, however many repair calls it takes."""
    credits.balance = 10
    _patch(monkeypatch, [BAD_POST, GOOD_POST], monetization="1")
    r = client.post(POST_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})
    assert r.status_code == 200
    assert credits.balance == 10 - CREDIT_COSTS["ai_generate"]
    assert len(credits.consume_calls()) == 1
    assert credits.add_calls() == []


def test_rejected_repair_returns_the_plan_it_reports_on(client, monkeypatch):
    """The returned plan must match the warnings describing it.

    _generate_verified keeps the ORIGINAL output when a repair fails to reduce
    the hard issues. A cached parse from the check closure would then hand back
    the rejected repair's plan alongside the original's warnings — two different
    generations in one response.
    """
    import json
    five = json.dumps({"plan": [_plan_item(d) for d in range(1, 6)],
                       "week_summary": "первая попытка"}, ensure_ascii=False)
    # Repair is no better (still 5 days) and distinguishable by week_summary.
    also_five = json.dumps({"plan": [_plan_item(d) for d in range(1, 6)],
                            "week_summary": "починка"}, ensure_ascii=False)

    calls = _patch(monkeypatch, [five, also_five])
    r = client.post(PLAN_URL, json={"topic": "t", "platform": "telegram", "model": MODEL})

    body = r.json()
    assert len(calls) == 2, "expected one repair attempt"
    assert body["needs_review"] is True
    # Kept the original, so the summary must be the original's too.
    assert body["week_summary"] == "первая попытка"

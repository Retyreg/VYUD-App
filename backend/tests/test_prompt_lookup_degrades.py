"""The DB prompt lookups must degrade, not fail, when Supabase is unreachable.

Resolving the system prompt server-side put a network call on /generate-post's
hot path — a path that previously made none. Every other test stubs these
loaders out, so this file lets the real functions run against an unroutable
host and pins the two properties that matter: the request still succeeds on
the hardcoded fallback, and the degradation is logged rather than silent.
"""

import logging

import pytest

import routers.ai as ai_router
from services.ai import _PROVIDER_MAP

MODEL = next(iter(_PROVIDER_MAP))


@pytest.fixture
def unreachable_db(monkeypatch):
    """Point the loaders at a host that fails fast, and stub generation."""
    # .invalid is reserved by RFC 2606 and never resolves — fails immediately
    # rather than hanging for the 5s client timeout.
    monkeypatch.setattr(ai_router, "SUPABASE_URL", "https://unreachable.invalid")
    monkeypatch.setattr(ai_router, "SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setenv("MONETIZATION_ENABLED", "0")

    seen = {}

    async def _keys(authorization):
        return {}

    async def _gen(prompt, model, system="", user_keys=None, **kw):
        seen["prompt"] = prompt
        return ("Готовый пост про миграцию базы данных.", {})

    monkeypatch.setattr(ai_router, "get_user_keys_for_request", _keys)
    monkeypatch.setattr(ai_router, "generate_text_with_meta", _gen)
    return seen


@pytest.mark.asyncio
async def test_system_post_prompt_returns_empty_not_raises(unreachable_db):
    assert await ai_router._fetch_system_post_prompt("telegram", "build_audience") == ""


@pytest.mark.asyncio
async def test_content_plan_prompt_returns_empty_not_raises(unreachable_db):
    assert await ai_router._fetch_content_plan_prompt() == ""


@pytest.mark.asyncio
async def test_lookup_failure_is_logged(unreachable_db, caplog):
    """A degraded-prompt period must be diagnosable from the logs."""
    with caplog.at_level(logging.WARNING, logger="routers.ai"):
        await ai_router._fetch_system_post_prompt("telegram", "build_audience")
    assert any("falling back" in r.message for r in caplog.records), caplog.text


def test_generate_post_still_succeeds_on_the_fallback(client, unreachable_db):
    """The user gets a post even with the prompt store down."""
    r = client.post(
        "/api/ai/generate-post",
        json={"topic": "миграция базы", "platform": "telegram", "model": MODEL},
    )
    assert r.status_code == 200
    assert r.json()["content"]
    # Fell through to the hardcoded prompt, not a DB template.
    assert "Напиши пост для telegram" in unreachable_db["prompt"]


def test_unknown_goal_for_platform_falls_back_cleanly(client, unreachable_db):
    """'entertain' exists only for vk in the DB — telegram must not error."""
    r = client.post(
        "/api/ai/generate-post",
        json={"topic": "t", "platform": "telegram", "goal": "entertain", "model": MODEL},
    )
    assert r.status_code == 200


def test_utochnit_marker_is_not_mistaken_for_a_preamble():
    """Several DB prompts end with [УТОЧНИТЬ: ...]; the more_concrete preset asks
    for it explicitly. A hard issue here would burn a paid repair on every one."""
    from services import llm_verify

    text = "[УТОЧНИТЬ: точная сумма] Мы потеряли около полумиллиона на миграции."
    assert not llm_verify.hard(llm_verify.check_post(text, "telegram"))

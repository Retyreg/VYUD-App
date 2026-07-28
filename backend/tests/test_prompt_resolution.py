"""Prompt resolution order for /generate-post.

Before the audit this endpoint looked only at `prompt_template`: if the client
didn't inline one, the curated system prompts in the DB were skipped entirely
and a hardcoded fallback ran instead. These tests pin the order:

    prompt_template  >  prompt_id  >  system prompt for platform×goal  >  fallback
"""

import pytest

from services.ai import _PROVIDER_MAP

URL = "/api/ai/generate-post"
MODEL = next(iter(_PROVIDER_MAP))
BODY = {"topic": "миграция базы", "platform": "telegram", "model": MODEL}


@pytest.fixture
def captured(monkeypatch):
    """Capture the prompt that reaches the provider; stub every DB lookup."""
    seen = {}

    async def _keys(authorization):
        return {}

    async def _gen(prompt, model, system="", user_keys=None, **kw):
        seen["prompt"] = prompt
        seen["system"] = system
        return ("Готовый пост про миграцию базы данных и её последствия.", {})

    monkeypatch.setenv("MONETIZATION_ENABLED", "0")
    monkeypatch.setattr("routers.ai.get_user_keys_for_request", _keys)
    monkeypatch.setattr("routers.ai.generate_text_with_meta", _gen)
    # Default: nothing in the DB. Individual tests override.
    monkeypatch.setattr("routers.ai._fetch_prompt_content", _none)
    monkeypatch.setattr("routers.ai._fetch_system_post_prompt", _none)
    return seen


async def _none(*a, **k):
    return ""


def test_inline_template_wins(client, captured, monkeypatch):
    async def _db(*a, **k):
        return "ИЗ БАЗЫ: {{topic}}"

    monkeypatch.setattr("routers.ai._fetch_system_post_prompt", _db)
    monkeypatch.setattr("routers.ai._fetch_prompt_content", _db)

    r = client.post(URL, json={**BODY, "prompt_template": "ИНЛАЙН: {{topic}}", "prompt_id": "x"})
    assert r.status_code == 200
    assert captured["prompt"] == "ИНЛАЙН: миграция базы"


def test_prompt_id_used_when_no_inline_template(client, captured, monkeypatch):
    # The same helper also resolves author_style_id, called with "" here.
    async def _by_id(prompt_id, authorization=None):
        return "ПО ID: {{topic}}" if prompt_id == "abc-123" else ""

    monkeypatch.setattr("routers.ai._fetch_prompt_content", _by_id)
    r = client.post(URL, json={**BODY, "prompt_id": "abc-123"})
    assert captured["prompt"] == "ПО ID: миграция базы"


def test_system_prompt_used_when_nothing_supplied(client, captured, monkeypatch):
    """The regression this fixes: bare request must reach the curated prompt."""
    async def _system(platform, goal):
        assert platform == "telegram"
        assert goal == "build_audience"
        return "СИСТЕМНЫЙ {{platform}}: {{topic}}"

    monkeypatch.setattr("routers.ai._fetch_system_post_prompt", _system)
    r = client.post(URL, json=BODY)
    assert captured["prompt"] == "СИСТЕМНЫЙ telegram: миграция базы"


def test_goal_is_passed_through_to_prompt_selection(client, captured, monkeypatch):
    seen_goal = {}

    async def _system(platform, goal):
        seen_goal["goal"] = goal
        return "П: {{topic}}"

    monkeypatch.setattr("routers.ai._fetch_system_post_prompt", _system)
    client.post(URL, json={**BODY, "goal": "generate_leads"})
    assert seen_goal["goal"] == "generate_leads"


def test_fallback_only_when_db_is_empty(client, captured):
    r = client.post(URL, json=BODY)
    assert r.status_code == 200
    assert "Напиши пост для telegram" in captured["prompt"]


def test_fallback_no_longer_contradicts_the_db_prompt(client, captured):
    """PLATFORM_CONFIGS said 3–5 emoji where the Telegram prompt says 0–2."""
    client.post(URL, json=BODY)
    assert "0–2 эмодзи" in captured["prompt"]
    assert "3–5 эмодзи" not in captured["prompt"]


def test_system_message_dropped_the_old_model_hedging(client, captured):
    """"Отвечай ТОЛЬКО текстом поста" is now enforced by llm_verify, not repeated."""
    client.post(URL, json=BODY)
    assert "ТОЛЬКО" not in captured["system"]

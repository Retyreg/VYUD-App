"""Verification-layer tests — the checks must fire on known-bad output."""

import pytest

from services.llm_verify import (
    Issue,
    check_content_plan,
    check_post,
    hard,
    parse_plan,
    repair_prompt,
)


def _plan_item(day=1, **over):
    item = {
        "day": day,
        "weekday": "Пн",
        "format": "кейс",
        "topic": f"Тема {day}",
        "hook": "Крюк",
        "outline": ["раз", "два", "три"],
        "cta": "Напишите в личку",
        "hashtags": ["#a", "#b"],
    }
    item.update(over)
    return item


def _good_plan(days=7):
    return {"plan": [_plan_item(d) for d in range(1, days + 1)], "week_summary": "ок"}


# ─── Posts ────────────────────────────────────────────────────────────────────

def test_clean_post_passes():
    text = "Мы потеряли 400 000 на миграции.\n\nВот что мы поняли за три месяца." * 3
    assert check_post(text, "telegram") == []


def test_empty_is_hard():
    issues = check_post("   ", "telegram")
    assert [i.code for i in issues] == ["empty"]
    assert hard(issues)


@pytest.mark.parametrize("text", [
    "Вот ваш пост:\n\nТекст поста здесь.",
    "Конечно! Держи готовый вариант.",
    "Sure, here's your post:\n\nBody.",
    "Here's a draft for you.",
])
def test_preamble_is_hard(text):
    assert "preamble" in {i.code for i in hard(check_post(text, "telegram"))}


def test_code_fence_is_hard():
    issues = check_post("```\nтекст поста\n```", "telegram")
    assert "code_fence" in {i.code for i in hard(issues)}


def test_over_platform_limit_is_hard():
    issues = check_post("a" * 300, "x")
    codes = {i.code for i in hard(issues)}
    assert "over_platform_limit" in codes


def test_under_platform_limit_passes():
    assert not hard(check_post("a" * 270, "x"))


def test_unknown_platform_has_no_hard_cap():
    """ok has no documented cap in the map — absence must not invent one."""
    assert not hard(check_post("a" * 20000, "ok"))


def test_markdown_in_vk_is_soft_only():
    issues = check_post("**жирный** текст поста", "vk")
    assert "markdown_unsupported" in {i.code for i in issues}
    assert not hard(issues)


def test_markdown_allowed_in_telegram():
    assert "markdown_unsupported" not in {i.code for i in check_post("**жирный**", "telegram")}


def test_length_band_soft_flags():
    short = check_post("коротко", "telegram", "700–1200 символов")
    assert "too_short" in {i.code for i in short}
    assert not hard(short)

    long = check_post("a" * 2000, "telegram", "700–1200 символов")
    assert "too_long" in {i.code for i in long}


def test_unparseable_length_guide_is_ignored():
    issues = check_post("текст", "telegram", "как получится")
    assert not {i.code for i in issues} & {"too_short", "too_long"}


def test_telegram_caption_overflow_is_soft():
    issues = check_post("a" * 1500, "telegram")
    assert "over_caption_limit" in {i.code for i in issues}
    assert not hard(issues)


# ─── Content plan ─────────────────────────────────────────────────────────────

def test_good_plan_passes():
    assert check_content_plan(_good_plan(), 7) == []


def test_wrong_day_count_is_hard():
    issues = check_content_plan(_good_plan(5), 7)
    assert "wrong_day_count" in {i.code for i in hard(issues)}


def test_missing_field_is_hard_and_names_positions():
    plan = _good_plan()
    plan["plan"][2].pop("outline")
    plan["plan"][4]["outline"] = []
    issues = check_content_plan(plan, 7)
    missing = [i for i in issues if i.code == "missing_outline"]
    assert missing and missing[0].severity == "hard"
    assert "[3, 5]" in missing[0].message


def test_duplicate_topics_is_soft():
    plan = _good_plan()
    plan["plan"][1]["topic"] = plan["plan"][0]["topic"]
    issues = check_content_plan(plan, 7)
    assert "duplicate_topics" in {i.code for i in issues}
    assert not hard(issues)


def test_bare_list_is_accepted():
    assert check_content_plan([_plan_item(d) for d in range(1, 8)], 7) == []


def test_plan_not_a_list_is_hard():
    issues = check_content_plan({"plan": "нет плана"}, 7)
    assert [i.code for i in issues] == ["plan_not_list"]


def test_item_not_object_is_hard():
    issues = check_content_plan({"plan": ["строка"] * 7}, 7)
    assert "item_not_object" in {i.code for i in hard(issues)}


# ─── Parsing ──────────────────────────────────────────────────────────────────

def test_parse_plain_json():
    parsed, issue = parse_plan('{"plan": []}')
    assert issue is None and parsed == {"plan": []}


def test_parse_strips_code_fence():
    parsed, issue = parse_plan('```json\n{"plan": []}\n```')
    assert issue is None and parsed == {"plan": []}


def test_parse_reports_garbage():
    parsed, issue = parse_plan("это не json")
    assert parsed is None
    assert issue is not None and issue.code == "not_json" and issue.severity == "hard"


# ─── Repair prompt ────────────────────────────────────────────────────────────

def test_repair_prompt_lists_only_hard_issues():
    issues = [
        Issue("preamble", "ЖЁСТКАЯ ПРОБЛЕМА", "hard"),
        Issue("too_long", "мягкая проблема", "soft"),
    ]
    text = repair_prompt("исходный вывод", issues)
    assert "ЖЁСТКАЯ ПРОБЛЕМА" in text
    assert "мягкая проблема" not in text
    assert "исходный вывод" in text

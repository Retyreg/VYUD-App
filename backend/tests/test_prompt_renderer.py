"""Tests for services/prompt_renderer.py"""
import pytest
from services.prompt_renderer import render_prompt, list_variables


def test_basic_substitution():
    t = "Post for {{platform}} on topic: {{topic}}"
    result = render_prompt(t, {"platform": "telegram", "topic": "AI"})
    assert result == "Post for telegram on topic: AI"


def test_conditional_block_present():
    t = "Topic: {{topic}}\n{% if context %}\nContext: {{context}}\n{% endif %}\nEnd"
    result = render_prompt(t, {"topic": "AI", "context": "Some facts"})
    assert "Context: Some facts" in result
    assert "End" in result


def test_conditional_block_absent():
    t = "Topic: {{topic}}\n{% if context %}\nContext: {{context}}\n{% endif %}\nEnd"
    result = render_prompt(t, {"topic": "AI", "context": ""})
    assert "Context" not in result
    assert "End" in result


def test_unknown_variable_is_empty():
    result = render_prompt("Hello {{unknown_var}}", {})
    assert result == "Hello"


def test_list_variables():
    t = "{{topic}} {% if context %}{{context}}{% endif %} {{platform}}"
    vars_ = list_variables(t)
    assert set(vars_) == {"topic", "context", "platform"}


def test_no_triple_blank_lines():
    t = "A\n{% if x %}\n{{x}}\n{% endif %}\nB"
    result = render_prompt(t, {"x": ""})
    assert "\n\n\n" not in result


def test_syntax_error_raises():
    from jinja2 import TemplateSyntaxError
    with pytest.raises(TemplateSyntaxError):
        render_prompt("{% if %}", {})

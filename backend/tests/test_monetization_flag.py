"""Unit tests for the MONETIZATION_ENABLED flag parser.

monetization_enabled() is read at call time by payments.credits_config, so
monkeypatch.setenv flips it per-test. End-to-end gating behaviour (ON charges /
OFF free / BYOK free / refund) is covered in test_ai_credits.py and
test_content_plan_credits.py against the integrated BYOK-aware endpoints.
"""

import pytest

from payments.credits_config import monetization_enabled


def test_default_is_enabled(monkeypatch):
    monkeypatch.delenv("MONETIZATION_ENABLED", raising=False)
    assert monetization_enabled() is True


@pytest.mark.parametrize("val", ["1", "true", "TRUE", "Yes", " yes "])
def test_truthy_values_enable(monkeypatch, val):
    monkeypatch.setenv("MONETIZATION_ENABLED", val)
    assert monetization_enabled() is True


@pytest.mark.parametrize("val", ["0", "false", "no", "off", ""])
def test_other_values_disable(monkeypatch, val):
    monkeypatch.setenv("MONETIZATION_ENABLED", val)
    assert monetization_enabled() is False

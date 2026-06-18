"""Credit-gating tests for POST /api/analytics/refresh."""

from payments.credits_config import CREDIT_COSTS

ACTION = "analytics_refresh"
COST = CREDIT_COSTS[ACTION]  # NOTE: this is 2, not 1
URL = "/api/analytics/refresh"


def test_402_on_zero_balance(client, credits, monkeypatch):
    credits.balance = 0

    def _boom():
        raise AssertionError("refresh_analytics scheduled despite 402")

    monkeypatch.setattr("services.scheduler.refresh_analytics", _boom)

    resp = client.post(URL)
    assert resp.status_code == 402
    detail = resp.json()["detail"]
    assert detail["error"] == "insufficient_credits"
    assert "packages" in detail


def test_success_decrements_and_contract(client, credits, monkeypatch):
    credits.balance = 5

    # The background task runs the real refresh; stub it to a no-op so it
    # doesn't touch the network during the test.
    async def _noop():
        return None

    monkeypatch.setattr("services.scheduler.refresh_analytics", _noop)

    resp = client.post(URL)
    assert resp.status_code == 200
    assert resp.json() == {"status": "refresh started"}
    assert credits.balance == 5 - COST  # 5 -> 3 (cost is 2)

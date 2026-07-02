"""Test fixtures for credit-gated endpoints.

Stubs the env vars that the payments package reads at import time, builds the
app WITHOUT lifespan (so no real Supabase/scheduler/Telegram is created), and
injects a single stateful fake CreditsService on app.state.credits that serves
all three gated endpoints.
"""

import os

# Must run BEFORE `from main import app` — payments reads env at import.
os.environ.setdefault("SUPABASE_URL", "https://dummy.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "dummy")
os.environ.setdefault("SUPABASE_JWT_SECRET", "dummy")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "dummy")
os.environ.setdefault("TELEGRAM_BOT_USERNAME", "dummybot")
# posts.py / analytics.py read SUPABASE_KEY for the PostgREST passthrough;
# without it _headers() builds an apikey of None and httpx rejects it.
os.environ.setdefault("SUPABASE_KEY", "dummy")

import sys  # noqa: E402
import types  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

# The analytics handler does a lazy `from services.scheduler import
# refresh_analytics`. The real module imports apscheduler, which isn't
# installed in the test env. Inject a lightweight fake so the import resolves;
# tests override `.refresh_analytics` on it via monkeypatch.
if "services.scheduler" not in sys.modules:
    try:  # pragma: no cover - prefer the real module when importable
        import services.scheduler  # noqa: F401
    except Exception:
        _fake_sched = types.ModuleType("services.scheduler")

        async def _default_refresh():  # pragma: no cover - replaced per-test
            return None

        _fake_sched.refresh_analytics = _default_refresh
        sys.modules["services.scheduler"] = _fake_sched
        # monkeypatch resolves "services.scheduler.x" via getattr(services,
        # "scheduler"), so expose it as an attribute on the package too.
        import services  # noqa: E402

        services.scheduler = _fake_sched

from main import app  # noqa: E402
from payments.auth import get_current_user_id  # noqa: E402


class FakeCredits:
    """Stateful in-memory CreditsService stand-in.

    `consume` checks balance >= cost FIRST and returns -1 without mutating on
    the insufficient path; only deducts when sufficient. `add` increments.
    Records every call for assertions.
    """

    def __init__(self, balance: int = 0) -> None:
        self.balance = balance
        self.calls: list[tuple] = []

    async def consume(self, user_id: str, cost: int, reason: str, ref=None) -> int:
        self.calls.append(("consume", user_id, cost, reason))
        if self.balance < cost:
            return -1
        self.balance -= cost
        return self.balance

    async def add(self, user_id: str, amount: int, reason: str, ref=None) -> int:
        self.calls.append(("add", user_id, amount, reason))
        self.balance += amount
        return self.balance

    def consume_calls(self):
        return [c for c in self.calls if c[0] == "consume"]

    def add_calls(self):
        return [c for c in self.calls if c[0] == "add"]


@pytest.fixture
def credits():
    """A FakeCredits installed on app.state.credits. Override .balance in tests."""
    fake = FakeCredits(balance=0)
    app.state.credits = fake
    yield fake


@pytest.fixture
def client(credits):
    # No `with` block: skips lifespan, so nothing creates the real
    # CreditsService / scheduler / Telegram client.
    app.dependency_overrides[get_current_user_id] = lambda: "test-user"
    test_client = TestClient(app, raise_server_exceptions=False)
    try:
        yield test_client
    finally:
        app.dependency_overrides.pop(get_current_user_id, None)

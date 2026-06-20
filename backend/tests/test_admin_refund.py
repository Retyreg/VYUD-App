"""Tests for the admin Stars-refund path.

Covers:
  - access control on POST /api/admin/refund (env-gated, get_current_user_id
    resolves to "test-user" via conftest's dependency override),
  - idempotency: a repeat refund of the same charge_id is a no-op,
  - the bot /refund command gating + buyer resolution.

A FakeStars mirrors the real TelegramStars.refund -> credits.mark_refunded ->
reverse_purchase path: the first refund records a `refund:<charge_id>` entry on
the fake credit ledger and returns a balance; a repeat for an already-refunded
charge returns None and records nothing (matching reverse_purchase's NULL).
"""

import asyncio

import pytest

from main import app


REFUND_AMOUNT = 100  # credits reversed per purchase in the fake ledger


class FakeStars:
    """Stand-in for TelegramStars on app.state.stars.

    refund() reverses credits exactly once per charge_id (idempotent). It
    appends a ("refund", buyer_id, charge_id) entry to the bound FakeCredits'
    `.calls` on the first reversal and returns the resulting balance; a repeat
    returns None and records nothing.
    """

    def __init__(self, credits) -> None:
        self.credits = credits
        self._refunded: set[str] = set()
        self.refund_calls: list[tuple] = []

    async def refund(self, telegram_id: int, charge_id: str):
        self.refund_calls.append((telegram_id, charge_id))
        if charge_id in self._refunded:
            return None  # reverse_purchase found nothing to reverse
        self._refunded.add(charge_id)
        self.credits.calls.append(("refund", telegram_id, charge_id))
        self.credits.balance = max(0, self.credits.balance - REFUND_AMOUNT)
        return self.credits.balance


@pytest.fixture
def stars(credits):
    fake = FakeStars(credits)
    app.state.stars = fake
    yield fake


URL = "/api/admin/refund"
CHARGE = "charge_abc123"
BODY = {"telegram_payment_charge_id": CHARGE, "telegram_id": 555}


def _refund_entries(credits):
    return [c for c in credits.calls if c[0] == "refund"]


# ---- Access control ---------------------------------------------------------

def test_non_admin_forbidden(client, credits, stars, monkeypatch):
    monkeypatch.delenv("ADMIN_USER_IDS", raising=False)
    resp = client.post(URL, json=BODY)
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Admin only"
    # The refund must never be attempted for a non-admin.
    assert stars.refund_calls == []
    assert _refund_entries(credits) == []


def test_admin_can_refund(client, credits, stars, monkeypatch):
    credits.balance = 500
    monkeypatch.setenv("ADMIN_USER_IDS", "test-user")
    resp = client.post(URL, json=BODY)
    assert resp.status_code == 200
    assert resp.json() == {"ok": True, "reversed": True, "balance": 500 - REFUND_AMOUNT}
    assert stars.refund_calls == [(555, CHARGE)]
    assert len(_refund_entries(credits)) == 1


# ---- Idempotency ------------------------------------------------------------

def test_refund_is_idempotent(client, credits, stars, monkeypatch):
    credits.balance = 500
    monkeypatch.setenv("ADMIN_USER_IDS", "test-user")

    first = client.post(URL, json=BODY)
    assert first.status_code == 200
    assert first.json()["reversed"] is True
    assert credits.balance == 500 - REFUND_AMOUNT

    # Same charge_id again -> no-op: reversed false, no second ledger entry,
    # balance unchanged.
    second = client.post(URL, json=BODY)
    assert second.status_code == 200
    assert second.json() == {"ok": True, "reversed": False, "balance": None}

    assert len(_refund_entries(credits)) == 1  # exactly one reversal
    assert credits.balance == 500 - REFUND_AMOUNT


# ---- Bot /refund command ----------------------------------------------------

class _BotCredits:
    """Minimal credits stub for exercising _on_refund_command in isolation."""

    def __init__(self, charge_to_buyer: dict[str, int]) -> None:
        self._charge_to_buyer = charge_to_buyer

    async def telegram_id_for_charge(self, charge_id: str):
        return self._charge_to_buyer.get(charge_id)


class _BotStars:
    """Subclass-free TelegramStars stand-in that reuses the real handler.

    We bind the real _on_refund_command but stub send_message / refund so no
    network is touched.
    """

    def __init__(self, credits) -> None:
        self.credits = credits
        self.sent: list[tuple[int, str]] = []
        self.refund_calls: list[tuple] = []

    async def send_message(self, chat_id, text, reply_markup=None):
        self.sent.append((chat_id, text))
        return {}

    async def refund(self, telegram_id, charge_id):
        self.refund_calls.append((telegram_id, charge_id))
        return 42

    # bind the real implementation
    from payments.telegram_stars import TelegramStars as _Real
    _on_refund_command = _Real._on_refund_command


# ---- Real TelegramStars.refund return contract ------------------------------

class _MarkRefundedCredits:
    """Credits stub whose mark_refunded mirrors reverse_purchase idempotency:
    first call for a charge returns a balance, repeats return None."""

    def __init__(self) -> None:
        self._done: set[str] = set()
        self.mark_calls: list[str] = []

    async def mark_refunded(self, charge_id: str):
        self.mark_calls.append(charge_id)
        if charge_id in self._done:
            return None
        self._done.add(charge_id)
        return 250


def test_real_refund_returns_mark_refunded_value(monkeypatch):
    """Guards the wiring: refund() must surface mark_refunded()'s value
    (balance / None), NOT the Bot API result. Regression guard."""
    from payments.telegram_stars import TelegramStars

    stars = TelegramStars.__new__(TelegramStars)  # skip __init__ (no network)
    stars.credits = _MarkRefundedCredits()
    api_calls: list[tuple] = []

    async def _fake_call(method, **payload):
        api_calls.append((method, payload))
        return {"ok": True}  # what refundStarPayment really returns

    stars._call = _fake_call

    first = asyncio.run(stars.refund(777, "cX"))
    assert first == 250  # mark_refunded's balance, not {"ok": True}
    assert api_calls and api_calls[0][0] == "refundStarPayment"
    assert api_calls[0][1] == {"user_id": 777, "telegram_payment_charge_id": "cX"}

    # Idempotent repeat: reverse_purchase (mark_refunded) returns None.
    second = asyncio.run(stars.refund(777, "cX"))
    assert second is None
    assert stars.credits.mark_calls == ["cX", "cX"]


def test_bot_refund_rejects_non_admin(monkeypatch):
    monkeypatch.setenv("ADMIN_TELEGRAM_IDS", "999")
    bot = _BotStars(_BotCredits({"c1": 777}))
    asyncio.run(bot._on_refund_command(chat_id=1, telegram_id=12345, text="/refund c1"))
    assert bot.refund_calls == []
    assert bot.sent == [(1, "Not authorized.")]


def test_bot_refund_admin_resolves_buyer(monkeypatch):
    monkeypatch.setenv("ADMIN_TELEGRAM_IDS", "12345,999")
    bot = _BotStars(_BotCredits({"c1": 777}))
    asyncio.run(bot._on_refund_command(chat_id=1, telegram_id=12345, text="/refund c1"))
    # Buyer 777 resolved from star_purchases, refund invoked for that buyer.
    assert bot.refund_calls == [(777, "c1")]
    assert bot.sent and "Refunded" in bot.sent[-1][1]

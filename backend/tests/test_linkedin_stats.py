"""LinkedIn stats: stop hammering an API the app has no permission for.

socialMetadata is part of the partner-gated Community Management API. Without
that product approval every call returns 403 ACCESS_DENIED, which in prod meant
~1000 pointless requests and ~2700 log lines a day (see
services/providers/linkedin.py:_AccessDeniedBreaker).

What these tests guard is the *request count*, not the return value — a version
of this code with no breaker also returns empty stats, so asserting on the
result alone would pass against the bug.
"""

import asyncio

import httpx
import pytest

from services.providers import linkedin as li
from services.providers.linkedin import LinkedInProvider

_DENIED_BODY = (
    '{"status":403,"serviceErrorCode":100,"code":"ACCESS_DENIED",'
    '"message":"Not enough permissions to access: '
    'partnerApiSocialMetadata.GET.20260401"}'
)


class _RecordingClient:
    """Fake httpx.AsyncClient that counts requests and replays a canned response."""

    calls: list = []
    response_factory = None

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, **kwargs):
        type(self).calls.append(url)
        return type(self).response_factory(url)


@pytest.fixture
def recorder(monkeypatch):
    """Fresh request log and a fresh breaker for each test."""
    _RecordingClient.calls = []
    li._social_metadata_breaker.reset()
    monkeypatch.setattr(li.httpx, "AsyncClient", _RecordingClient)
    yield _RecordingClient
    li._social_metadata_breaker.reset()


def _provider() -> LinkedInProvider:
    return LinkedInProvider(access_token="TOKEN", profile_id="urn:li:person:abc")


def _denied(_url) -> httpx.Response:
    return httpx.Response(
        403, text=_DENIED_BODY, request=httpx.Request("GET", "https://api.linkedin.com/")
    )


def test_access_denied_is_requested_only_once_across_calls(recorder):
    """The point of the fix: a second post must not cost a second 403."""
    recorder.response_factory = _denied
    provider = _provider()

    first = asyncio.run(provider.fetch_stats("urn:li:share:111"))
    second = asyncio.run(provider.fetch_stats("urn:li:share:222"))

    assert len(recorder.calls) == 1, f"expected 1 HTTP call, got {recorder.calls}"
    assert first.unavailable_reason
    assert second.unavailable_reason
    # The breaker must not invent numbers to fill the gap.
    assert second.is_empty()


def test_access_denied_does_not_try_the_second_urn_candidate(recorder):
    """A bare id normally probes share+ugcPost; ACCESS_DENIED is app-wide, so it shouldn't."""
    recorder.response_factory = _denied

    asyncio.run(_provider().fetch_stats("12345"))

    assert len(recorder.calls) == 1


def test_breaker_reopens_after_cooldown(recorder, monkeypatch):
    """Approval granted in the Portal must heal without a redeploy."""
    recorder.response_factory = _denied
    provider = _provider()
    asyncio.run(provider.fetch_stats("urn:li:share:111"))
    assert len(recorder.calls) == 1

    # Jump past the cooldown instead of sleeping through 12 real hours.
    real_monotonic = li.time.monotonic
    monkeypatch.setattr(
        li.time, "monotonic", lambda: real_monotonic() + li._SOCIAL_METADATA_RETRY_AFTER_SEC + 1
    )
    asyncio.run(provider.fetch_stats("urn:li:share:111"))

    assert len(recorder.calls) == 2, "breaker never re-probed; approval could not heal"


def test_other_403s_do_not_disable_analytics(recorder):
    """A per-post 403 is not evidence the whole app lacks the product."""
    recorder.response_factory = lambda _url: httpx.Response(
        403,
        text='{"status":403,"code":"REVOKED_ACCESS_TOKEN"}',
        request=httpx.Request("GET", "https://api.linkedin.com/"),
    )

    result = asyncio.run(_provider().fetch_stats("urn:li:share:111"))
    asyncio.run(_provider().fetch_stats("urn:li:share:222"))

    assert len(recorder.calls) == 2
    assert result.unavailable_reason is None


def test_successful_stats_still_parse(recorder):
    """The breaker must not sit in front of the happy path."""
    recorder.response_factory = lambda _url: httpx.Response(
        200,
        json={"socialDetail": {"totalSocialActivityCounts": {"numLikes": 7, "numComments": 2}}},
        request=httpx.Request("GET", "https://api.linkedin.com/"),
    )

    stats = asyncio.run(_provider().fetch_stats("urn:li:share:111"))

    assert (stats.likes, stats.comments) == (7, 2)
    assert stats.unavailable_reason is None

"""OK (Odnoklassniki) provider: signature stability, graceful image fallback.

The signature algorithm (_sign) can only be proven STABLE here (same inputs
always produce the same md5), not proven CORRECT against OK's real fb.do —
that requires a live post with real credentials (see backend/OK_SETUP.md /
scripts/test_ok.py). What these tests do guard: the sorting/concatenation
rules an implementer could easily get subtly wrong (key order, which params
are excluded, raw vs. encoded values), and that a failed image
download/upload degrades to a text-only post rather than failing the whole
publish (see services/providers/ok.py:publish).
"""

import asyncio

from services.providers.ok import OKProvider, _sign, upload_group_photo


def test_sign_is_stable_for_same_inputs():
    params = {
        "application_key": "APPKEY",
        "method": "mediatopic.post",
        "format": "json",
        "gid": "70000054103606",
        "access_token": "TOKEN",
    }
    sig1 = _sign(params, "TOKEN")
    sig2 = _sign(dict(params), "TOKEN")
    assert sig1 == sig2
    assert len(sig1) == 32  # md5 hex digest


def test_sign_excludes_access_token_and_sig_from_signed_string():
    base = {"application_key": "APPKEY", "method": "users.getCurrentUser", "format": "json"}
    without_extra = _sign(base, "TOKEN")
    with_access_token_in_params = _sign({**base, "access_token": "TOKEN"}, "TOKEN")
    with_sig_in_params = _sign({**base, "sig": "whatever"}, "TOKEN")
    assert without_extra == with_access_token_in_params == with_sig_in_params


def test_sign_changes_if_a_param_value_changes():
    base = {"application_key": "APPKEY", "method": "mediatopic.post", "format": "json", "gid": "1"}
    assert _sign(base, "TOKEN") != _sign({**base, "gid": "2"}, "TOKEN")


def test_sign_depends_on_access_token_via_secret_derivation():
    base = {"application_key": "APPKEY", "method": "mediatopic.post", "format": "json"}
    assert _sign(base, "TOKEN_A") != _sign(base, "TOKEN_B")


class _FailingClient:
    """Every call raises — simulates a network failure at any step."""

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, *a, **k):
        raise RuntimeError("image host unreachable")

    async def post(self, *a, **k):
        raise RuntimeError("image host unreachable")


def test_publish_falls_back_to_text_only_when_image_download_fails(monkeypatch):
    """A 404/timeout fetching image_url must not crash the whole publish —
    OK.ru posting the text is strictly better than failing the post outright."""
    monkeypatch.setattr("services.providers.ok.httpx.AsyncClient", lambda *a, **k: _FailingClient())

    async def fake_call(method, access_token, **params):
        assert method == "mediatopic.post"
        assert "photo" not in params.get("attachment", "")
        return {"topic_id": "42"}

    monkeypatch.setattr("services.providers.ok._call", fake_call)

    provider = OKProvider(access_token="TOKEN", gid="70000054103606")
    result = asyncio.run(provider.publish("hello", image_url="https://cdn/broken.jpg"))
    assert result.platform_post_id == "42"


def test_upload_group_photo_returns_none_on_failure(monkeypatch):
    async def failing_call(method, access_token, **params):
        raise ValueError("OK API error at photosV2.getUploadUrl 102: session expired")

    monkeypatch.setattr("services.providers.ok._call", failing_call)
    token = asyncio.run(upload_group_photo("TOKEN", "70000054103606", b"bytes"))
    assert token is None


def test_from_account_decrypts_token_and_reads_gid(monkeypatch):
    monkeypatch.setattr(
        "services.encryption.decrypt_or_plaintext",
        lambda v: {"enc-token": "PLAIN_TOKEN"}.get(v, ""),
    )
    provider = OKProvider.from_account({"token": "enc-token", "channel_id": "70000054103606"})
    assert provider.access_token == "PLAIN_TOKEN"
    assert provider.gid == "70000054103606"


# --- gid normalization ------------------------------------------------------
# gid lands verbatim in publisher_accounts.channel_id and goes straight to
# mediatopic.post, so a wrong-but-plausible value means a group that silently
# never receives posts — the VK owner_id failure, repeated.

import pytest  # noqa: E402

from services.ok_oauth import InvalidGid, normalize_gid  # noqa: E402


@pytest.mark.parametrize(
    "raw",
    [
        "70000054103606",
        "  70000054103606  ",
        "https://ok.ru/group/70000054103606",
        "http://ok.ru/group/70000054103606/",
        "ok.ru/group/70000054103606",
        "OK.RU/GROUP/70000054103606",
    ],
)
def test_normalize_gid_accepts_bare_id_and_urls(raw):
    assert normalize_gid(raw) == "70000054103606"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "Бобо",
        "ok.ru/bobo",            # alias, not a numeric gid
        "https://ok.ru/bobo",
        "-70000054103606",       # VK-style negative id is NOT valid for OK
        "70000054103606abc",
    ],
)
def test_normalize_gid_rejects_non_numeric(raw):
    with pytest.raises(InvalidGid):
        normalize_gid(raw)

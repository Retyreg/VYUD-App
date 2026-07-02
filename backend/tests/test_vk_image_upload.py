"""VK image posting: a community token can't run the photo-upload chain (VK
error 27), so the provider must use the optional user token (upload_token) for
photos.getWallUploadServer / saveWallPhoto while wall.post stays on the community
token. See services/providers/vk.py and migrations/2026-06-30_vk_upload_token.sql.
"""

import asyncio

import pytest

from services.providers.vk import VKProvider, _check_vk_error


class _FakeResponse:
    def __init__(self, json_data=None, content=b"img-bytes"):
        self._json = json_data if json_data is not None else {}
        self.content = content
        self.status_code = 200
        self.is_success = True

    def raise_for_status(self):
        return None

    def json(self):
        return self._json


class _FakeClient:
    """Records the access_token used per VK method and returns canned responses."""

    def __init__(self, *args, **kwargs):
        self.tokens_by_method = {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, **kwargs):
        return _FakeResponse(content=b"downloaded-image")

    async def post(self, url, **kwargs):
        data = kwargs.get("data") or {}
        token = data.get("access_token")
        if "getWallUploadServer" in url:
            self.tokens_by_method["getWallUploadServer"] = token
            return _FakeResponse({"response": {"upload_url": "https://upload.vk/x"}})
        if url == "https://upload.vk/x":
            return _FakeResponse({"server": 1, "photo": "[photo]", "hash": "h"})
        if "saveWallPhoto" in url:
            self.tokens_by_method["saveWallPhoto"] = token
            return _FakeResponse({"response": [{"owner_id": -123, "id": 456}]})
        if "wall.post" in url:
            self.tokens_by_method["wall.post"] = token
            return _FakeResponse({"response": {"post_id": 99}})
        raise AssertionError(f"unexpected URL: {url}")


def test_user_token_used_for_upload_community_token_for_wallpost(monkeypatch):
    fake = _FakeClient()
    monkeypatch.setattr("services.providers.vk.httpx.AsyncClient", lambda *a, **k: fake)

    provider = VKProvider(
        access_token="COMMUNITY", owner_id="-123", upload_token="USER"
    )
    result = asyncio.run(
        provider.publish("hello", image_url="https://cdn/test.jpg")
    )

    assert result.platform_post_id == "99"
    # Photo-upload chain runs on the user token; wall.post on the community token.
    assert fake.tokens_by_method["getWallUploadServer"] == "USER"
    assert fake.tokens_by_method["saveWallPhoto"] == "USER"
    assert fake.tokens_by_method["wall.post"] == "COMMUNITY"


def test_from_account_decrypts_upload_token(monkeypatch):
    monkeypatch.setattr(
        "services.encryption.decrypt_or_plaintext",
        lambda v: {"enc-token": "COMMUNITY", "enc-user": "USER"}.get(v, ""),
    )
    provider = VKProvider.from_account(
        {"token": "enc-token", "channel_id": "-123", "upload_token": "enc-user"}
    )
    assert provider.access_token == "COMMUNITY"
    assert provider.upload_token == "USER"


def test_error_27_on_upload_gives_actionable_message():
    err = {"error": {"error_code": 27, "error_msg": "Group authorization failed"}}
    with pytest.raises(ValueError) as exc:
        _check_vk_error(err, "getWallUploadServer")
    msg = str(exc.value)
    assert "пользовательский токен" in msg
    # Other steps keep the raw VK message (no false attribution to token type).
    with pytest.raises(ValueError) as exc2:
        _check_vk_error(err, "wall.post")
    assert "пользовательский токен" not in str(exc2.value)

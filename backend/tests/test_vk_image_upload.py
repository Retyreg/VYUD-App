"""VK image posting.

Primary path (2026-09-17): the community token uploads via
photos.getMessagesUploadServer / saveMessagesPhoto — VK refuses the wall
upload server for community tokens (error 27), but the messages one works
and returns a group-owned photo that wall.post from_group=1 accepts. The
optional user token (upload_token) is only a fallback via the wall upload
server. See services/providers/vk.py.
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
    """Records the access_token used per VK method and returns canned responses.

    ``fail`` maps a method name to a VK error payload to return instead.
    """

    def __init__(self, fail=None):
        self.tokens_by_method = {}
        self.calls = []
        self.fail = fail or {}
        self.wall_post_data = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, **kwargs):
        return _FakeResponse(content=b"downloaded-image")

    async def post(self, url, **kwargs):
        data = kwargs.get("data") or {}
        token = data.get("access_token")
        method = url.rsplit("/", 1)[-1]
        self.calls.append(method)
        if method in self.fail:
            return _FakeResponse(self.fail[method])
        if method in ("photos.getMessagesUploadServer", "photos.getWallUploadServer"):
            self.tokens_by_method[method] = token
            return _FakeResponse({"response": {"upload_url": "https://upload.vk/x"}})
        if url == "https://upload.vk/x":
            return _FakeResponse({"server": 1, "photo": "[photo]", "hash": "h"})
        if method == "photos.saveMessagesPhoto":
            self.tokens_by_method[method] = token
            return _FakeResponse({"response": [{"owner_id": -123, "id": 456, "access_key": "k"}]})
        if method == "photos.saveWallPhoto":
            self.tokens_by_method[method] = token
            return _FakeResponse({"response": [{"owner_id": -123, "id": 789}]})
        if method == "wall.post":
            self.tokens_by_method[method] = token
            self.wall_post_data = data
            return _FakeResponse({"response": {"post_id": 99}})
        raise AssertionError(f"unexpected URL: {url}")


_ERR_27 = {"error": {"error_code": 27, "error_msg": "Group authorization failed"}}
_ERR_9 = {"error": {"error_code": 9, "error_msg": "Flood control"}}


def _publish(monkeypatch, fake, upload_token=None):
    monkeypatch.setattr("services.providers.vk.httpx.AsyncClient", lambda *a, **k: fake)
    provider = VKProvider(access_token="COMMUNITY", owner_id="-123", upload_token=upload_token)
    return asyncio.run(provider.publish("hello", image_url="https://cdn/test.jpg"))


def test_community_token_uploads_via_messages_server_no_user_token_needed(monkeypatch):
    fake = _FakeClient()
    result = _publish(monkeypatch, fake, upload_token=None)

    assert result.platform_post_id == "99"
    assert fake.tokens_by_method["photos.getMessagesUploadServer"] == "COMMUNITY"
    assert fake.tokens_by_method["photos.saveMessagesPhoto"] == "COMMUNITY"
    assert fake.tokens_by_method["wall.post"] == "COMMUNITY"
    # Group-owned photo attached as-is; wall path never touched.
    assert fake.wall_post_data["attachments"] == "photo-123_456"
    assert fake.wall_post_data["from_group"] == 1
    assert "photos.getWallUploadServer" not in fake.calls


def test_messages_path_preferred_even_when_user_token_configured(monkeypatch):
    fake = _FakeClient()
    _publish(monkeypatch, fake, upload_token="USER")

    assert fake.tokens_by_method["photos.getMessagesUploadServer"] == "COMMUNITY"
    assert "photos.getWallUploadServer" not in fake.calls
    assert fake.wall_post_data["attachments"] == "photo-123_456"


def test_falls_back_to_user_token_wall_path_when_messages_path_fails(monkeypatch):
    fake = _FakeClient(fail={"photos.getMessagesUploadServer": _ERR_27})
    result = _publish(monkeypatch, fake, upload_token="USER")

    assert result.platform_post_id == "99"
    assert fake.tokens_by_method["photos.getWallUploadServer"] == "USER"
    assert fake.tokens_by_method["photos.saveWallPhoto"] == "USER"
    assert fake.tokens_by_method["wall.post"] == "COMMUNITY"
    assert fake.wall_post_data["attachments"] == "photo-123_789"


def test_no_fallback_without_user_token_surfaces_primary_error(monkeypatch):
    fake = _FakeClient(fail={"photos.getMessagesUploadServer": _ERR_9})
    with pytest.raises(ValueError) as exc:
        _publish(monkeypatch, fake, upload_token=None)
    assert "getMessagesUploadServer 9: Flood control" in str(exc.value)
    assert "wall.post" not in fake.calls
    assert "photos.getWallUploadServer" not in fake.calls


def test_both_paths_failing_reports_both_errors(monkeypatch):
    fake = _FakeClient(fail={"photos.getMessagesUploadServer": _ERR_9, "photos.getWallUploadServer": _ERR_27})
    with pytest.raises(ValueError) as exc:
        _publish(monkeypatch, fake, upload_token="USER")
    msg = str(exc.value)
    assert "Flood control" in msg and "fallback via user token" in msg
    assert "wall.post" not in fake.calls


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


def test_error_27_on_wall_upload_names_the_token_type():
    with pytest.raises(ValueError) as exc:
        _check_vk_error(_ERR_27, "getWallUploadServer")
    assert "пользовательский токен" in str(exc.value)
    # Other steps keep the raw VK message (no false attribution to token type).
    with pytest.raises(ValueError) as exc2:
        _check_vk_error(_ERR_27, "wall.post")
    assert "пользовательский токен" not in str(exc2.value)

"""VK image posting.

Only the wall upload server (photos.getWallUploadServer / saveWallPhoto)
yields a photo that renders in a wall post, and VK allows it only for a
*user* token. A community token's sole upload server (messages) accepts the
file, but the photo silently drops out of the published post — verified
live 2026-09-19 (wall-235903023_64: text published, no image). So an image
post without a user token must fail loudly BEFORE wall.post, never publish
text-only. See services/providers/vk.py.
"""

import asyncio

import httpx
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

    def __init__(self, fail=None, download_error=None):
        self.tokens_by_method = {}
        self.calls = []
        self.fail = fail or {}
        self.wall_post_data = None
        self.download_error = download_error
        self.downloads = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, **kwargs):
        self.downloads += 1
        if self.download_error:
            raise self.download_error
        return _FakeResponse(content=b"downloaded-image")

    async def post(self, url, **kwargs):
        data = kwargs.get("data") or {}
        token = data.get("access_token")
        method = url.rsplit("/", 1)[-1]
        self.calls.append(method)
        if method in self.fail:
            return _FakeResponse(self.fail[method])
        if method == "photos.getWallUploadServer":
            self.tokens_by_method[method] = token
            return _FakeResponse({"response": {"upload_url": "https://upload.vk/x"}})
        if url == "https://upload.vk/x":
            return _FakeResponse({"server": 1, "photo": "[photo]", "hash": "h"})
        if method == "photos.saveWallPhoto":
            self.tokens_by_method[method] = token
            return _FakeResponse({"response": [{"owner_id": -123, "id": 789}]})
        if method == "wall.post":
            self.tokens_by_method[method] = token
            self.wall_post_data = data
            return _FakeResponse({"response": {"post_id": 99}})
        raise AssertionError(f"unexpected URL: {url}")


_ERR_27 = {"error": {"error_code": 27, "error_msg": "Group authorization failed"}}


def _publish(monkeypatch, fake, upload_token=None, image_url="https://cdn/test.jpg"):
    monkeypatch.setattr("services.providers.vk.httpx.AsyncClient", lambda *a, **k: fake)
    provider = VKProvider(access_token="COMMUNITY", owner_id="-123", upload_token=upload_token)
    return asyncio.run(provider.publish("hello", image_url=image_url))


def test_user_token_used_for_upload_community_token_for_wallpost(monkeypatch):
    fake = _FakeClient()
    result = _publish(monkeypatch, fake, upload_token="USER")

    assert result.platform_post_id == "99"
    assert fake.tokens_by_method["photos.getWallUploadServer"] == "USER"
    assert fake.tokens_by_method["photos.saveWallPhoto"] == "USER"
    assert fake.tokens_by_method["wall.post"] == "COMMUNITY"
    assert fake.wall_post_data["attachments"] == "photo-123_789"
    assert fake.wall_post_data["from_group"] == 1
    # Never the messages path: its photos don't render on the wall.
    assert "photos.getMessagesUploadServer" not in fake.calls


def test_image_post_without_user_token_fails_before_wall_post(monkeypatch):
    """The regression this file guards: no user token + image_url must NOT
    publish text-only. No VK call at all, no download, clear reason."""
    fake = _FakeClient()
    with pytest.raises(ValueError) as exc:
        _publish(monkeypatch, fake, upload_token=None)
    assert "пользовательский токен" in str(exc.value)
    assert fake.calls == []
    assert fake.downloads == 0


def test_text_only_post_needs_no_user_token(monkeypatch):
    fake = _FakeClient()
    result = _publish(monkeypatch, fake, upload_token=None, image_url=None)
    assert result.platform_post_id == "99"
    assert fake.calls == ["wall.post"]
    assert "attachments" not in fake.wall_post_data


def test_image_download_failure_is_reported_as_http_error(monkeypatch):
    req = httpx.Request("GET", "https://cdn/test.jpg")
    err = httpx.HTTPStatusError("404", request=req, response=httpx.Response(404, request=req))
    fake = _FakeClient(download_error=err)
    with pytest.raises(httpx.HTTPStatusError):
        _publish(monkeypatch, fake, upload_token="USER")
    assert fake.calls == []


def test_upload_error_27_with_user_token_names_the_field(monkeypatch):
    fake = _FakeClient(fail={"photos.getWallUploadServer": _ERR_27})
    with pytest.raises(ValueError) as exc:
        _publish(monkeypatch, fake, upload_token="COMMUNITY-BY-MISTAKE")
    assert "«Ключ доступа пользователя»" in str(exc.value)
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


def test_error_27_messages_per_step():
    with pytest.raises(ValueError) as exc:
        _check_vk_error(_ERR_27, "getWallUploadServer")
    assert "«Ключ доступа пользователя»" in str(exc.value)
    with pytest.raises(ValueError) as exc2:
        _check_vk_error(_ERR_27, "getMessagesUploadServer")
    assert "«Новый токен»" in str(exc2.value)
    # Other steps keep the raw VK message (no false attribution to token type).
    with pytest.raises(ValueError) as exc3:
        _check_vk_error(_ERR_27, "wall.post")
    assert "токен" not in str(exc3.value)

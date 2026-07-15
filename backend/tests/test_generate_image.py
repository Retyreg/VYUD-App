"""services.ai.generate_image() against the OpenRouter Unified Image API.

OpenRouter returns generated images as base64 (`data[0].b64_json`), not a
short-lived URL like Replicate did — see POST /api/v1/images in
https://openrouter.ai/docs. These tests pin that contract with a fake
httpx client so a future OpenRouter response-shape change fails loudly here
instead of surfacing as a silent black image in production.
"""

import base64

import pytest

import services.ai as ai


class _FakeResponse:
    def __init__(self, status_code=200, json_data=None, text=""):
        self.status_code = status_code
        self._json = json_data if json_data is not None else {}
        self.text = text or str(json_data)

    def json(self):
        return self._json


class _FakeClient:
    def __init__(self, response):
        self._response = response
        self.last_request = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, *, headers=None, json=None):
        self.last_request = {"url": url, "headers": headers, "json": json}
        return self._response


def test_generate_image_decodes_base64_response(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    img_bytes = b"fake-png-bytes"
    b64 = base64.b64encode(img_bytes).decode()
    fake = _FakeClient(
        _FakeResponse(
            200,
            {"data": [{"b64_json": b64, "media_type": "image/png"}]},
        )
    )
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    result_bytes, content_type = _run(ai.generate_image("a red panda", aspect_ratio="16:9"))

    assert result_bytes == img_bytes
    assert content_type == "image/png"
    assert fake.last_request["url"] == ai.OPENROUTER_IMAGES_URL
    assert fake.last_request["json"]["prompt"] == "a red panda"
    assert fake.last_request["json"]["aspect_ratio"] == "16:9"
    assert fake.last_request["json"]["model"] == ai.OPENROUTER_IMAGE_MODEL
    assert fake.last_request["headers"]["Authorization"] == "Bearer sk-or-test"


def test_generate_image_falls_back_to_requested_format_when_media_type_omitted(monkeypatch):
    # OpenRouter omits `media_type` for default raster output (see
    # OpenRouterTeam/skills openrouter-images SKILL.md) — only non-default/
    # vector output includes it. The fallback must reflect what we actually
    # requested (OPENROUTER_IMAGE_FORMAT), not a hardcoded guess.
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    img_bytes = b"fake-jpeg-bytes"
    b64 = base64.b64encode(img_bytes).decode()
    fake = _FakeClient(_FakeResponse(200, {"data": [{"b64_json": b64}]}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    result_bytes, content_type = _run(ai.generate_image("prompt"))

    assert result_bytes == img_bytes
    assert content_type == f"image/{ai.OPENROUTER_IMAGE_FORMAT}"


def test_generate_image_no_key_raises(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", None)
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        _run(ai.generate_image("prompt"))


def test_generate_image_http_error_raises_with_detail(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    fake = _FakeClient(_FakeResponse(402, {"error": {"message": "insufficient credits"}}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with pytest.raises(ValueError, match="insufficient credits"):
        _run(ai.generate_image("prompt"))


def test_generate_image_empty_data_raises(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    fake = _FakeClient(_FakeResponse(200, {"data": []}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with pytest.raises(ValueError, match="empty output"):
        _run(ai.generate_image("prompt"))


def _run(coro):
    import asyncio

    return asyncio.run(coro)

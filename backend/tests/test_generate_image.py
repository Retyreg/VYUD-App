"""services.ai.generate_image() against the OpenRouter Unified Image API.

OpenRouter returns generated images as base64 (`data[0].b64_json`), not a
short-lived URL like Replicate did — see POST /api/v1/images in
https://openrouter.ai/docs. These tests pin that contract with a fake
httpx client so a future OpenRouter response-shape change fails loudly here
instead of surfacing as a silent black image in production.

The two supported models take DISJOINT optional params (checked live via
GET /api/v1/images/models/{id}/endpoints): Gemini accepts aspect_ratio but
not output_format; FLUX is the reverse. Several tests below pin that a
model's unsupported param is never sent, since OpenRouter 400s on it.
"""

import base64

import pytest

import services.ai as ai
from errors import (
    IMAGE_CONTENT_POLICY_DETAIL,
    IMAGE_GENERATION_ERROR_DETAIL,
    IMAGE_PROVIDER_QUOTA_DETAIL,
)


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
    assert fake.last_request["json"]["model"] == ai.OPENROUTER_IMAGE_MODEL
    assert fake.last_request["headers"]["Authorization"] == "Bearer sk-or-test"


def test_gemini_request_sends_aspect_ratio_not_output_format(monkeypatch):
    # google/gemini-2.5-flash-image's endpoint only lists aspect_ratio/n/
    # input_references in supported_parameters — sending output_format 400s.
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr(ai, "OPENROUTER_IMAGE_MODEL", "google/gemini-2.5-flash-image")
    b64 = base64.b64encode(b"x").decode()
    fake = _FakeClient(_FakeResponse(200, {"data": [{"b64_json": b64, "media_type": "image/png"}]}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    _run(ai.generate_image("prompt", aspect_ratio="16:9"))

    body = fake.last_request["json"]
    assert body["aspect_ratio"] == "16:9"
    assert "output_format" not in body


def test_flux_request_sends_output_format_not_aspect_ratio(monkeypatch):
    # black-forest-labs/flux.2-pro's endpoint lists output_format/n/seed/
    # input_references but NOT aspect_ratio.
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr(ai, "OPENROUTER_IMAGE_MODEL", "black-forest-labs/flux.2-pro")
    b64 = base64.b64encode(b"x").decode()
    fake = _FakeClient(_FakeResponse(200, {"data": [{"b64_json": b64, "media_type": "image/png"}]}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    _run(ai.generate_image("prompt", aspect_ratio="16:9"))

    body = fake.last_request["json"]
    assert body["output_format"] == ai.OPENROUTER_IMAGE_FORMAT
    assert "aspect_ratio" not in body


def test_generate_image_sniffs_content_type_when_media_type_omitted(monkeypatch):
    # media_type is only included for non-default/vector output (see
    # OpenRouterTeam/skills openrouter-images SKILL.md) — default raster
    # output omits it, and since output_format isn't even sent for every
    # model, we can't assume what we asked for is what came back. Sniff the
    # real PNG magic bytes instead of guessing from the request.
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"rest-of-png-data"
    b64 = base64.b64encode(png_bytes).decode()
    fake = _FakeClient(_FakeResponse(200, {"data": [{"b64_json": b64}]}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    result_bytes, content_type = _run(ai.generate_image("prompt"))

    assert result_bytes == png_bytes
    assert content_type == "image/png"


def test_generate_image_unrecognized_bytes_fall_back_to_default_format(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    b64 = base64.b64encode(b"not-a-known-image-signature").decode()
    fake = _FakeClient(_FakeResponse(200, {"data": [{"b64_json": b64}]}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    _, content_type = _run(ai.generate_image("prompt"))

    assert content_type == f"image/{ai.OPENROUTER_IMAGE_FORMAT}"


def test_generate_image_malformed_base64_raises(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    fake = _FakeClient(_FakeResponse(200, {"data": [{"b64_json": "not!!valid**base64=="}]}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with pytest.raises(ValueError, match="malformed base64"):
        _run(ai.generate_image("prompt"))


def test_generate_image_no_key_raises(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", None)
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        _run(ai.generate_image("prompt"))


def test_generate_image_http_error_is_client_safe_but_logged(monkeypatch, caplog):
    """The raw OpenRouter error body must reach the LOG, never the ValueError
    (its text becomes the HTTP 400 detail in routers/ai.py — PR #84)."""
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    leaky = "Provider returned error: key sk-or-v1-abc123 rejected at https://openrouter.ai/api/v1/images"
    fake = _FakeClient(_FakeResponse(500, {"error": {"message": leaky}}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with caplog.at_level("ERROR"):
        with pytest.raises(ValueError) as excinfo:
            _run(ai.generate_image("prompt"))

    assert str(excinfo.value) == IMAGE_GENERATION_ERROR_DETAIL
    assert "sk-or-v1" not in str(excinfo.value)
    assert "openrouter.ai" not in str(excinfo.value)
    # Full upstream detail is preserved server-side for debugging.
    assert leaky in caplog.text
    assert "500" in caplog.text


def test_generate_image_insufficient_credits_stays_distinguishable(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    fake = _FakeClient(
        _FakeResponse(402, {"error": {"message": "Insufficient credits: account balance $0.00"}})
    )
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with pytest.raises(ValueError) as excinfo:
        _run(ai.generate_image("prompt"))

    assert str(excinfo.value) == IMAGE_PROVIDER_QUOTA_DETAIL
    assert "$0.00" not in str(excinfo.value)


def test_generate_image_moderation_stays_distinguishable(monkeypatch):
    # OpenRouter moderation rejections come back as 403 with a "flagged"
    # message; either signal alone must map to the content-policy detail.
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    fake = _FakeClient(
        _FakeResponse(403, {"error": {"message": "Your input was flagged by moderation"}})
    )
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with pytest.raises(ValueError) as excinfo:
        _run(ai.generate_image("prompt"))

    assert str(excinfo.value) == IMAGE_CONTENT_POLICY_DETAIL


def test_generate_image_empty_data_raises(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    fake = _FakeClient(_FakeResponse(200, {"data": []}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with pytest.raises(ValueError, match="empty output"):
        _run(ai.generate_image("prompt"))


def _run(coro):
    import asyncio

    return asyncio.run(coro)

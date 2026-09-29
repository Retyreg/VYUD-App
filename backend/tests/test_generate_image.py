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

    with pytest.raises(ai.OpenRouterImageError, match="не удалась"):
        _run(ai.generate_image("prompt"))


def test_generate_image_no_key_raises(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", None)
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        _run(ai.generate_image("prompt"))


def test_generate_image_http_error_is_sanitized(monkeypatch, caplog):
    """The route returns str(e) of this ValueError to the client, so the raw
    OpenRouter error body must NOT be in it — it goes to the server log only."""
    import logging

    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    leaky = "insufficient credits on key sk-or-v1-abc123 (org acme-internal)"
    fake = _FakeClient(_FakeResponse(402, {"error": {"message": leaky}}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with caplog.at_level(logging.ERROR, logger="services.ai"):
        with pytest.raises(ai.OpenRouterImageError) as ei:
            _run(ai.generate_image("prompt"))

    msg = str(ei.value)
    for fragment in ("insufficient credits", "sk-or-v1-abc123", "acme-internal", "402"):
        assert fragment not in msg, f"leaked {fragment!r} into client message: {msg}"
    assert leaky in caplog.text  # full upstream detail still reaches the log


def test_generate_image_moderation_error_stays_actionable(monkeypatch):
    """Moderation refusals are the one upstream failure the user can fix
    (reword the prompt) — the client message says so, still without echoing
    the provider's own text."""
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    upstream = "Your input was flagged by moderation (category: graphic-violence)"
    fake = _FakeClient(_FakeResponse(403, {"error": {"message": upstream}}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with pytest.raises(ai.OpenRouterImageError, match="модерацией") as ei:
        _run(ai.generate_image("prompt"))
    assert "flagged" not in str(ei.value)


def test_generate_image_provider_credits_exhausted_stays_actionable(monkeypatch):
    """Exhausted OpenRouter credits (402) are the other actionable case: the
    outage is on our side and retrying won't help, so the message must be
    distinguishable from the generic one — still without upstream text."""
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    upstream = "Insufficient credits: key sk-or-v1-abc123 balance $0.00"
    fake = _FakeClient(_FakeResponse(402, {"error": {"message": upstream}}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with pytest.raises(ai.OpenRouterImageError, match="исчерпан лимит") as ei:
        _run(ai.generate_image("prompt"))
    assert "sk-or-v1" not in str(ei.value)
    assert "$0.00" not in str(ei.value)
    assert "graphic-violence" not in str(ei.value)


def test_generate_image_empty_data_raises(monkeypatch):
    monkeypatch.setattr(ai, "OPENROUTER_API_KEY", "sk-or-test")
    fake = _FakeClient(_FakeResponse(200, {"data": []}))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda *a, **k: fake)

    with pytest.raises(ai.OpenRouterImageError, match="не удалась"):
        _run(ai.generate_image("prompt"))


def _run(coro):
    import asyncio

    return asyncio.run(coro)

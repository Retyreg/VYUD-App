"""Centralised, client-safe API error helpers.

Raw upstream error bodies must never reach API clients. They leak internals
that help an attacker and occasionally a secret:

  * Supabase/PostgREST responses (``e.response.text``) carry table and column
    names, constraint names and ``PGRST`` hints — a map of the schema.
  * Bare exception strings (``str(e)``) from httpx can embed the request URL,
    and some upstream URLs (e.g. the VK API) carry an ``access_token`` query
    param — i.e. a live credential.

Endpoints already log the full error server-side; they must return one of the
generic messages below to the client instead of the raw text. ``register_
exception_handlers`` installs a final backstop so that *any* exception which
escapes a route unhandled still yields a controlled body (and a logged
traceback) rather than FastAPI's default.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

# Generic, client-safe messages (Russian — matches the product UI).
INTERNAL_ERROR_DETAIL = "Внутренняя ошибка сервера. Попробуйте позже."
UPSTREAM_ERROR_DETAIL = "Сервис временно недоступен. Попробуйте позже."

# Image generation (OpenRouter). Only the two user-actionable upstream
# failures stay distinguishable; every other upstream error collapses into
# the generic message so no raw provider text reaches the client.
IMAGE_GENERATION_ERROR_DETAIL = "Не удалось сгенерировать изображение. Попробуйте позже."
IMAGE_CONTENT_POLICY_DETAIL = (
    "Модель отклонила запрос по политике контента. Переформулируйте промт."
)
IMAGE_PROVIDER_QUOTA_DETAIL = (
    "Генерация изображений временно недоступна: исчерпан лимит провайдера. Попробуйте позже."
)


def register_exception_handlers(app: FastAPI) -> None:
    """Install a catch-all handler for exceptions that escape a route.

    ``HTTPException`` is *not* affected: FastAPI registers its own handler for
    it, which is more specific and wins the lookup, so the controlled 4xx
    messages (and the upsell payloads in the billing/limits code) pass through
    untouched. This handler only fires for genuinely unhandled exceptions —
    the ones FastAPI would otherwise turn into a bare 500 — guaranteeing the
    body is our message and the full traceback reaches the logs.
    """

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):  # noqa: ANN202
        logger.exception(
            "Unhandled error on %s %s", request.method, request.url.path
        )
        return JSONResponse(
            status_code=500, content={"detail": INTERNAL_ERROR_DETAIL}
        )

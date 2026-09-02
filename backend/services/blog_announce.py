"""Черновики анонсов в соцсети после выхода статьи в блоге.

Именно черновики, а не автопост: анонс — это отдельный текст со своей
интонацией под каждую площадку, и отправлять его без глаз автора незачем.
Publisher готовит заготовку с лидом и ссылкой, автор правит и отправляет сам.
"""

import logging
import os
import re
from typing import Any, Optional

import httpx

from services.markdown_text import markdown_to_plain_text

logger = logging.getLogger(__name__)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

_TIMEOUT = httpx.Timeout(20.0, connect=10.0)

# Лид обрезаем, чтобы черновик оставался заготовкой на пару абзацев, а не
# копией статьи целиком. По границе слова и только если реально длиннее.
_LEAD_MAX_CHARS = 400

_HEADING_LINE_RE = re.compile(r"^\s{0,3}#{1,6}\s+.*$", re.M)


def build_announcement(lead: str, article_url: str) -> str:
    """Текст анонса: лид, пустая строка, полный URL отдельной строкой.

    Ссылка выносится вниз и печатается целиком — в Telegram, VK и LinkedIn
    инлайновая markdown-ссылка либо не работает, либо видна как разметка.
    """
    lead = (lead or "").strip()
    return f"{lead}\n\n{article_url}".strip()


def make_lead(post: dict, meta: dict) -> str:
    """Что сказать про статью: явный лид автора, иначе excerpt, иначе начало текста."""
    explicit = (meta.get("announce_lead") or meta.get("excerpt") or "").strip()
    if explicit:
        return explicit

    # Заголовки выкидываем до конвертации: первым абзацем статьи почти всегда
    # идёт её же H1/H2, а «Как я перестал бояться evals» в качестве лида под
    # ссылкой на статью с тем же названием — это сказать дважды одно и то же.
    body = _HEADING_LINE_RE.sub("", post.get("content") or "")
    plain = markdown_to_plain_text(body)
    first_paragraph = next((p.strip() for p in plain.split("\n\n") if p.strip()), "")
    if len(first_paragraph) <= _LEAD_MAX_CHARS:
        return first_paragraph
    return first_paragraph[:_LEAD_MAX_CHARS].rsplit(" ", 1)[0] + "…"


def _service_headers() -> dict[str, str]:
    return {
        "apikey": SUPABASE_SERVICE_KEY or "",
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY or ''}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


async def create_announcement_drafts(post: dict, article_url: str) -> list[str]:
    """Создать черновики анонсов для каналов, выбранных при публикации.

    Best-effort по устройству: статья к этому моменту уже опубликована и
    записана как published, и ни одна ошибка здесь не должна это отменять.
    Возвращает id созданных черновиков — пустой список означает «нечего было
    создавать» либо «не получилось», и то и другое не повод падать.
    """
    meta = post.get("blog_meta") or {}
    account_ids = [a for a in (meta.get("announce_account_ids") or []) if a]
    if not account_ids:
        return []

    lead = make_lead(post, meta)
    content = build_announcement(lead, article_url)

    try:
        accounts = await _fetch_accounts(account_ids)
    except Exception as e:
        logger.error("Анонсы: не удалось прочитать аккаунты %s: %s", account_ids, e)
        return []

    if not accounts:
        logger.warning("Анонсы: ни один из аккаунтов %s не найден", account_ids)
        return []

    rows: list[dict[str, Any]] = []
    for account in accounts:
        if account.get("platform") == "blog":
            # Анонсировать блог в блоге — это вторая копия той же статьи.
            continue
        row: dict[str, Any] = {
            "content": content,
            "platform": account.get("platform"),
            "account_id": account.get("id"),
            "status": "draft",
            "user_id": post.get("user_id"),
        }
        # Обложку статьи тащим в анонс: без картинки пост в соцсети выглядит
        # заметно хуже, а Instagram текстовый вообще не примет.
        if post.get("image_url"):
            row["image_url"] = post["image_url"]
        rows.append(row)

    if not rows:
        return []

    try:
        created = await _insert_drafts(rows)
    except Exception as e:
        logger.error("Анонсы: не удалось создать черновики: %s", e)
        return []

    logger.info(
        "Анонсы: создано черновиков — %d (%s)",
        len(created),
        ", ".join(sorted({r["platform"] for r in rows if r.get("platform")})),
    )
    return created


async def _fetch_accounts(account_ids: list[str]) -> list[dict]:
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={
                "id": f"in.({','.join(account_ids)})",
                "select": "id,platform,name,is_active",
            },
        )
    resp.raise_for_status()
    return [a for a in resp.json() if a.get("is_active", True)]


async def _insert_drafts(rows: list[dict]) -> list[str]:
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.post(
            f"{SUPABASE_URL}/rest/v1/posts",
            headers=_service_headers(),
            json=rows,
        )
    if not resp.is_success:
        raise RuntimeError(f"{resp.status_code} {resp.text[:300]}")
    return [r.get("id") for r in resp.json()]

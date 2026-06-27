"""AI router — multi-provider LLM content generation."""

import json
import os
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from services.ai import AVAILABLE_MODELS, generate_text, generate_text_with_meta, AllProvidersFailedError, _PROVIDER_MAP
from routers.api_keys import get_user_keys_for_request
from services.prompt_renderer import render_prompt
from payments.auth import get_current_user_id
from payments.credits_config import CREDIT_COSTS, monetization_enabled
from payments.deps import _packages_payload
from errors import INTERNAL_ERROR_DETAIL

logger = logging.getLogger(__name__)
router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")


# ─── Монетизация: списываем кредиты только если генерим на НАШИХ ключах ────────
# Если у юзера есть свой ключ (BYOK) под провайдера модели — генерация бесплатна.
# Иначе (генерим на наших ключах) и при включённой монетизации — списываем кредиты
# ДО генерации (402, если не хватает) и возвращаем при ошибке.

async def _charge_or_402(request: Request, authorization, model, user_keys, *, reason, cost):
    """Charge up front when generating on OUR keys. Returns (user_id, cost, reason)
    for refund, or (None, 0, reason) when not charged (monetization off OR BYOK key)."""
    provider = _PROVIDER_MAP.get(model)
    using_own_key = bool(user_keys and provider and user_keys.get(provider))
    if not monetization_enabled() or using_own_key:
        return (None, 0, reason)
    user_id = await get_current_user_id(authorization)  # 401 if missing/invalid JWT
    new_balance = await request.app.state.credits.consume(user_id, cost, reason=reason)
    if new_balance < 0:
        raise HTTPException(
            status_code=402,
            detail={"error": "insufficient_credits", "needed": cost, "action": reason,
                    "packages": _packages_payload()},
        )
    return (user_id, cost, reason)


async def _refund(request: Request, charge) -> None:
    """Return a prior _charge_or_402 charge to the user (no-op if not charged)."""
    user_id, cost, reason = charge
    if user_id is not None and cost:
        try:
            await request.app.state.credits.add(user_id, cost, reason=f"refund:{reason}")
        except Exception as refund_err:
            # Never swallow a failed refund — the user paid but got nothing.
            # Log loudly so it can be reconciled manually.
            logger.critical(
                "Refund FAILED for user %s (%s credits, action=%s) — credits lost: %s",
                user_id, cost, reason, refund_err,
            )


async def _gen_or_refund(request: Request, charge, **kwargs):
    """Run generate_text_with_meta; refund the prior charge if generation raises."""
    try:
        return await generate_text_with_meta(**kwargs)
    except Exception:
        await _refund(request, charge)
        raise

async def _resolve_author_style(author_style_id: str, authorization: Optional[str] = None) -> str:
    """Fetch author_style prompt text from DB by id, scoped to the caller.

    Only a shared system style or the user's own style is resolvable, so one
    user can't pull another user's saved author style by guessing its id.
    """
    if not author_style_id or not SUPABASE_URL:
        return ""
    try:
        user_id = await get_current_user_id(authorization)
    except HTTPException:
        return ""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/prompts",
                headers={"apikey": SUPABASE_SERVICE_KEY, "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}"},
                params={
                    "id": f"eq.{author_style_id}",
                    "or": f"(is_system.eq.true,user_id.eq.{user_id})",
                    "select": "content", "limit": "1",
                },
            )
        data = resp.json()
        return data[0]["content"] if data else ""
    except Exception:
        return ""


# ─── Платформо-специфичные конфигурации ───────────────────────────────────────

PLATFORM_CONFIGS = {
    "telegram": {
        "optimal":  "700–1200 символов",
        "structure": (
            "Структура: жирный заголовок (1 строка) → цепляющее первое предложение → "
            "основной текст с пустыми строками между абзацами → призыв к действию. "
            "Используй **жирный** для ключевых слов. "
            "3–5 эмодзи равномерно по тексту, не в конце кучей. "
            "Хэштеги — только если тема требует, не больше 3."
        ),
        "length_guides": {
            "short":  "300–500 символов. 1 ёмкий абзац.",
            "medium": "700–1200 символов. 2–3 абзаца с чёткой структурой.",
            "long":   "1300–1800 символов. Заголовок + 3–4 абзаца + CTA.",
        },
    },
    "linkedin": {
        "optimal":  "900–1300 символов",
        "structure": (
            "Структура: сильная первая строка без воды — она видна до кнопки 'ещё' → "
            "пустая строка → 3–5 коротких абзацев по 1–3 строки → "
            "инсайт или вывод → вопрос или CTA для комментариев. "
            "Без markdown-bold. Переносы строк для читаемости. "
            "3–5 хэштегов в самом конце."
        ),
        "length_guides": {
            "short":  "500–700 символов. Хук + 2 абзаца + CTA.",
            "medium": "900–1200 символов. Хук + 4 коротких абзаца + вопрос.",
            "long":   "1200–1800 символов. История: ситуация → инсайт → урок → CTA.",
        },
    },
    "vk": {
        "optimal":  "500–1000 символов",
        "structure": (
            "Структура: цепляющая первая строка (видна в ленте до кнопки 'читать далее') → "
            "основной текст короткими абзацами → эмодзи как маркеры разделов → "
            "вопрос или CTA в конце. "
            "Первые 280 символов критичны — они видны до обрезки. "
            "Эмодзи как визуальные разделители между блоками."
        ),
        "length_guides": {
            "short":  "300–500 символов. Ёмко, shareability.",
            "medium": "600–900 символов. Суть + контекст + CTA.",
            "long":   "900–1400 символов. Детально с примерами, структура через эмодзи.",
        },
    },
    "instagram": {
        "optimal":  "400–1000 символов",
        "structure": (
            "Структура: первая строка — цепляющий хук (видна в ленте до 'ещё') → "
            "основной текст короткими абзацами с пустыми строками → "
            "эмодзи как акценты → CTA (сохрани/поделись/комментарий). "
            "Подпись дополняет картинку, а не дублирует её. "
            "5–10 релевантных хэштегов в конце или первом комментарии."
        ),
        "length_guides": {
            "short":  "150–400 символов. Хук + 1 мысль + CTA.",
            "medium": "500–900 символов. Хук + 2–3 абзаца + хэштеги.",
            "long":   "1000–1500 символов. Мини-история + ценность + CTA + хэштеги.",
        },
    },
}

TONE_DESCRIPTIONS = {
    "professional":  "профессиональный, экспертный, но не сухой",
    "casual":        "разговорный, дружелюбный, как будто пишешь другу",
    "funny":         "с юмором, лёгкий, с самоиронией где уместно",
    "motivational":  "вдохновляющий, энергичный, заряжающий на действие",
    "educational":   "обучающий, структурированный, с примерами и объяснениями",
}

LANGUAGE_NAMES = {
    "ru": "русском",
    "en": "английском",
}

def get_platform_config(platform: str) -> Dict:
    return PLATFORM_CONFIGS.get(platform.lower(), PLATFORM_CONFIGS["telegram"])


# ─── Модели запросов ──────────────────────────────────────────────────────────

class GeneratePostRequest(BaseModel):
    topic: str
    platform: str = "telegram"
    model: str = "llama-3.3-70b-versatile"
    prompt_template: Optional[str] = None
    prompt_id: Optional[str] = None
    tone: Optional[str] = "professional"
    length: Optional[str] = "medium"
    language: Optional[str] = "ru"
    context: Optional[str] = None
    audience: Optional[str] = None
    goal: Optional[str] = None
    author_style_id: Optional[str] = None
    examples: Optional[str] = None

class RefineRequest(BaseModel):
    current_text: str
    instruction: str
    platform: str = "telegram"
    language: str = "ru"
    model: str = "llama-3.3-70b-versatile"


class ExpandPlanItemRequest(BaseModel):
    day: int
    weekday: Optional[str] = None
    format: Optional[str] = None
    topic: str
    hook: Optional[str] = None
    outline: Optional[List[str]] = None
    cta: Optional[str] = None
    hashtags: Optional[List[str]] = None
    platform: str = "telegram"
    language: str = "ru"
    model: str = "llama-3.3-70b-versatile"
    author_style_id: Optional[str] = None
    audience: Optional[str] = None
    goal: Optional[str] = "share_insight"


REFINEMENT_PRESETS = {
    "shorter": "Сократи пост в 1.5-2 раза. Сохрани главную мысль и конкретику. Убери воду.",
    "sharper": "Сделай пост острее: добавь чёткую позицию автора, контраргумент, более жёсткие формулировки. Без сглаживаний.",
    "no_cliches": "Убери все AI-штампы, канцеляризмы и клише. Перепиши плоские фразы живым языком. Сохрани смысл.",
    "more_concrete": "Добавь больше конкретики: цифры, имена, суммы, сроки. Если их нет в тексте — пометь [УТОЧНИТЬ].",
    "softer": "Смягчи тон: убери резкость, добавь оговорки. Сохрани структуру и смысл.",
    "more_emotional": "Добавь больше эмоций и личной истории. Используй 'я', 'мы'. Сохрани факты.",
}


class ContentPlanRequest(BaseModel):
    topic: str
    platform: str = "telegram"
    model: str = "llama-3.3-70b-versatile"
    days: int = 7
    posts_per_day: int = 1
    tone: Optional[str] = "professional"
    language: Optional[str] = "ru"
    context: Optional[str] = None
    audience: Optional[str] = None
    goal: Optional[str] = None
    author_style_id: Optional[str] = None
    examples: Optional[str] = None


# ─── Эндпоинты ────────────────────────────────────────────────────────────────

@router.get("/models", response_model=List[Dict[str, Any]])
async def list_models():
    return AVAILABLE_MODELS


@router.post("/generate-post")
async def generate_post(req: GeneratePostRequest, request: Request, authorization: str | None = Header(default=None)):
    """Generate a social media post using the specified LLM."""
    cfg = get_platform_config(req.platform)
    length_guide = cfg["length_guides"].get(req.length or "medium", cfg["length_guides"]["medium"])
    tone_desc = TONE_DESCRIPTIONS.get(req.tone or "professional", req.tone or "professional")
    lang_name = LANGUAGE_NAMES.get(req.language or "ru", req.language or "ru")

    author_style_text = await _resolve_author_style(req.author_style_id or "", authorization)

    template_vars = {
        "topic":        req.topic,
        "platform":     req.platform,
        "language":     lang_name,
        "tone":         tone_desc,
        "max_chars":    length_guide,
        "length":       length_guide,
        "context":      req.context or "",
        "audience":     req.audience or "",
        "goal":         req.goal or "",
        "author_style": author_style_text,
        "examples":     req.examples or "",
    }

    if req.prompt_template:
        prompt = render_prompt(req.prompt_template, template_vars)
    else:
        prompt = (
            f"Напиши пост для {req.platform} на тему: {req.topic}\n\n"
            f"Язык поста: {lang_name}\n"
            f"Тон: {tone_desc}\n"
            f"Целевой объём: {length_guide}\n\n"
            f"Правила форматирования:\n{cfg['structure']}\n\n"
            "Напиши только сам пост. Без вступлений типа 'Вот ваш пост:'. "
            "Без пояснений. Только текст поста."
        )

    system = (
        f"Ты — опытный SMM-специалист и копирайтер для {req.platform} с 10+ годами опыта. "
        f"Ты знаешь, что работает в {req.platform} и как писать тексты, которые читают до конца. "
        "Ты никогда не пишешь шаблонный AI-контент — каждый пост звучит живо и по-человечески. "
        "Отвечай ТОЛЬКО текстом поста, без каких-либо пояснений."
    )

    user_keys = await get_user_keys_for_request(authorization)
    _ch = await _charge_or_402(request, authorization, req.model, user_keys,
                               reason="ai_generate", cost=CREDIT_COSTS["ai_generate"])
    try:
        text, meta = await _gen_or_refund(request, _ch, prompt=prompt, model=req.model, system=system, user_keys=user_keys)
        return {
            "content": text,
            "model": req.model,
            "platform": req.platform,
            "prompt_id": req.prompt_id,
            **meta,
        }
    except AllProvidersFailedError as e:
        logger.error("All AI providers failed: %s", e)
        raise HTTPException(
            status_code=503,
            detail="Все AI провайдеры недоступны. Проверьте баланс и ключи.",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("AI generation error: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


async def _fetch_content_plan_prompt() -> str:
    """Fetch the active system content_plan prompt template from Supabase."""
    if not SUPABASE_URL:
        return ""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/prompts",
                headers={"apikey": SUPABASE_SERVICE_KEY, "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}"},
                params={"type": "eq.content_plan", "is_system": "eq.true", "select": "content", "limit": "1", "order": "created_at.desc"},
            )
        data = resp.json()
        return data[0]["content"] if data else ""
    except Exception:
        return ""


@router.post("/content-plan")
async def generate_content_plan(req: ContentPlanRequest, request: Request, authorization: str | None = Header(default=None)):
    """Generate a 7-day content plan using the system prompt from DB."""
    author_style_text = await _resolve_author_style(req.author_style_id or "", authorization)
    template = await _fetch_content_plan_prompt()

    variables = {
        "topic": req.topic,
        "platform": req.platform or "telegram",
        "language": req.language or "ru",
        "context": req.context or "",
        "audience": req.audience or "",
        "author_style": author_style_text,
        "goal": req.goal or "content_plan",
        "tone": req.tone or "professional",
        "max_chars": "1000",
        "length": "medium",
        "examples": "",
    }

    if template:
        prompt = render_prompt(template, variables)
    else:
        # Fallback if DB prompt not found
        prompt = (
            f"Создай контент-план на 7 дней для {req.platform} на тему: {req.topic}." + chr(10) +
            "Верни строго валидный JSON: {" + chr(34) + "plan" + chr(34) + ": [...7 объектов...], " +
            chr(34) + "week_summary" + chr(34) + ": " + chr(34) + "..." + chr(34) + "}." + chr(10) +
            "Поля каждого объекта: day, weekday, format, topic, hook, outline, cta, hashtags."
        )

    system = (
        "Ты — контент-стратег. Возвращаешь ТОЛЬКО валидный JSON без markdown-обёрток. "
        "Ответ начинается с { и заканчивается }."
    )

    user_keys = await get_user_keys_for_request(authorization)
    _ch = await _charge_or_402(request, authorization, req.model, user_keys,
                               reason="content_plan", cost=CREDIT_COSTS["content_plan_day"] * (req.days or 7))
    try:
        text, plan_meta = await _gen_or_refund(request, _ch, prompt=prompt, model=req.model, system=system, user_keys=user_keys)

        clean = text.strip()
        if clean.startswith("```"):
            clean = clean.split(chr(10), 1)[-1]
            clean = clean.rsplit("```", 1)[0].strip()
        # Trim anything before first { and after last }
        start = clean.find("{")
        end = clean.rfind("}") + 1
        if start >= 0 and end > start:
            clean = clean[start:end]

        try:
            parsed = json.loads(clean)
            plan = parsed.get("plan", parsed) if isinstance(parsed, dict) else parsed
            week_summary = parsed.get("week_summary", "") if isinstance(parsed, dict) else ""
            is_json = True
        except json.JSONDecodeError:
            plan = text
            week_summary = ""
            is_json = False

        return {
            "plan": plan,
            "week_summary": week_summary,
            "is_json": is_json,
            "topic": req.topic,
            "days": 7,
            "model": req.model,
            **plan_meta,
        }
    except AllProvidersFailedError as e:
        logger.error("All AI providers failed: %s", e)
        raise HTTPException(
            status_code=503,
            detail="Все AI провайдеры недоступны. Проверьте баланс и ключи.",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Content plan generation error: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


class GenerateImageRequest(BaseModel):
    prompt: str
    platform: str = "telegram"
    size: str = "1024x1024"


@router.post("/generate-image")
async def generate_image_endpoint(
    req: GenerateImageRequest, request: Request, authorization: str | None = Header(default=None)
):
    """Generate via DALL-E 3 then persist to Supabase Storage (DALL-E URLs expire ~1h).

    Requires a valid session and charges credits up front — DALL-E runs on our
    OpenAI key, so leaving this open invited unbounded billing/storage abuse.
    """
    from services.ai import generate_image
    import uuid

    # 401 if no session; 402 if out of credits. DALL-E isn't BYOK-mapped, so this
    # always charges when monetization is on. Refunded below if generation fails.
    user_keys = await get_user_keys_for_request(authorization)
    charge = await _charge_or_402(
        request, authorization, "dall-e-3", user_keys, reason="image", cost=CREDIT_COSTS["image"]
    )

    size_map = {
        "telegram": "1024x1024",
        "linkedin": "1792x1024",
        "vk": "1024x1024",
    }
    size = size_map.get(req.platform, "1024x1024") if req.size == "auto" else req.size

    try:
        # 1. Generate via DALL-E
        temp_url = await generate_image(req.prompt, size=size)

        # 2. Download bytes (DALL-E URL is valid only ~1h)
        import httpx
        async with httpx.AsyncClient(timeout=60.0) as client:
            img_resp = await client.get(temp_url)
            img_resp.raise_for_status()
            img_bytes = img_resp.content
            content_type = img_resp.headers.get("content-type", "image/png")

        # 3. Upload to Supabase Storage (permanent)
        ext = "png" if "png" in content_type else "jpg"
        filename = f"dalle_{uuid.uuid4()}.{ext}"
        bucket = "post-media"

        async with httpx.AsyncClient(timeout=30.0) as client:
            up_resp = await client.post(
                f"{SUPABASE_URL}/storage/v1/object/{bucket}/{filename}",
                headers={
                    "apikey": SUPABASE_SERVICE_KEY,
                    "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
                    "Content-Type": content_type,
                    "x-upsert": "false",
                },
                content=img_bytes,
            )
        if not up_resp.is_success:
            logger.error("DALL-E storage upload failed: %s %s", up_resp.status_code, up_resp.text)
            # Fall back to temp URL — caller still gets something
            return {"url": temp_url, "prompt": req.prompt, "persistent": False}

        permanent_url = f"{SUPABASE_URL}/storage/v1/object/public/{bucket}/{filename}"
        logger.info("DALL-E persisted: %s (%d bytes)", filename, len(img_bytes))
        return {"url": permanent_url, "prompt": req.prompt, "persistent": True}

    except ValueError as e:
        await _refund(request, charge)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await _refund(request, charge)
        logger.error("Image generation error: %s", e)
        raise HTTPException(status_code=500, detail="Image generation failed")


@router.post("/refine-post")
async def refine_post(req: RefineRequest, request: Request, authorization: str | None = Header(default=None)):
    """Refine an existing post text based on user instruction or preset."""
    if not req.current_text.strip():
        raise HTTPException(status_code=400, detail="current_text required")

    # Resolve preset → instruction
    instruction = REFINEMENT_PRESETS.get(req.instruction, req.instruction).strip()
    if not instruction:
        raise HTTPException(status_code=400, detail="instruction required")

    prompt = (
        f"Вот пост для платформы {req.platform}:\n\n"
        f"{req.current_text}\n\n"
        f"---\n\n"
        f"ЗАДАЧА: {instruction}\n\n"
        f"ВЫДАЙ только переработанный текст поста, без пояснений, без markdown-обёртки."
    )

    system = (
        f"Ты опытный редактор постов в {req.platform}. "
        f"Перерабатываешь существующий текст по инструкции пользователя. "
        f"Сохраняешь главную мысль автора, но улучшаешь форму. "
        f"Пишешь на {req.language} языке."
    )

    user_keys = await get_user_keys_for_request(authorization)
    _ch = await _charge_or_402(request, authorization, req.model, user_keys,
                               reason="refine", cost=CREDIT_COSTS["ai_generate"])
    try:
        text, meta = await _gen_or_refund(request, _ch, prompt=prompt, model=req.model, system=system, user_keys=user_keys)
        return {
            "content": text,
            "platform": req.platform,
            "instruction": instruction,
            **meta,
        }
    except AllProvidersFailedError as e:
        logger.error("All AI providers failed: %s", e)
        raise HTTPException(
            status_code=503,
            detail="Все AI провайдеры недоступны. Попробуйте позже.",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Refine error: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/expand-plan-item")
async def expand_plan_item(req: ExpandPlanItemRequest, request: Request, authorization: str | None = Header(default=None)):
    """Generate a full post text from a content plan item (PR14)."""
    if not req.topic.strip():
        raise HTTPException(status_code=400, detail="topic required")

    # Build context from the plan item structure
    context_parts: List[str] = []
    if req.hook:
        context_parts.append(f"Хук (первая фраза): {req.hook}")
    if req.outline:
        context_parts.append("План поста:\n" + "\n".join(f"— {p}" for p in req.outline))
    if req.cta:
        context_parts.append(f"CTA: {req.cta}")
    if req.hashtags:
        context_parts.append("Хэштеги: " + " ".join(req.hashtags))
    context_block = "\n\n".join(context_parts) if context_parts else ""

    # Reuse the system prompt for posts: pick from DB by platform×goal
    template = await _fetch_system_post_prompt(req.platform, req.goal or "share_insight")
    author_style_text = await _resolve_author_style(req.author_style_id or "", authorization)

    variables = {
        "topic": req.topic,
        "platform": req.platform,
        "language": req.language,
        "context": context_block,
        "audience": req.audience or "",
        "author_style": author_style_text,
        "goal": req.goal or "share_insight",
        "tone": "professional",
        "max_chars": "1200",
        "length": "medium",
        "examples": "",
    }

    if template:
        prompt = render_prompt(template, variables)
    else:
        # Fallback: minimal prompt
        prompt = (
            f"Напиши пост для {req.platform} на тему: {req.topic}.\n\n{context_block}"
        )

    system = (
        f"Ты опытный SMM-копирайтер для {req.platform}. "
        f"Пишешь живые посты, без AI-штампов. Ответ — только текст поста."
    )

    user_keys = await get_user_keys_for_request(authorization)
    _ch = await _charge_or_402(request, authorization, req.model, user_keys,
                               reason="expand_plan", cost=CREDIT_COSTS["ai_generate"])
    try:
        text, meta = await _gen_or_refund(request, _ch, prompt=prompt, model=req.model, system=system, user_keys=user_keys)
        return {
            "content": text,
            "platform": req.platform,
            "day": req.day,
            **meta,
        }
    except AllProvidersFailedError as e:
        logger.error("All AI providers failed: %s", e)
        raise HTTPException(
            status_code=503,
            detail="Все AI провайдеры недоступны. Попробуйте позже.",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Expand plan item error: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


async def _fetch_system_post_prompt(platform: str, goal: str) -> str:
    """Fetch a system post prompt by platform×goal (with fallback to platform=all)."""
    if not SUPABASE_URL:
        return ""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # Try exact match first
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/prompts",
                headers={"apikey": SUPABASE_SERVICE_KEY, "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}"},
                params={
                    "type": "eq.post", "is_system": "eq.true",
                    "platform": f"eq.{platform}", "goal": f"eq.{goal}",
                    "select": "content", "limit": "1",
                },
            )
            data = resp.json()
            if data:
                return data[0]["content"]
            # Fallback to platform=all
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/prompts",
                headers={"apikey": SUPABASE_SERVICE_KEY, "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}"},
                params={
                    "type": "eq.post", "is_system": "eq.true",
                    "platform": "eq.all", "goal": f"eq.{goal}",
                    "select": "content", "limit": "1",
                },
            )
            data = resp.json()
            return data[0]["content"] if data else ""
    except Exception:
        return ""

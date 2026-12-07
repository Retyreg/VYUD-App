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
from services import llm_verify
from payments.auth import get_current_user_id
from payments.credits_config import CREDIT_COSTS, monetization_enabled
from services.limits import check_and_consume_quota, is_internal_call
from payments.deps import _packages_payload

from errors import INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL

logger = logging.getLogger(__name__)
router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")


# ─── Монетизация: списываем кредиты только если генерим на НАШИХ ключах ────────
# Если у юзера есть свой ключ (BYOK) под провайдера модели — генерация бесплатна.
# Иначе (генерим на наших ключах) и при включённой монетизации — списываем кредиты
# ДО генерации (402, если не хватает) и возвращаем при ошибке.

async def _check_quota_or_402(
    request: Request,
    authorization: Optional[str],
    model: str,
    user_keys: Dict[str, str],
    *,
    action_type: str,
    units: int = 1,
) -> Optional[dict]:
    """
    Check quota and consume from appropriate source.
    Returns quota info dict if charged, or None if not charged (BYOK or internal).
    Raises HTTPException(402) if quota exceeded.
    """
    provider = _PROVIDER_MAP.get(model)
    if provider is None and user_keys.get("openrouter"):
        # OpenRouter-native ids (vendor/model) are not in the legacy provider
        # map — but they all route through OpenRouter, so a user's own
        # OpenRouter key covers them. Without this, BYOK users were billed/
        # gated as if they used the platform key (model_not_allowed 402).
        provider = "openrouter"
    using_own_key = bool(user_keys and provider and user_keys.get(provider))
    
    # Internal calls (scheduler, MCP, admin) bypass all limits
    if is_internal_call(authorization):
        return None
    
    if not monetization_enabled() or using_own_key:
        return None

    user_id = await get_current_user_id(authorization)
    
    try:
        quota_info = await check_and_consume_quota(
            user_id=user_id,
            action_type=action_type,
            model=model,
            units=units,
            authorization=authorization,
        )
        return quota_info
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Quota check failed: %s", e)
        raise HTTPException(status_code=500, detail="Quota check failed")


_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
_REST_AI = (SUPABASE_URL or "").rstrip("/") + "/rest/v1"

_CREDIT_FIELD_BY_ACTION = {
    "text_gen": "extra_text_credits",
    "image_gen": "extra_image_credits",
    "content_plan": "extra_plan_credits",
}


async def _charge_from_quota(
    request: Request, authorization, user_keys, *, model: str, action_type: str, units: int
):
    """Charge through the tier-quota system and build a refund tuple.

    Returns (charge, quota_info): charge is None when nothing was charged
    (BYOK key / monetization off); otherwise
    (user_id, units, action_type, model, quota_info) for _refund().
    """
    quota_info = await _check_quota_or_402(
        request, authorization, model, user_keys,
        action_type=action_type, units=units,
    )
    if quota_info is None:
        return None, None
    user_id = await get_current_user_id(authorization)
    return (user_id, units, action_type, model, quota_info), quota_info


async def _refund(request: Request, charge) -> None:
    """Refund a prior charge. Handles both charge formats:

    5-tuple (user_id, units, action_type, model, quota_info) — tier-quota
      system (_charge_from_quota): restore extra_*_credits when the charge
      came from purchased credits, or offset the 30-day subscription usage
      window with a negative ledger row.
    3-tuple (user_id, cost, reason) — legacy credits wallet (_charge_or_402).
    None — nothing was charged.
    """
    if not charge:
        return
    if len(charge) == 5:
        user_id, units, action_type, model, quota_info = charge
        try:
            source = (quota_info or {}).get("source")
            if source == "credits":
                field = _CREDIT_FIELD_BY_ACTION[action_type]
                import httpx
                async with httpx.AsyncClient(timeout=15) as client:
                    cur = await client.get(
                        _REST_AI + "/users",
                        params={"id": f"eq.{user_id}", "select": field},
                        headers={"apikey": _SERVICE_KEY, "Authorization": f"Bearer {_SERVICE_KEY}"},
                    )
                    cur.raise_for_status()
                    rows = cur.json()
                    current = (rows[0].get(field) or 0) if rows else 0
                    upd = await client.patch(
                        _REST_AI + "/users",
                        params={"id": f"eq.{user_id}"},
                        headers={"apikey": _SERVICE_KEY, "Authorization": f"Bearer {_SERVICE_KEY}",
                                 "Content-Type": "application/json"},
                        json={field: current + units},
                    )
                    upd.raise_for_status()
            else:
                from services.limits import _log_usage
                await _log_usage(user_id, action_type, model, -units, "subscription")
        except Exception as refund_err:
            # Never swallow a failed refund — the user paid but got nothing.
            logger.critical(
                "Refund FAILED for user %s (%s units, action=%s) — quota lost: %s",
                user_id, units, action_type, refund_err,
            )
        return
    # Legacy credits-wallet tuple from _charge_or_402 (image path).
    user_id, cost, reason = charge
    if user_id is not None and cost:
        try:
            await request.app.state.credits.add(user_id, cost, reason=f"refund:{reason}")
        except Exception as refund_err:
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


# One generation is one charged action, so a repair runs inside it and never
# charges again. Two is the ceiling: past that the model is not converging and
# the result goes back flagged rather than looping on the user's latency.
MAX_REPAIR_ATTEMPTS = 2


async def _generate_verified(request: Request, charge, check, *, prompt: str, **kwargs):
    """Generate → verify → repair → verify. Returns (text, meta, issues).

    `check` takes the model's text and returns a list of llm_verify.Issue.
    Hard issues trigger a repair attempt; soft ones are carried out to the
    caller as warnings. `meta["needs_review"]` is True when hard issues
    survived every attempt — the caller returns the text anyway, because a
    flawed draft the user can edit beats a 500.
    """
    text, meta = await _gen_or_refund(request, charge, prompt=prompt, **kwargs)
    issues = check(text)
    attempts = 0

    while llm_verify.hard(issues) and attempts < MAX_REPAIR_ATTEMPTS:
        attempts += 1
        logger.info(
            "Verification failed (attempt %d/%d): %s",
            attempts, MAX_REPAIR_ATTEMPTS,
            [i.code for i in llm_verify.hard(issues)],
        )
        try:
            repaired, repair_meta = await generate_text_with_meta(
                prompt=llm_verify.repair_prompt(text, issues), **kwargs
            )
        except Exception as exc:
            # The first result is already paid for and still usable — a failed
            # repair must not turn a flawed draft into a lost generation. No
            # refund here for the same reason: the user does get output.
            logger.warning("Repair attempt %d failed (%s); keeping original", attempts, exc)
            break

        repaired_issues = check(repaired)
        # Accept the repair only if it actually reduced the hard failures — a
        # model that "fixes" a preamble by truncating the post shouldn't win.
        if len(llm_verify.hard(repaired_issues)) < len(llm_verify.hard(issues)):
            text, issues = repaired, repaired_issues
            meta = {**meta, **repair_meta}
        else:
            break

    meta = {
        **meta,
        "repair_attempts": attempts,
        "needs_review": bool(llm_verify.hard(issues)),
        "warnings": llm_verify.issues_payload(issues),
    }
    return text, meta, issues

async def _fetch_prompt_content(prompt_id: str, authorization: Optional[str] = None) -> str:
    """Fetch a prompt's text from the DB by id, scoped to the caller.

    Only a shared system prompt or the user's own is resolvable, so one user
    can't pull another user's saved prompt by guessing its id. Used for both
    author styles and explicitly selected post templates.
    """
    if not prompt_id or not SUPABASE_URL:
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
                    "id": f"eq.{prompt_id}",
                    "or": f"(is_system.eq.true,user_id.eq.{user_id})",
                    "select": "content", "limit": "1",
                },
            )
        data = resp.json()
        return data[0]["content"] if data else ""
    except Exception as exc:
        logger.warning("Prompt lookup by id failed (%s) — treating as absent", exc)
        return ""


# ─── Платформо-специфичные конфигурации ───────────────────────────────────────
#
# ВНИМАНИЕ: `structure` — аварийный фоллбэк. Он применяется, только если для
# платформы×цели нет системного промта в БД. Источник истины по правилам
# оформления — промты в таблице `prompts` (снимок: prompts/_archive/).
# `length_guides` при этом используются всегда — как целевой объём в промте и
# как мягкая проверка длины в llm_verify.check_post.
#
# Эмодзи-правила были рассинхронизированы с промтами в БД (здесь «3–5», в
# промте Telegram — «0–2»); выровнено по промту, см. F3 в llm-audit-report.md.

PLATFORM_CONFIGS = {
    "telegram": {
        "optimal":  "700–1200 символов",
        "structure": (
            "Структура: жирный заголовок (1 строка) → цепляющее первое предложение → "
            "основной текст с пустыми строками между абзацами → призыв к действию. "
            "Используй **жирный** для ключевых слов. "
            "0–2 эмодзи на весь пост, функциональные. "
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


# The content-plan prompt lays out a fixed Mon–Sun week, so the endpoint always
# produces exactly this many days. Billing is derived from it rather than from
# what the caller asked for — see the note in generate_content_plan.
PLAN_DAYS = 7


class ContentPlanRequest(BaseModel):
    topic: str
    platform: str = "telegram"
    model: str = "llama-3.3-70b-versatile"
    # Accepted for backwards compatibility and IGNORED. The prompt is a fixed
    # week; honouring another length needs a different prompt, not a different
    # number here. Kept in the schema (rather than dropped) so a caller that
    # sends it gets an explicit note back instead of silence.
    days: int = PLAN_DAYS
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
    """Live OpenRouter catalog (600+ models). Featured first; legacy
    hardcoded list only as a fallback while the catalog is unavailable."""
    from services.model_catalog import get_catalog, FEATURED
    catalog = await get_catalog()
    if not catalog:
        return AVAILABLE_MODELS
    featured = [m for m in catalog if m["id"] in FEATURED]
    rest = sorted(
        [m for m in catalog if m["id"] not in FEATURED],
        key=lambda m: m["id"],
    )
    return featured + rest


@router.post("/generate-post")
async def generate_post(req: GeneratePostRequest, request: Request, authorization: str | None = Header(default=None)):
    """Generate a social media post using the specified LLM."""
    cfg = get_platform_config(req.platform)
    length_guide = cfg["length_guides"].get(req.length or "medium", cfg["length_guides"]["medium"])
    tone_desc = TONE_DESCRIPTIONS.get(req.tone or "professional", req.tone or "professional")
    lang_name = LANGUAGE_NAMES.get(req.language or "ru", req.language or "ru")

    author_style_text = await _fetch_prompt_content(req.author_style_id or "", authorization)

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

    # Resolution order, most specific first. Until now this endpoint looked
    # only at prompt_template — so whenever the client didn't inline a template
    # it silently fell through to the hardcoded string below, which contradicts
    # the curated DB prompts (see F3/F4 in llm-audit-report.md). expand-plan-item
    # already resolved server-side; both paths now agree.
    template = req.prompt_template or ""
    if not template and req.prompt_id:
        template = await _fetch_prompt_content(req.prompt_id, authorization)
    if not template:
        template = await _fetch_system_post_prompt(req.platform, req.goal or "build_audience")

    if template:
        prompt = render_prompt(template, template_vars)
    else:
        prompt = (
            f"Напиши пост для {req.platform} на тему: {req.topic}\n\n"
            f"Язык поста: {lang_name}\n"
            f"Тон: {tone_desc}\n"
            f"Целевой объём: {length_guide}\n\n"
            f"Правила форматирования:\n{cfg['structure']}\n\n"
            "Напиши только сам пост, без пояснений."
        )

    system = (
        f"Ты — опытный SMM-специалист и копирайтер для {req.platform} с 10+ годами опыта. "
        f"Ты знаешь, что работает в {req.platform} и как писать тексты, которые читают до конца. "
        "Ты никогда не пишешь шаблонный AI-контент — каждый пост звучит живо и по-человечески."
    )

    user_keys = await get_user_keys_for_request(authorization)
    charge, quota_info = await _charge_from_quota(
        request, authorization, user_keys, model=req.model,
        action_type="text_gen", units=1,
    )
    try:
        text, meta, _ = await _generate_verified(
            request, charge,
            lambda t: llm_verify.check_post(t, req.platform, length_guide),
            prompt=prompt, model=req.model, system=system, user_keys=user_keys,
        )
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
                # is_default first: selecting purely by recency meant any newly
                # seeded system content_plan prompt would silently take over
                # production (F6). Recency stays as the tie-break.
                params={"type": "eq.content_plan", "is_system": "eq.true", "select": "content",
                        "limit": "1", "order": "is_default.desc,created_at.desc"},
            )
        data = resp.json()
        return data[0]["content"] if data else ""
    except Exception as exc:
        logger.warning(
            "Content-plan prompt lookup failed (%s) — falling back to the minimal "
            "inline prompt", exc,
        )
        return ""


@router.post("/content-plan")
async def generate_content_plan(req: ContentPlanRequest, request: Request, authorization: str | None = Header(default=None)):
    """Generate a 7-day content plan using the system prompt from DB."""
    author_style_text = await _fetch_prompt_content(req.author_style_id or "", authorization)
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

    # The JSON contract is stated once, in the prompt template. Repeating it
    # here and again in the parser was triple redundancy against a weakness
    # current models don't have; structure is now enforced by check_content_plan.
    system = "Ты — контент-стратег. Возвращаешь план в виде валидного JSON."

    user_keys = await get_user_keys_for_request(authorization)
    # Charge for what this endpoint delivers, not for what was asked. The cost
    # used to be content_plan_day × req.days while the prompt produced a fixed
    # week either way, so a caller asking for 30 days paid 30 credits for 7 —
    # and `days` had no upper bound, so the overcharge was unbounded too. The
    # web UI stopped sending `days` at some point, but the MCP connector still
    # exposes it, which is where this was actually reachable.
    charge, quota_info = await _charge_from_quota(
        request, authorization, user_keys, model=req.model,
        action_type="content_plan", units=PLAN_DAYS,
    )
    expected_days = PLAN_DAYS

    def _check_plan(candidate: str) -> List[llm_verify.Issue]:
        parsed, parse_issue = llm_verify.parse_plan(candidate)
        if parse_issue:
            return [parse_issue]
        return llm_verify.check_content_plan(parsed, expected_days)

    try:
        text, plan_meta, _ = await _generate_verified(
            request, charge, _check_plan,
            prompt=prompt, model=req.model, system=system, user_keys=user_keys,
            json_mode=True,
        )

        # Parse the text we're actually returning rather than caching whatever
        # the check closure last saw: _generate_verified keeps the ORIGINAL
        # output when a repair doesn't improve on it, so a cached parse would
        # describe the rejected repair while the warnings describe the original.
        # parse_plan is pure and costs nothing to repeat.
        parsed, _parse_issue = llm_verify.parse_plan(text)
        if parsed is None:
            # Unparseable after every repair attempt. Hand back the raw text so
            # the user still sees something, flagged via needs_review in meta.
            plan, week_summary, is_json = text, "", False
        else:
            plan = parsed.get("plan", parsed) if isinstance(parsed, dict) else parsed
            week_summary = parsed.get("week_summary", "") if isinstance(parsed, dict) else ""
            is_json = True

        # Say so when the caller asked for something this endpoint doesn't
        # honour. Silently returning 7 days to someone who asked for 30 is how
        # the billing bug stayed invisible; an MCP agent in particular has no
        # other way to notice.
        ignored: List[str] = []
        if req.days != PLAN_DAYS:
            ignored.append(f"days={req.days}")
        if req.posts_per_day != 1:
            ignored.append(f"posts_per_day={req.posts_per_day}")
        if ignored:
            logger.info("Content plan ignored params: %s", ", ".join(ignored))

        return {
            "plan": plan,
            "week_summary": week_summary,
            "is_json": is_json,
            "topic": req.topic,
            "days": expected_days,
            **({"note": (
                f"Проигнорировано: {', '.join(ignored)}. Этот эндпоинт всегда "
                f"возвращает неделю из {PLAN_DAYS} дней и списывает кредиты "
                f"за {PLAN_DAYS} дней."
            )} if ignored else {}),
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
    """Generate via OpenRouter (FLUX / Gemini image models), then persist to Supabase Storage.

    Requires a valid session and charges credits up front — generation runs on
    our OpenRouter key, so leaving this open invited unbounded billing/storage
    abuse.
    """
    from services.ai import generate_image
    import uuid

    # 401 if no session; 402 if out of credits. Image gen isn't BYOK-mapped, so
    # this always charges when monetization is on. Refunded below if it fails.
    user_keys = await get_user_keys_for_request(authorization)
    charge = await _charge_or_402(
        request, authorization, "openrouter-image", user_keys, reason="image", cost=CREDIT_COSTS["image"]
    )

    # Aspect ratio rather than pixel dimensions.
    aspect_map = {
        "telegram": "1:1",
        "linkedin": "16:9",
        "vk": "1:1",
        "instagram": "1:1",
    }
    aspect = aspect_map.get(req.platform, "1:1")

    try:
        # 1. Generate via OpenRouter (returns raw bytes, not a short-lived URL).
        img_bytes, content_type = await generate_image(req.prompt, aspect_ratio=aspect)

        # 2. Upload to Supabase Storage (permanent).
        ext = "png" if "png" in content_type else "jpg"
        filename = f"openrouter_{uuid.uuid4()}.{ext}"
        bucket = "post-media"

        import httpx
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
            logger.error("OpenRouter image storage upload failed: %s %s", up_resp.status_code, up_resp.text)
            raise HTTPException(status_code=502, detail=UPSTREAM_ERROR_DETAIL)

        permanent_url = f"{SUPABASE_URL}/storage/v1/object/public/{bucket}/{filename}"
        logger.info("OpenRouter image persisted: %s (%d bytes)", filename, len(img_bytes))
        return {"url": permanent_url, "prompt": req.prompt, "persistent": True}

    except HTTPException:
        await _refund(request, charge)
        raise
    except ValueError as e:
        # Client-safe by contract: every ValueError generate_image raises
        # carries a fixed, curated message (OpenRouterImageError for upstream/
        # response failures); diagnostic detail stays in the server log only.
        await _refund(request, charge)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await _refund(request, charge)
        logger.error("Image generation error: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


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
        f"ВЫДАЙ переработанный текст поста."
    )

    system = (
        f"Ты опытный редактор постов в {req.platform}. "
        f"Перерабатываешь существующий текст по инструкции пользователя. "
        f"Сохраняешь главную мысль автора, но улучшаешь форму. "
        f"Пишешь на {req.language} языке."
    )

    user_keys = await get_user_keys_for_request(authorization)
    charge, quota_info = await _charge_from_quota(
        request, authorization, user_keys, model=req.model,
        action_type="text_gen", units=1,
    )
    try:
        text, meta, _ = await _generate_verified(
            request, charge,
            lambda t: llm_verify.check_post(t, req.platform),
            prompt=prompt, model=req.model, system=system, user_keys=user_keys,
        )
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
    author_style_text = await _fetch_prompt_content(req.author_style_id or "", authorization)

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
        f"Пишешь живые посты, без AI-штампов."
    )

    user_keys = await get_user_keys_for_request(authorization)
    charge, quota_info = await _charge_from_quota(
        request, authorization, user_keys, model=req.model,
        action_type="text_gen", units=1,
    )
    try:
        text, meta, _ = await _generate_verified(
            request, charge,
            lambda t: llm_verify.check_post(t, req.platform),
            prompt=prompt, model=req.model, system=system, user_keys=user_keys,
        )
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
                    # limit=1 without order made the pick arbitrary when more
                    # than one system prompt matched platform×goal (F7).
                    "order": "is_default.desc,created_at.desc",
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
                    "order": "is_default.desc,created_at.desc",
                },
            )
            data = resp.json()
            return data[0]["content"] if data else ""
    except Exception as exc:
        logger.warning(
            "System post prompt lookup failed for %s/%s (%s) — falling back to the "
            "hardcoded prompt; generation continues with different formatting rules",
            platform, goal, exc,
        )
        return ""

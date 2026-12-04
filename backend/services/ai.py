"""Multi-provider AI client with auto-fallback and OpenRouter support."""

import asyncio
import base64
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger(__name__)

from services.model_catalog import catalog_entry as _or_catalog_entry

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
GOOGLE_AI_API_KEY = os.getenv("GOOGLE_AI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

# NOTE: Model IDs must be kept in sync with provider releases.
#   OpenAI: https://platform.openai.com/docs/models
#   Anthropic: https://docs.anthropic.com/en/docs/about-claude/models
#   Google AI: https://ai.google.dev/gemini-api/docs/models/gemini
#   Groq: https://console.groq.com/docs/models
#   HuggingFace: https://huggingface.co/models
#   OpenRouter: https://openrouter.ai/models
AVAILABLE_MODELS: List[Dict[str, Any]] = [
    # OpenAI (direct)
    {"id": "gpt-4o", "name": "GPT-4o", "provider": "openai", "description": "Best quality"},
    {"id": "gpt-4o-mini", "name": "GPT-4o Mini", "provider": "openai", "description": "Fast & cheap"},
    # Anthropic (direct)
    {"id": "claude-opus-5", "name": "Claude Opus 5", "provider": "anthropic", "description": "Best quality"},
    {"id": "claude-sonnet-5", "name": "Claude Sonnet 5", "provider": "anthropic", "description": "High quality"},
    {"id": "claude-haiku-4-5", "name": "Claude Haiku 4.5", "provider": "anthropic", "description": "Fast"},
    # Google AI
    {"id": "gemini-2.0-flash", "name": "Gemini 2.0 Flash", "provider": "google", "description": "Google flagship"},
    {"id": "gemini-2.5-flash", "name": "Gemini 2.5 Flash", "provider": "google", "description": "Fast Google"},
    # Groq (free tier)
    {"id": "llama-3.3-70b-versatile", "name": "Llama 3.3 70B", "provider": "groq", "description": "Fast open-source"},
    {"id": "llama-3.1-8b-instant", "name": "Llama 3.1 8B", "provider": "groq", "description": "Fastest"},
    {"id": "gemma2-9b-it", "name": "Gemma 2 9B", "provider": "groq", "description": "Google open-source"},
    # HuggingFace
    {"id": "Qwen/Qwen2.5-72B-Instruct", "name": "Qwen 2.5 72B", "provider": "huggingface", "description": "Open-source"},
    {"id": "meta-llama/Llama-3.1-70B-Instruct", "name": "Llama 3.1 70B", "provider": "huggingface", "description": "Meta open-source"},
    # OpenRouter — single key, ~200 models. Top 10 popular.
    {"id": "openrouter/anthropic/claude-opus-4", "name": "Claude Opus 4 (OR)", "provider": "openrouter", "description": "Best Anthropic via OpenRouter"},
    {"id": "openrouter/anthropic/claude-sonnet-4", "name": "Claude Sonnet 4 (OR)", "provider": "openrouter", "description": "Sonnet via OpenRouter"},
    {"id": "openrouter/openai/gpt-4o", "name": "GPT-4o (OR)", "provider": "openrouter", "description": "OpenAI via OpenRouter"},
    {"id": "openrouter/openai/gpt-4o-mini", "name": "GPT-4o Mini (OR)", "provider": "openrouter", "description": "Cheap via OpenRouter"},
    {"id": "openrouter/google/gemini-2.0-flash-001", "name": "Gemini 2.0 Flash (OR)", "provider": "openrouter", "description": "Gemini via OpenRouter"},
    {"id": "openrouter/meta-llama/llama-3.3-70b-instruct", "name": "Llama 3.3 70B (OR)", "provider": "openrouter", "description": "Llama via OpenRouter"},
    {"id": "openrouter/mistralai/mistral-large-2411", "name": "Mistral Large (OR)", "provider": "openrouter", "description": "Mistral via OpenRouter"},
    {"id": "openrouter/deepseek/deepseek-chat", "name": "DeepSeek V3 (OR)", "provider": "openrouter", "description": "DeepSeek via OpenRouter"},
    {"id": "openrouter/qwen/qwen-2.5-72b-instruct", "name": "Qwen 2.5 72B (OR)", "provider": "openrouter", "description": "Qwen via OpenRouter"},
    {"id": "openrouter/x-ai/grok-2-1212", "name": "Grok 2 (OR)", "provider": "openrouter", "description": "xAI Grok via OpenRouter"},
]

_PROVIDER_MAP = {m["id"]: m["provider"] for m in AVAILABLE_MODELS}

# Output ceiling for every text call.
#
# Was 1024, which was sized for a model generation where omitting the `thinking`
# parameter meant no thinking. On Claude Opus 5 and Sonnet 5 thinking is ON by
# default, and max_tokens caps thinking AND response text together — so 1024
# would have left a long post truncated mid-sentence, or nearly empty.
#
# 4096 is a ceiling, not a charge: you pay for tokens actually generated, so
# raising it costs nothing until it's used. It stays below the completion cap of
# every model in AVAILABLE_MODELS (the smallest, Groq's 8B/Gemma, allow 8192),
# and well under the ~16k point where non-streaming requests start risking HTTP
# timeouts. For Russian text 4096 tokens is roughly 12k characters — several
# times the longest post format any prompt asks for (VK longread, 3500).
MAX_OUTPUT_TOKENS = int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "4096"))

# Fallback chain — used when primary fails. First with a configured key wins.
_FALLBACK_MODELS = [
    "claude-sonnet-5",                      # anthropic direct
    "openrouter/anthropic/claude-sonnet-4", # openrouter
    "gpt-4o-mini",                          # openai direct
    "llama-3.3-70b-versatile",              # groq (free)
    "gemini-2.0-flash",                     # google
]


class ProviderError(Exception):
    """Recoverable provider error (auth/billing/rate)."""
    def __init__(self, message: str, provider: str, status_code: Optional[int] = None):
        self.message = message
        self.provider = provider
        self.status_code = status_code
        super().__init__(message)


class AllProvidersFailedError(Exception):
    """All providers in fallback chain failed."""
    def __init__(self, errors: List[ProviderError]):
        self.errors = errors
        msg = " | ".join(f"{e.provider}: {e.message[:80]}" for e in errors)
        super().__init__(f"All providers failed: {msg}")


def _has_key(provider: str) -> bool:
    keys = {
        "openai": OPENAI_API_KEY,
        "anthropic": ANTHROPIC_API_KEY,
        "google": GOOGLE_AI_API_KEY,
        "groq": GROQ_API_KEY,
        "huggingface": HUGGINGFACE_API_KEY,
        "openrouter": OPENROUTER_API_KEY,
    }
    return bool(keys.get(provider))


# Transient statuses worth retrying in-place before falling back to another
# provider: 429 rate-limit, 529 Anthropic overloaded, 5xx gateway errors.
_RETRY_STATUSES = (429, 500, 502, 503, 504, 529)


def _is_recoverable(status_code: int, body: str) -> bool:
    if status_code in (401, 402, 403, 404, 429):
        # 404 = model decommissioned / unknown slug on this provider — fall
        # back to the next provider instead of surfacing a raw error.
        return True
    # 5xx are transient server-side errors (Anthropic 500/529 overloaded,
    # gateway 502/503/504). Treat as recoverable so we fall back to the next
    # provider instead of surfacing a raw 500 to the user.
    if status_code >= 500:
        return True
    if status_code == 400 and any(
        kw in body.lower() for kw in ("credit", "balance", "quota", "limit", "billing")
    ):
        return True
    return False


async def generate_text(
    prompt: str, model: str, system: str = "",
    user_keys: Optional[Dict[str, str]] = None, json_mode: bool = False,
) -> str:
    """Generate text using the specified model. Falls back if provider fails."""
    return (await generate_text_with_meta(prompt, model, system, user_keys, json_mode))[0]


def _has_key_for(provider: str, user_keys: Optional[Dict[str, str]]) -> bool:
    """Check if a key is available either from user or env."""
    if user_keys and user_keys.get(provider):
        return True
    return _has_key(provider)


async def _model_chain(model: str, user_keys: Optional[Dict[str, str]]) -> List[Tuple[str, str]]:
    """Build the (model, provider) chain for a request.

    OpenRouter-native first: any id present in the live catalog (or carrying
    the legacy 'openrouter/' prefix) routes through OpenRouter. Legacy ids
    from the old hardcoded list keep their direct provider (BYOW-friendly).
    Fallbacks: OpenRouter mini -> OpenAI direct mini.
    """
    chain: List[Tuple[str, str]] = []
    seen = set()

    def push(m: str, p: str) -> None:
        if p and p not in seen and _has_key_for(p, user_keys):
            chain.append((m, p))
            seen.add(p)

    if model.startswith("openrouter/"):
        push(model[len("openrouter/"):], "openrouter")
    else:
        entry = await _or_catalog_entry(model)
        if entry:
            push(model, "openrouter")
    if model in _PROVIDER_MAP and not chain:
        # Legacy id with a direct provider — keep it first (BYOK per provider).
        push(model, _PROVIDER_MAP[model])
    if not chain:
        # Unknown id — try OpenRouter passthrough anyway (catalog may have
        # been briefly unavailable; OR rejects unknown slugs with 404 and the
        # fallback chain below takes over).
        push(model, "openrouter")

    # Fallbacks, cheapest first.
    push("openai/gpt-4o-mini", "openrouter")
    if "openai" not in seen:
        push("gpt-4o-mini", "openai")
    return chain


async def generate_text_with_meta(
    prompt: str, model: str, system: str = "",
    user_keys: Optional[Dict[str, str]] = None, json_mode: bool = False,
) -> Tuple[str, Dict[str, Any]]:
    """Generate text and return metadata (provider used, fallback info).

    user_keys: optional {provider: api_key} from BYOK; takes precedence over env.
    json_mode: ask for JSON natively where the provider supports it. Not every
      provider in the fallback chain does (see _dispatch), so callers must
      still parse defensively — this narrows the failure rate, it doesn't
      remove the need to validate.
    """
    errors: List[ProviderError] = []

    chain = await _model_chain(model, user_keys)
    if not chain:
        raise ValueError(f"Unknown model: {model}")
    seen_providers = {provider for _, provider in chain}

    for idx, (try_model, try_provider) in enumerate(chain):
        try:
            text = await _dispatch(prompt, try_model, system, try_provider, user_keys, json_mode)
            meta: Dict[str, Any] = {
                "provider_used": try_provider,
                "model_used": try_model,
                "fallback_used": idx > 0,
                "key_source": "user" if (user_keys and user_keys.get(try_provider)) else "env",
            }
            if idx > 0 and errors:
                meta["fallback_reason"] = f"{errors[0].provider}: {errors[0].message[:120]}"
                logger.warning("Fallback to %s after %s failed", try_provider, errors[0].provider)
            return text, meta
        except ProviderError as e:
            errors.append(e)
            logger.warning("Provider %s failed: %s", try_provider, e.message[:120])
            continue
        except ValueError:
            continue

    if errors:
        raise AllProvidersFailedError(errors)
    raise ValueError(f"No providers available for model {model}")


def _key_for(provider: str, env_key: Optional[str], user_keys: Optional[Dict[str, str]]) -> Optional[str]:
    """Pick user key first, then env. Returns None if neither set."""
    if user_keys and user_keys.get(provider):
        return user_keys[provider]
    return env_key


async def _dispatch(
    prompt: str, model: str, system: str, provider: str,
    user_keys: Optional[Dict[str, str]] = None, json_mode: bool = False,
) -> str:
    """Route to a provider. json_mode is honoured where the API supports it.

    Anthropic has no response_format equivalent (structured output goes through
    tool use, which the fallback chain would have to model per-provider) and
    HuggingFace's inference endpoints vary by model, so for those two the JSON
    contract stays in the prompt and validation catches the rest.
    """
    if provider == "openai":
        return await _openai(prompt, model, system, user_keys, json_mode)
    elif provider == "anthropic":
        return await _anthropic(prompt, model, system, user_keys)
    elif provider == "google":
        return await _google(prompt, model, system, user_keys, json_mode)
    elif provider == "groq":
        return await _groq(prompt, model, system, user_keys, json_mode)
    elif provider == "huggingface":
        return await _huggingface(prompt, model, system, user_keys)
    elif provider == "openrouter":
        return await _openrouter(prompt, model, system, user_keys, json_mode)
    raise ValueError(f"Unsupported provider: {provider}")


# OpenAI-compatible JSON mode, used by openai / groq / openrouter alike.
_JSON_RESPONSE_FORMAT = {"type": "json_object"}


def _first_text(blocks: List[Dict[str, Any]], provider: str) -> str:
    """Return the first text block's content, skipping non-text blocks.

    Indexing [0] blindly was safe only as long as the answer was always the
    first block. It isn't: models that reason emit a thinking block ahead of
    the text, and adaptive thinking decides per request — a trivial prompt
    returns ["text"] while a substantive one returns ["thinking", "text"], so
    the bug hides from any smoke test that asks something easy.
    """
    for block in blocks or []:
        if block.get("type") == "text" and block.get("text"):
            return block["text"].strip()
    kinds = [b.get("type") for b in blocks or []]
    raise ProviderError(
        f"No text block in response (got {kinds})", provider, None
    )


async def _post_with_recovery(
    url: str, headers: Dict[str, str], payload: Dict[str, Any], provider: str,
    timeout: float = 60.0, max_retries: int = 2,
) -> Dict[str, Any]:
    """POST and convert recoverable HTTP errors into ProviderError.

    Transient statuses (429 rate-limit, 529 overloaded, 5xx gateway) are
    retried in-place with short exponential backoff before giving up, so a
    brief Anthropic "overloaded_error" doesn't immediately bump the request
    to a fallback provider. If retries are exhausted the error is raised as a
    ProviderError, which still triggers the cross-provider fallback chain.
    """
    async with httpx.AsyncClient(timeout=timeout) as client:
        for attempt in range(max_retries + 1):
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in _RETRY_STATUSES and attempt < max_retries:
                delay = 0.5 * (2 ** attempt)  # 0.5s, 1.0s
                logger.warning(
                    "Provider %s returned %d, retrying %d/%d in %.1fs",
                    provider, resp.status_code, attempt + 1, max_retries, delay,
                )
                await asyncio.sleep(delay)
                continue
            break

    body = resp.text
    if _is_recoverable(resp.status_code, body):
        raise ProviderError(
            f"HTTP {resp.status_code}: {body[:200]}", provider, resp.status_code
        )
    resp.raise_for_status()
    return resp.json()


async def _openai(prompt: str, model: str, system: str, user_keys: Optional[Dict[str, str]] = None, json_mode: bool = False) -> str:
    key = _key_for("openai", OPENAI_API_KEY, user_keys)
    if not key:
        raise ValueError("OPENAI_API_KEY not configured")
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload: Dict[str, Any] = {"model": model, "messages": messages, "max_tokens": MAX_OUTPUT_TOKENS}
    if json_mode:
        payload["response_format"] = _JSON_RESPONSE_FORMAT

    data = await _post_with_recovery(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        payload=payload,
        provider="openai",
    )
    return data["choices"][0]["message"]["content"].strip()


async def _anthropic(prompt: str, model: str, system: str, user_keys: Optional[Dict[str, str]] = None) -> str:
    key = _key_for("anthropic", ANTHROPIC_API_KEY, user_keys)
    if not key:
        raise ValueError("ANTHROPIC_API_KEY not configured")
    payload: Dict[str, Any] = {
        "model": model,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "messages": [{"role": "user", "content": prompt}],
    }
    if system:
        payload["system"] = system

    data = await _post_with_recovery(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        payload=payload,
        provider="anthropic",
    )
    return _first_text(data.get("content"), "anthropic")


async def _google(prompt: str, model: str, system: str, user_keys: Optional[Dict[str, str]] = None, json_mode: bool = False) -> str:
    key = _key_for("google", GOOGLE_AI_API_KEY, user_keys)
    if not key:
        raise ValueError("GOOGLE_AI_API_KEY not configured")
    parts = []
    if system:
        parts.append({"text": system + "\n\n"})
    parts.append({"text": prompt})

    generation_config: Dict[str, Any] = {"maxOutputTokens": MAX_OUTPUT_TOKENS, "temperature": 0.7}
    if json_mode:
        generation_config["responseMimeType"] = "application/json"

    data = await _post_with_recovery(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
        headers={"Content-Type": "application/json"},
        payload={
            "contents": [{"parts": parts}],
            "generationConfig": generation_config,
        },
        provider="google",
    )
    # Gemini nests the same hazard one level down: a thinking-capable model can
    # put a non-text part first, so pick the first part that actually has text.
    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts") or []
    for part in parts:
        if part.get("text"):
            return part["text"].strip()
    raise ProviderError(f"No text part in response (got {len(parts)} parts)", "google", None)


async def _groq(prompt: str, model: str, system: str, user_keys: Optional[Dict[str, str]] = None, json_mode: bool = False) -> str:
    key = _key_for("groq", GROQ_API_KEY, user_keys)
    if not key:
        raise ValueError("GROQ_API_KEY not configured")
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload: Dict[str, Any] = {"model": model, "messages": messages, "max_tokens": MAX_OUTPUT_TOKENS}
    if json_mode:
        payload["response_format"] = _JSON_RESPONSE_FORMAT

    data = await _post_with_recovery(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        payload=payload,
        provider="groq",
    )
    return data["choices"][0]["message"]["content"].strip()


async def _huggingface(prompt: str, model: str, system: str, user_keys: Optional[Dict[str, str]] = None) -> str:
    key = _key_for("huggingface", HUGGINGFACE_API_KEY, user_keys)
    if not key:
        raise ValueError("HUGGINGFACE_API_KEY not configured")
    full_prompt = f"{system}\n\n{prompt}" if system else prompt

    data = await _post_with_recovery(
        f"https://api-inference.huggingface.co/models/{model}/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        payload={
            "messages": [{"role": "user", "content": full_prompt}],
            "max_tokens": MAX_OUTPUT_TOKENS,
        },
        provider="huggingface",
    )
    return data["choices"][0]["message"]["content"].strip()


async def _openrouter(prompt: str, model: str, system: str, user_keys: Optional[Dict[str, str]] = None, json_mode: bool = False) -> str:
    """OpenRouter — OpenAI-compatible API, 600+ models behind one key."""
    key = _key_for("openrouter", OPENROUTER_API_KEY, user_keys)
    if not key:
        raise ValueError("OPENROUTER_API_KEY not configured")
    or_model = model.replace("openrouter/", "", 1)

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload: Dict[str, Any] = {"model": or_model, "messages": messages, "max_tokens": MAX_OUTPUT_TOKENS}
    if json_mode:
        payload["response_format"] = _JSON_RESPONSE_FORMAT

    data = await _post_with_recovery(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {key}",
            "HTTP-Referer": "https://publisher.vyud.tech",
            "X-Title": "VYUD Publisher",
            "Content-Type": "application/json",
        },
        payload=payload,
        provider="openrouter",
    )
    return data["choices"][0]["message"]["content"].strip()


# ─── Image generation (OpenRouter Unified Image API) ───────────────────────────

# Replicate needed its own pay-as-you-go token and a separate billing
# relationship; OpenRouter already covers text generation here with one key,
# and its Unified Image API (https://openrouter.ai/docs) fronts both FLUX and
# Gemini image models behind the same contract, so image generation moved onto
# the same key. Default is Gemini 2.5 Flash Image; set OPENROUTER_IMAGE_MODEL
# to a FLUX slug (e.g. "black-forest-labs/flux.2-pro") to switch providers.
OPENROUTER_IMAGE_MODEL = os.getenv("OPENROUTER_IMAGE_MODEL", "google/gemini-2.5-flash-image")
OPENROUTER_IMAGES_URL = "https://openrouter.ai/api/v1/images"
OPENROUTER_IMAGE_FORMAT = "jpeg"

# GET /api/v1/images/models/{id}/endpoints (verified live) shows the two
# supported models take DISJOINT optional params — Gemini accepts
# aspect_ratio but 400s on output_format; FLUX is the reverse. There's no
# single request body that's valid for both, so build it per model instead
# of sending everything and hoping.
_MODEL_SUPPORTED_PARAMS: Dict[str, set] = {
    "google/gemini-2.5-flash-image": {"aspect_ratio"},
    "black-forest-labs/flux.2-pro": {"output_format"},
}


class OpenRouterImageError(ValueError):
    """Image-generation failure whose ``str()`` is client-safe.

    The route maps ``ValueError`` → HTTP 400 ``detail=str(e)``, so whatever is
    raised here reaches the client verbatim. Raw upstream bodies (OpenRouter's
    error text) must stay in the server log only — this type carries a curated
    message while keeping the route's ValueError contract unchanged.
    """


def _image_error_message(status: int, detail: str) -> str:
    """Curated, client-safe message for an OpenRouter image API failure.

    Fixed strings only — never interpolate ``detail`` (the raw upstream text)
    into the result. Moderation stays distinguishable because it's the one
    failure the user can fix themselves (by rewording the prompt); exhausted
    OpenRouter credits stay distinguishable because "try again later" is a lie
    there — it needs the operator to top up, and the message should say the
    outage is on our side.
    """
    d = str(detail or "").lower()
    if status == 402 or "insufficient credits" in d:
        return "Генерация изображений временно недоступна: исчерпан лимит провайдера."
    # Moderation refusals come back as 4xx; don't let a 5xx that merely
    # mentions "safety" send the user off to reword a fine prompt.
    if status in (400, 403, 422) and any(
        k in d for k in ("moderation", "flagged", "content policy", "safety")
    ):
        return "Запрос отклонён модерацией провайдера — переформулируйте промт."
    if status == 429:
        return "Провайдер генерации изображений перегружен. Попробуйте позже."
    return "Генерация изображения не удалась. Попробуйте позже."


async def generate_image(prompt: str, aspect_ratio: str = "1:1") -> Tuple[bytes, str]:
    """Generate an image via OpenRouter and return (image_bytes, content_type)."""
    if not OPENROUTER_API_KEY:
        raise ValueError("OPENROUTER_API_KEY not configured")

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    payload: Dict[str, Any] = {"model": OPENROUTER_IMAGE_MODEL, "prompt": prompt, "n": 1}
    # Unrecognized OPENROUTER_IMAGE_MODEL overrides: send both and let
    # OpenRouter's error message say which one it didn't like (the operator
    # reads it in the server log), rather than silently dropping a param the
    # operator may be relying on.
    supported = _MODEL_SUPPORTED_PARAMS.get(OPENROUTER_IMAGE_MODEL, {"aspect_ratio", "output_format"})
    if "aspect_ratio" in supported:
        payload["aspect_ratio"] = aspect_ratio
    if "output_format" in supported:
        payload["output_format"] = OPENROUTER_IMAGE_FORMAT

    async with httpx.AsyncClient(timeout=90.0) as client:
        resp = await client.post(OPENROUTER_IMAGES_URL, headers=headers, json=payload)
        if resp.status_code != 200:
            detail = resp.text
            try:
                detail = resp.json().get("error", {}).get("message") or detail
            except Exception:
                pass
            logger.error("OpenRouter image generation failed: HTTP %s — %s", resp.status_code, detail)
            raise OpenRouterImageError(_image_error_message(resp.status_code, detail))

        # Every failure below raises OpenRouterImageError with a fixed string:
        # str(e) of anything raised here reaches the client (route contract),
        # so the diagnostic detail goes to the log, never the message.
        try:
            body = resp.json()
        except ValueError:
            logger.error("OpenRouter image response is not JSON: %.500s", resp.text)
            raise OpenRouterImageError(_image_error_message(200, ""))
        data = body.get("data")
        if not data or not isinstance(data, list):
            logger.error("OpenRouter image response had empty output: %.500s", resp.text)
            raise OpenRouterImageError(_image_error_message(200, ""))

        item = data[0]
        b64 = item.get("b64_json")
        if not b64:
            logger.error("OpenRouter image response has no b64_json: keys=%s", sorted(item))
            raise OpenRouterImageError(_image_error_message(200, ""))
        try:
            image_bytes = base64.b64decode(b64, validate=True)
        except Exception as exc:
            logger.error("OpenRouter image b64_json is malformed base64: %s", exc)
            raise OpenRouterImageError(_image_error_message(200, ""))

        # `media_type` is only included for non-default/vector output (e.g.
        # SVG); default raster output omits it — and since output_format
        # itself isn't sent for every model (see _MODEL_SUPPORTED_PARAMS), we
        # can't assume what we asked for is what came back, so sniff the
        # actual bytes instead of guessing from the request.
        content_type = item.get("media_type") or _sniff_image_content_type(image_bytes)
        return image_bytes, content_type


def _sniff_image_content_type(data: bytes) -> str:
    """Guess a MIME type from magic bytes when OpenRouter omits media_type."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.lstrip()[:5] in (b"<svg ", b"<?xml"):
        return "image/svg+xml"
    return f"image/{OPENROUTER_IMAGE_FORMAT}"

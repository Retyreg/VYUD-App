"""Verification step of the generate → verify → repair loop.

Every system prompt in the DB ends with a ПРОВЕРЬ block ("7 объектов в plan?",
"Нет markdown?", "Первая строка — самостоятельный крюк?"). Those criteria were
addressed to the model and nothing ever enforced them. This module enforces the
subset that is mechanically checkable, so the loop has a real exit criterion
instead of a request for one.

Two severities, because a repair costs another provider call:

  hard — the output is broken or will be rejected downstream (empty, wrapped in
         a code fence, preamble instead of the post, over the platform's own
         character limit). Worth spending a repair attempt on.
  soft — the output is usable but off-brief (outside the requested length band,
         markdown where the platform renders none). Reported to the caller as a
         warning; never triggers a retry.

Nothing here calls a model: it is pure inspection, so it is cheap and testable.
"""

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

# Hard caps come from each platform's own publish API, not from style guidance.
# Exceeding them means the provider rejects the post at publish time, which is
# exactly the failure this check exists to catch early. Platforms absent from
# this map (e.g. ok) get no hard cap rather than an invented one.
PLATFORM_HARD_LIMITS: Dict[str, int] = {
    "telegram": 4096,   # sendMessage text limit (captions are 1024 — see note below)
    "linkedin": 3000,
    "vk": 16000,
    "instagram": 2200,
    "x": 280,
}

# Telegram truncates to 1024 when the post carries media. Generation doesn't
# know yet whether an image will be attached, so this stays a soft warning.
TELEGRAM_CAPTION_LIMIT = 1024

# Platforms that render no markdown — ** or ## survives as literal characters.
NO_MARKDOWN_PLATFORMS = {"vk", "instagram", "x", "ok"}

# Openers that mean the model answered the request instead of doing it.
_PREAMBLE_RE = re.compile(
    r"^\s*(вот\s|конечно|разумеется|отлично[,!]|держи[,!:\s]|надеюсь|"
    r"here'?s\b|sure[,!]|certainly[,!]|of course[,!]|okay[,!]|i'?ve\s+(written|created))",
    re.IGNORECASE,
)
_FENCE_RE = re.compile(r"^\s*```")
_MD_BOLD_RE = re.compile(r"\*\*\S")
_MD_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s", re.MULTILINE)

PLAN_REQUIRED_FIELDS = ("day", "weekday", "format", "topic", "hook", "outline", "cta", "hashtags")


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    severity: str  # "hard" | "soft"

    def as_dict(self) -> Dict[str, str]:
        return {"code": self.code, "message": self.message, "severity": self.severity}


def hard(issues: List[Issue]) -> List[Issue]:
    return [i for i in issues if i.severity == "hard"]


def issues_payload(issues: List[Issue]) -> List[Dict[str, str]]:
    return [i.as_dict() for i in issues]


# ─── Post text ────────────────────────────────────────────────────────────────

def _parse_length_band(length_guide: str) -> Optional[Tuple[int, int]]:
    """Pull "700–1200 символов" out of a length guide string.

    The guides are authored as prose in PLATFORM_CONFIGS; the leading range is
    the only machine-readable part, and an unparseable guide simply means no
    soft length check rather than an error.
    """
    m = re.search(r"(\d{2,5})\s*[–\-—]\s*(\d{2,5})", length_guide or "")
    if not m:
        return None
    lo, hi = int(m.group(1)), int(m.group(2))
    return (lo, hi) if lo < hi else None


def check_post(
    text: str,
    platform: str,
    length_guide: str = "",
) -> List[Issue]:
    """Check a generated post against what the platform and the brief require."""
    issues: List[Issue] = []
    platform = (platform or "").lower()
    stripped = (text or "").strip()

    if not stripped:
        return [Issue("empty", "Модель вернула пустой текст.", "hard")]

    if _FENCE_RE.match(stripped):
        issues.append(Issue(
            "code_fence", "Текст обёрнут в markdown-блок ``` вместо чистого поста.", "hard",
        ))

    if _PREAMBLE_RE.match(stripped):
        issues.append(Issue(
            "preamble",
            "Ответ начинается с обращения к пользователю, а не с текста поста.",
            "hard",
        ))

    n = len(stripped)
    limit = PLATFORM_HARD_LIMITS.get(platform)
    if limit and n > limit:
        issues.append(Issue(
            "over_platform_limit",
            f"{n} знаков при лимите {platform} в {limit} — публикация будет отклонена.",
            "hard",
        ))

    if platform == "telegram" and n > TELEGRAM_CAPTION_LIMIT:
        issues.append(Issue(
            "over_caption_limit",
            f"{n} знаков — не поместится в подпись к картинке ({TELEGRAM_CAPTION_LIMIT}).",
            "soft",
        ))

    if platform in NO_MARKDOWN_PLATFORMS and (
        _MD_BOLD_RE.search(stripped) or _MD_HEADING_RE.search(stripped)
    ):
        issues.append(Issue(
            "markdown_unsupported",
            f"{platform} не рендерит markdown — ** и # останутся видимыми символами.",
            "soft",
        ))

    band = _parse_length_band(length_guide)
    if band:
        lo, hi = band
        if n < lo:
            issues.append(Issue("too_short", f"{n} знаков при целевых {lo}–{hi}.", "soft"))
        elif n > hi:
            issues.append(Issue("too_long", f"{n} знаков при целевых {lo}–{hi}.", "soft"))

    return issues


# ─── Content plan ─────────────────────────────────────────────────────────────

def parse_plan(text: str) -> Tuple[Optional[Any], Optional[Issue]]:
    """Parse the model's content-plan reply into (payload, parse_issue).

    Kept lenient about a leading/trailing code fence: providers without native
    JSON mode still wrap, and a fence is not worth a repair call. Anything
    beyond that is reported rather than salvaged.
    """
    clean = (text or "").strip()
    if clean.startswith("```"):
        clean = clean.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        return json.loads(clean), None
    except json.JSONDecodeError as exc:
        return None, Issue("not_json", f"Ответ не разобрался как JSON: {exc}", "hard")


def check_content_plan(parsed: Any, expected_days: int) -> List[Issue]:
    """Check a parsed content plan against the schema the prompt promises."""
    issues: List[Issue] = []

    if isinstance(parsed, dict):
        plan = parsed.get("plan", parsed)
    else:
        plan = parsed

    if not isinstance(plan, list):
        return [Issue("plan_not_list", "Поле plan отсутствует или не является массивом.", "hard")]

    if len(plan) != expected_days:
        issues.append(Issue(
            "wrong_day_count",
            f"В плане {len(plan)} дней вместо {expected_days}.",
            "hard",
        ))

    missing: Dict[str, List[int]] = {}
    for idx, item in enumerate(plan, start=1):
        if not isinstance(item, dict):
            issues.append(Issue("item_not_object", f"Элемент {idx} не является объектом.", "hard"))
            continue
        for field in PLAN_REQUIRED_FIELDS:
            value = item.get(field)
            if value is None or (isinstance(value, (str, list)) and len(value) == 0):
                missing.setdefault(field, []).append(idx)

    for field, positions in sorted(missing.items()):
        issues.append(Issue(
            f"missing_{field}",
            f"Поле '{field}' пустое или отсутствует в элементах: {positions}.",
            "hard",
        ))

    # "Темы не повторяются" is an explicit rule in the content-plan prompt, and
    # a repeated topic is the most visible way a week's plan reads as filler.
    topics = [
        str(i.get("topic", "")).strip().lower()
        for i in plan if isinstance(i, dict) and i.get("topic")
    ]
    dupes = {t for t in topics if topics.count(t) > 1}
    if dupes:
        issues.append(Issue(
            "duplicate_topics",
            f"Темы повторяются: {sorted(dupes)}.",
            "soft",
        ))

    return issues


# ─── Repair prompt ────────────────────────────────────────────────────────────

def repair_prompt(original_output: str, issues: List[Issue]) -> str:
    """Build the follow-up asking the model to fix exactly what failed.

    States the defects and the exit criterion, not a procedure — the model
    already has the original brief in the conversation-free prompt above it.
    """
    defects = "\n".join(f"— {i.message}" for i in hard(issues))
    return (
        f"Предыдущий ответ не прошёл проверку:\n{defects}\n\n"
        f"Вот он целиком:\n{original_output}\n\n"
        "Исправь перечисленное, сохранив смысл и фактуру. "
        "Верни только исправленный результат в том же формате, без комментариев."
    )

"""Caption theme — brand defaults for burned-in subtitles and the hook plate.

A theme is a plain dict stored in reel_jobs.caption_theme (jsonb) so future
presets are just alternative dicts. Unknown keys are ignored; missing keys
fall back to the brand defaults below.
"""

import re
from typing import Any, Dict

# Output canvas — vertical Reels.
CANVAS_W = 1080
CANVAS_H = 1920

BRAND_ACCENT = "#0D7EFF"

DEFAULT_THEME: Dict[str, Any] = {
    # Subtitles (karaoke)
    "font": "Arial",
    "font_size": 78,
    "bold": True,
    "text_color": "#FFFFFF",       # not-yet-spoken words
    "active_color": BRAND_ACCENT,  # spoken/current words (karaoke fill)
    "outline_color": "#000000",
    "outline": 5,
    "shadow": 1,
    "words_per_line": 3,
    # Vertical anchor: fraction of frame height kept clear at the bottom so
    # subtitles stay above the TikTok/Reels UI safe-zone (~12-15%).
    "bottom_margin_pct": 0.20,
    # Hook plate (top banner for the first seconds)
    "hook_font_size": 66,
    "hook_text_color": "#FFFFFF",
    "hook_bg_color": BRAND_ACCENT,
    "hook_duration_sec": 2.5,
    "hook_top_margin_pct": 0.10,
}


_HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
# Font names may contain letters, digits, spaces and hyphens — never ASS
# syntax characters (',' separates Style fields, '{'/'}' open override blocks).
_SAFE_FONT = re.compile(r"^[\w \-]{1,64}$")

_NUMERIC_BOUNDS = {
    "font_size": (12, 300),
    "outline": (0, 20),
    "shadow": (0, 20),
    "words_per_line": (1, 6),
    "bottom_margin_pct": (0.0, 0.5),
    "hook_font_size": (12, 300),
    "hook_duration_sec": (0.5, 10.0),
    "hook_top_margin_pct": (0.0, 0.5),
}
_COLOR_KEYS = {"text_color", "active_color", "outline_color", "hook_text_color", "hook_bg_color"}


def _sanitize(key: str, value: Any) -> Any:
    """Return a safe value for a theme key, or None to keep the default.

    Theme values are interpolated into the ASS [V4+ Styles] block, so a stray
    comma or newline would corrupt the style line (or inject new ASS lines).
    Invalid values silently fall back to the brand default — a bad theme must
    not permanently fail a job.
    """
    if key in _NUMERIC_BOUNDS:
        lo, hi = _NUMERIC_BOUNDS[key]
        try:
            num = float(value)
        except (TypeError, ValueError):
            return None
        if not (lo <= num <= hi):
            return None
        return int(num) if isinstance(lo, int) else num
    if key in _COLOR_KEYS:
        return value if isinstance(value, str) and _HEX_COLOR.match(value) else None
    if key == "font":
        return value if isinstance(value, str) and _SAFE_FONT.match(value) else None
    if key == "bold":
        return bool(value)
    return None


def resolve_theme(theme: Any) -> Dict[str, Any]:
    """Merge a stored (possibly partial/None) theme over the brand defaults.

    Every user-supplied value is validated/sanitized; anything malformed is
    replaced by the brand default."""
    merged = dict(DEFAULT_THEME)
    if isinstance(theme, dict):
        for key, value in theme.items():
            if key in merged and value is not None:
                safe = _sanitize(key, value)
                if safe is not None:
                    merged[key] = safe
    return merged


def hex_to_ass(color: str, alpha: int = 0) -> str:
    """#RRGGBB -> ASS &HAABBGGRR& (ASS stores colors as BGR with alpha first)."""
    color = color.lstrip("#")
    if len(color) != 6:
        raise ValueError(f"Expected #RRGGBB color, got {color!r}")
    r, g, b = color[0:2], color[2:4], color[4:6]
    return f"&H{alpha:02X}{b.upper()}{g.upper()}{r.upper()}&"

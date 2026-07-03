"""Caption theme — brand defaults for burned-in subtitles and the hook plate.

A theme is a plain dict stored in reel_jobs.caption_theme (jsonb) so future
presets are just alternative dicts. Unknown keys are ignored; missing keys
fall back to the brand defaults below.
"""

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


def resolve_theme(theme: Any) -> Dict[str, Any]:
    """Merge a stored (possibly partial/None) theme over the brand defaults."""
    merged = dict(DEFAULT_THEME)
    if isinstance(theme, dict):
        for key, value in theme.items():
            if key in merged and value is not None:
                merged[key] = value
    return merged


def hex_to_ass(color: str, alpha: int = 0) -> str:
    """#RRGGBB -> ASS &HAABBGGRR& (ASS stores colors as BGR with alpha first)."""
    color = color.lstrip("#")
    if len(color) != 6:
        raise ValueError(f"Expected #RRGGBB color, got {color!r}")
    r, g, b = color[0:2], color[2:4], color[4:6]
    return f"&H{alpha:02X}{b.upper()}{g.upper()}{r.upper()}&"

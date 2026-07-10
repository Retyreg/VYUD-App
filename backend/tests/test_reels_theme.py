"""Theme sanitization: user-supplied caption_theme values are interpolated
into the ASS [V4+ Styles] block, so malformed values must fall back to brand
defaults instead of corrupting the render."""

from services.reels.ass_builder import build_ass
from services.reels.theme import DEFAULT_THEME, resolve_theme


def test_valid_overrides_apply():
    theme = resolve_theme({"font_size": 90, "active_color": "#FF0000", "font": "Roboto"})
    assert theme["font_size"] == 90
    assert theme["active_color"] == "#FF0000"
    assert theme["font"] == "Roboto"


def test_ass_syntax_in_font_falls_back_to_default():
    for bad in ("Arial,999,999", "Arial\nStyle: Evil", "Arial{\\b1}", "x" * 100):
        theme = resolve_theme({"font": bad})
        assert theme["font"] == DEFAULT_THEME["font"], bad


def test_bad_colors_and_numbers_fall_back():
    theme = resolve_theme(
        {
            "active_color": "&H00FF00&",   # ASS syntax, not #RRGGBB
            "text_color": "#ZZZZZZ",
            "font_size": "huge",
            "words_per_line": 99,
            "bottom_margin_pct": 3.0,
        }
    )
    for key in ("active_color", "text_color", "font_size", "words_per_line", "bottom_margin_pct"):
        assert theme[key] == DEFAULT_THEME[key], key


def test_unknown_keys_ignored():
    theme = resolve_theme({"evil": "Dialogue: 0,0,1,Hook,,0,0,0,,pwn"})
    assert "evil" not in theme


def test_build_ass_with_hostile_theme_keeps_style_block_intact():
    transcript = {"segments": [{"words": [{"start": 0.0, "end": 0.5, "word": "hi"}]}]}
    doc = build_ass(transcript, theme={"font": "Evil,1,2\nStyle: X", "font_size": -5})
    style_lines = [l for l in doc.splitlines() if l.startswith("Style: ")]
    assert len(style_lines) == 2  # Caption + Hook only, nothing injected
    caption = next(l for l in style_lines if l.startswith("Style: Caption"))
    # Format has 23 fields; a comma smuggled through a theme value would add more.
    assert len(caption.split(",")) == 23


def test_preset_layers_over_defaults():
    from services.reels.theme import resolve_theme
    theme = resolve_theme({"preset": "sunny"})
    assert theme["active_color"] == "#FFD400"      # from preset
    assert theme["font"] == DEFAULT_THEME["font"]  # untouched default


def test_explicit_keys_win_over_preset():
    from services.reels.theme import resolve_theme
    theme = resolve_theme({"preset": "sunny", "active_color": "#123456"})
    assert theme["active_color"] == "#123456"


def test_unknown_preset_falls_back_to_brand():
    from services.reels.theme import resolve_theme
    theme = resolve_theme({"preset": "nope"})
    assert theme == DEFAULT_THEME


def test_all_presets_produce_valid_ass():
    from services.reels.theme import PRESETS, resolve_theme
    transcript = {"segments": [{"words": [{"start": 0.0, "end": 0.5, "word": "hi"}]}]}
    for preset_id in PRESETS:
        doc = build_ass(transcript, theme={"preset": preset_id}, hook_text="Hook")
        caption = next(l for l in doc.splitlines() if l.startswith("Style: Caption"))
        assert len(caption.split(",")) == 23, preset_id


def test_presets_endpoint_lists_all():
    import asyncio
    from routers.reels import list_presets
    from services.reels.theme import PRESETS
    result = asyncio.run(list_presets())
    assert {p["id"] for p in result} == set(PRESETS)
    brand = next(p for p in result if p["id"] == "brand")
    assert brand["theme"]["active_color"] == "#0D7EFF"
    assert brand["labels"]["ru"]

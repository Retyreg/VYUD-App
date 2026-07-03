"""Build an ASS subtitle document from whisper word-level timestamps.

Karaoke via `\\k` word timings: unspoken words show SecondaryColour (white),
each word flips to PrimaryColour (brand accent) at its start time. Lines are
short chunks (2-3 words) anchored in the lower third, above the TikTok/Reels
bottom safe-zone. The hook plate is a separate top-aligned style shown for the
first seconds.

Pure text generation — no I/O — so it is unit-testable without ffmpeg.
"""

from typing import Any, Dict, List, Optional

from services.reels.theme import CANVAS_H, CANVAS_W, hex_to_ass, resolve_theme

# Words separated by a silence gap longer than this start a new line even if
# the current chunk is not full — keeps captions in sync with speech rhythm.
MAX_INTRA_LINE_GAP_SEC = 1.2
# A line lingers briefly after its last word so it doesn't vanish mid-breath,
# but never overlaps the next line.
LINE_TAIL_SEC = 0.35


def _ts(seconds: float) -> str:
    """Seconds -> ASS H:MM:SS.CC timestamp (centisecond precision)."""
    seconds = max(0.0, seconds)
    cs = int(round(seconds * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, c = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


def _escape(text: str) -> str:
    """Neutralize ASS control characters in user/ASR text."""
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def group_words(
    segments: List[Dict[str, Any]],
    words_per_line: int,
    offset_sec: float = 0.0,
    end_sec: Optional[float] = None,
) -> List[List[Dict[str, Any]]]:
    """Flatten segment words into caption lines of <= words_per_line words.

    Word times are shifted by -offset_sec (the render trims the source, so
    subtitle time zero is the trim start). Words outside [offset_sec, end_sec]
    are dropped. Lines never span segment boundaries or long silence gaps.
    """
    lines: List[List[Dict[str, Any]]] = []
    for segment in segments:
        current: List[Dict[str, Any]] = []
        for word in segment.get("words") or []:
            start = float(word["start"])
            end = float(word["end"])
            if start < offset_sec or (end_sec is not None and end > end_sec):
                continue
            text = str(word.get("word", "")).strip()
            if not text:
                continue
            shifted = {"start": start - offset_sec, "end": end - offset_sec, "word": text}
            gap_break = (
                current
                and shifted["start"] - current[-1]["end"] > MAX_INTRA_LINE_GAP_SEC
            )
            if len(current) >= words_per_line or gap_break:
                lines.append(current)
                current = []
            current.append(shifted)
        if current:
            lines.append(current)
    return lines


def _karaoke_text(line: List[Dict[str, Any]]) -> str:
    """Render one line as `{\\k..}word` chunks (durations in centiseconds).

    Each word's \\k covers the span until the next word starts, so intra-line
    silences keep the highlight on the word just spoken.
    """
    parts: List[str] = []
    for i, word in enumerate(line):
        if i + 1 < len(line):
            duration = line[i + 1]["start"] - word["start"]
        else:
            duration = word["end"] - word["start"]
        cs = max(1, int(round(duration * 100)))
        parts.append(f"{{\\k{cs}}}{_escape(word['word'])}")
    return " ".join(parts)


def build_ass(
    transcript: Dict[str, Any],
    theme: Optional[Dict[str, Any]] = None,
    hook_text: Optional[str] = None,
    trim_start_sec: float = 0.0,
    trim_end_sec: Optional[float] = None,
) -> str:
    """Full ASS document: karaoke caption events + optional hook plate."""
    t = resolve_theme(theme)
    margin_v = int(CANVAS_H * float(t["bottom_margin_pct"]))
    hook_margin_v = int(CANVAS_H * float(t["hook_top_margin_pct"]))
    bold = -1 if t.get("bold", True) else 0

    header = f"""[Script Info]
Title: VYUD Reels Studio
ScriptType: v4.00+
PlayResX: {CANVAS_W}
PlayResY: {CANVAS_H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{t['font']},{t['font_size']},{hex_to_ass(t['active_color'])},{hex_to_ass(t['text_color'])},{hex_to_ass(t['outline_color'])},{hex_to_ass('#000000', alpha=128)},{bold},0,0,0,100,100,0,0,1,{t['outline']},{t['shadow']},2,60,60,{margin_v},1
Style: Hook,{t['font']},{t['hook_font_size']},{hex_to_ass(t['hook_text_color'])},{hex_to_ass(t['hook_text_color'])},{hex_to_ass(t['hook_bg_color'])},{hex_to_ass(t['hook_bg_color'])},-1,0,0,0,100,100,0,0,3,14,0,8,80,80,{hook_margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events: List[str] = []

    if hook_text and hook_text.strip():
        hook_end = float(t["hook_duration_sec"])
        events.append(
            f"Dialogue: 1,{_ts(0)},{_ts(hook_end)},Hook,,0,0,0,,{_escape(hook_text.strip())}"
        )

    lines = group_words(
        transcript.get("segments") or [],
        words_per_line=int(t["words_per_line"]),
        offset_sec=trim_start_sec,
        end_sec=trim_end_sec,
    )
    for i, line in enumerate(lines):
        start = line[0]["start"]
        end = line[-1]["end"] + LINE_TAIL_SEC
        if i + 1 < len(lines):
            end = min(end, lines[i + 1][0]["start"])
        if end <= start:
            end = start + 0.01
        events.append(
            f"Dialogue: 0,{_ts(start)},{_ts(end)},Caption,,0,0,0,,{_karaoke_text(line)}"
        )

    return header + "\n".join(events) + "\n"

"""Unit tests: ASS document built from word-level timestamps."""

import re

from services.reels.ass_builder import build_ass, group_words
from services.reels.theme import DEFAULT_THEME, hex_to_ass

TRANSCRIPT = {
    "language": "ru",
    "segments": [
        {
            "start": 0.0,
            "end": 3.0,
            "text": "привет это тест субтитров караоке",
            "words": [
                {"start": 0.0, "end": 0.4, "word": "привет"},
                {"start": 0.5, "end": 0.8, "word": "это"},
                {"start": 0.9, "end": 1.3, "word": "тест"},
                {"start": 1.5, "end": 2.1, "word": "субтитров"},
                {"start": 2.2, "end": 3.0, "word": "караоке"},
            ],
        }
    ],
}


def test_hex_to_ass_is_bgr():
    assert hex_to_ass("#0D7EFF") == "&H00FF7E0D&"
    assert hex_to_ass("#FFFFFF") == "&H00FFFFFF&"


def test_group_words_respects_words_per_line():
    lines = group_words(TRANSCRIPT["segments"], words_per_line=3)
    assert [len(line) for line in lines] == [3, 2]
    assert lines[0][0]["word"] == "привет"
    assert lines[1][0]["word"] == "субтитров"


def test_group_words_breaks_on_long_gap():
    segments = [
        {
            "words": [
                {"start": 0.0, "end": 0.4, "word": "one"},
                {"start": 5.0, "end": 5.4, "word": "two"},  # 4.6s gap
            ]
        }
    ]
    lines = group_words(segments, words_per_line=3)
    assert len(lines) == 2


def test_group_words_applies_trim_offset():
    lines = group_words(TRANSCRIPT["segments"], words_per_line=3, offset_sec=0.9, end_sec=2.1)
    words = [w["word"] for line in lines for w in line]
    assert words == ["тест", "субтитров"]
    # Times are shifted so the trimmed render starts at zero.
    assert lines[0][0]["start"] == 0.0


def test_build_ass_has_karaoke_timings_and_brand_color():
    doc = build_ass(TRANSCRIPT)
    # Karaoke: every caption word carries a \k tag in centiseconds.
    k_tags = re.findall(r"\\k(\d+)", doc)
    assert len(k_tags) == 5
    # First word: covers until the next word starts (0.5s -> 50cs).
    assert k_tags[0] == "50"
    # Brand accent is the karaoke fill (PrimaryColour of Caption style).
    caption_style = next(l for l in doc.splitlines() if l.startswith("Style: Caption"))
    assert "&H00FF7E0D&" in caption_style


def test_build_ass_caption_stays_above_safe_zone():
    doc = build_ass(TRANSCRIPT)
    caption_style = next(l for l in doc.splitlines() if l.startswith("Style: Caption"))
    fields = caption_style.split(",")
    margin_v = int(fields[-2])
    # Bottom margin >= 15% of 1920 keeps captions clear of TikTok/Reels UI.
    assert margin_v >= int(1920 * 0.15)
    # Alignment 2 = bottom-center (field order: ..., Alignment, MarginL, MarginR, MarginV, Encoding).
    assert fields[-5] == "2"


def test_build_ass_hook_plate_top_first_seconds():
    doc = build_ass(TRANSCRIPT, hook_text="Смотри до конца")
    hook_lines = [l for l in doc.splitlines() if l.startswith("Dialogue: 1,") and "Hook" in l]
    assert len(hook_lines) == 1
    assert "Смотри до конца" in hook_lines[0]
    assert hook_lines[0].split(",")[1] == "0:00:00.00"
    duration = DEFAULT_THEME["hook_duration_sec"]
    assert f"0:00:0{duration:.2f}"[:9] in hook_lines[0]  # ends at ~2.5s


def test_build_ass_no_hook_no_hook_event():
    doc = build_ass(TRANSCRIPT)
    assert "Hook,," not in doc


def test_build_ass_neutralizes_override_blocks_in_text():
    transcript = {
        "segments": [
            {"words": [{"start": 0.0, "end": 0.5, "word": "{\\pos(0,0)}hack"}]}
        ]
    }
    doc = build_ass(transcript)
    # Braces from ASR/user text are stripped, so the only override blocks in
    # any event are our own karaoke \k tags — injected tags can't execute.
    event = next(l for l in doc.splitlines() if l.startswith("Dialogue: 0,"))
    text_field = event.split(",", 9)[9]
    blocks = re.findall(r"\{([^}]*)\}", text_field)
    assert all(b.startswith("\\k") for b in blocks)


def test_build_ass_lines_do_not_overlap():
    doc = build_ass(TRANSCRIPT)
    events = [l for l in doc.splitlines() if l.startswith("Dialogue: 0,")]
    times = [(l.split(",")[1], l.split(",")[2]) for l in events]
    assert times[0][1] <= times[1][0]

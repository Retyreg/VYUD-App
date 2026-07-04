"""Unit tests: strong-moment suggestion heuristic."""

from services.reels.highlight import suggest_highlight


def _words(start: float, count: int, step: float = 0.3):
    return [
        {"start": round(start + i * step, 2), "end": round(start + i * step + 0.2, 2), "word": f"w{i}"}
        for i in range(count)
    ]


def test_picks_densest_window():
    transcript = {
        "segments": [
            {"words": _words(0.0, 5, step=2.0)},    # sparse speech
            {"words": _words(60.0, 40, step=0.3)},  # dense burst at 60s
        ]
    }
    hl = suggest_highlight(transcript, duration_sec=120.0, window_sec=30.0)
    assert hl is not None
    assert hl["start"] <= 60.0 <= hl["end"]
    assert hl["end"] - hl["start"] <= 30.0 + 0.01


def test_short_clip_returns_none():
    transcript = {"segments": [{"words": _words(0.0, 10)}]}
    assert suggest_highlight(transcript, duration_sec=20.0, window_sec=30.0) is None


def test_no_words_returns_none():
    assert suggest_highlight({"segments": []}, duration_sec=120.0) is None

"""Suggest a "strong moment" window in a long video from its transcript.

V1 heuristic: speech density — the window with the most spoken words per
second is where the speaker is most animated. It is only a hint surfaced in
the UI; the user always picks the final in/out range.
"""

from typing import Any, Dict, List, Optional

DEFAULT_WINDOW_SEC = 30.0
SCAN_STEP_SEC = 1.0


def _flatten_words(segments: List[Dict[str, Any]]) -> List[Dict[str, float]]:
    words = []
    for segment in segments:
        for word in segment.get("words") or []:
            words.append({"start": float(word["start"]), "end": float(word["end"])})
    words.sort(key=lambda w: w["start"])
    return words


def suggest_highlight(
    transcript: Dict[str, Any],
    duration_sec: float,
    window_sec: float = DEFAULT_WINDOW_SEC,
) -> Optional[Dict[str, float]]:
    """Return {"start", "end"} of the densest speech window, or None.

    None when there are no words or the clip already fits in the window
    (nothing to suggest — take it whole).
    """
    words = _flatten_words(transcript.get("segments") or [])
    if not words or duration_sec <= window_sec:
        return None

    best_start = 0.0
    best_count = -1
    t = 0.0
    while t + window_sec <= duration_sec + SCAN_STEP_SEC / 2:
        count = sum(1 for w in words if t <= w["start"] < t + window_sec)
        if count > best_count:
            best_count = count
            best_start = t
        t += SCAN_STEP_SEC

    if best_count <= 0:
        return None

    end = min(best_start + window_sec, duration_sec)
    return {"start": round(best_start, 2), "end": round(end, 2)}

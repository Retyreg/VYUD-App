"""faster-whisper transcription with word-level timestamps.

Imported lazily and only by the worker process — the API process never loads
CTranslate2. Model choice is env-driven so the same code runs on a CPU VPS
(small/medium + int8) or a GPU box (large-v3).

Env:
  WHISPER_MODEL         model name (default: small)
  WHISPER_DEVICE        cpu | cuda (default: cpu)
  WHISPER_COMPUTE_TYPE  int8 | float16 | ... (default: int8)
"""

import logging
import os
from typing import Any, Dict

logger = logging.getLogger(__name__)

_model = None


def _get_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel  # heavy import, worker-only

        name = os.getenv("WHISPER_MODEL", "small")
        device = os.getenv("WHISPER_DEVICE", "cpu")
        compute = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
        logger.info("Loading whisper model=%s device=%s compute=%s", name, device, compute)
        _model = WhisperModel(name, device=device, compute_type=compute)
    return _model


def transcribe_file(path: str) -> Dict[str, Any]:
    """Blocking transcription (run via asyncio.to_thread in the worker).

    Returns {"language", "segments": [{start, end, text,
    words: [{start, end, word}]}]} — the shape stored in reel_jobs.transcript.
    """
    model = _get_model()
    segments_iter, info = model.transcribe(
        path,
        word_timestamps=True,
        vad_filter=True,
    )

    segments = []
    for seg in segments_iter:
        segments.append(
            {
                "start": round(float(seg.start), 3),
                "end": round(float(seg.end), 3),
                "text": seg.text.strip(),
                "words": [
                    {
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                        "word": w.word.strip(),
                    }
                    for w in (seg.words or [])
                ],
            }
        )

    return {"language": info.language, "segments": segments}

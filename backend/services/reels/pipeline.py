"""Reels job pipeline — the two heavy stages the worker executes.

  transcribe_stage: uploaded      -> range   (probe + faster-whisper + hint)
  render_stage:     render_queued -> done    (ASS + ffmpeg + thumbnail)

Each stage takes a claimed reel_jobs row, does its work in a temp dir, and
returns the fields to PATCH onto the job. Failures raise; the worker owns
status transitions, retries and error recording.
"""

import asyncio
import logging
import os
import subprocess
import tempfile
from typing import Any, Dict

from services.reels import storage
from services.reels.ass_builder import build_ass
from services.reels.ffmpeg_cmd import (
    build_probe_cmd,
    build_render_cmd,
    build_thumbnail_cmd,
    parse_probe_output,
)
from services.reels.highlight import suggest_highlight

logger = logging.getLogger(__name__)

RENDER_TIMEOUT_SEC = int(os.getenv("REELS_RENDER_TIMEOUT_SEC", "1800"))


def _run(cmd, timeout=RENDER_TIMEOUT_SEC) -> str:
    """Blocking subprocess run; raises RuntimeError with stderr on failure."""
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(
            f"{cmd[0]} failed ({proc.returncode}): {proc.stderr.strip()[-2000:]}"
        )
    return proc.stdout


async def transcribe_stage(job: Dict[str, Any]) -> Dict[str, Any]:
    """Download source, probe dimensions, transcribe, suggest a highlight."""
    from services.reels.transcribe import transcribe_file  # worker-only import

    with tempfile.TemporaryDirectory(prefix="reel-tx-") as tmp:
        ext = os.path.splitext(job["source_url"])[1] or ".mp4"
        src = os.path.join(tmp, f"source{ext}")
        await storage.download_to(job["source_url"], src)

        probe_raw = await asyncio.to_thread(_run, build_probe_cmd(src), 120)
        probe = parse_probe_output(probe_raw)
        if not probe["has_audio"]:
            transcript: Dict[str, Any] = {"language": None, "segments": []}
        else:
            transcript = await asyncio.to_thread(transcribe_file, src)

    highlight = suggest_highlight(transcript, probe["duration_sec"])
    if highlight:
        transcript["highlight"] = highlight

    return {
        "duration_sec": probe["duration_sec"],
        "source_width": probe["width"],
        "source_height": probe["height"],
        "language": transcript.get("language"),
        "transcript": transcript,
    }


async def render_stage(job: Dict[str, Any]) -> Dict[str, Any]:
    """Trim + 9:16 layout + karaoke subtitles + hook plate -> MP4 + thumbnail."""
    transcript = job.get("transcript") or {"segments": []}
    trim_start = job.get("trim_start_sec")
    trim_end = job.get("trim_end_sec")

    with tempfile.TemporaryDirectory(prefix="reel-render-") as tmp:
        ext = os.path.splitext(job["source_url"])[1] or ".mp4"
        src = os.path.join(tmp, f"source{ext}")
        await storage.download_to(job["source_url"], src)

        music = None
        music_key = job.get("music_url")
        if music_key:
            # Defense-in-depth (the router validates too): the worker downloads
            # with the service key, so never touch keys outside the job owner's
            # namespace.
            if ".." in music_key or not music_key.startswith(f"reels/{job['user_id']}/"):
                raise RuntimeError(f"music_url outside owner namespace: {music_key!r}")
            music = os.path.join(tmp, "music")
            await storage.download_to(music_key, music)

        probe_raw = await asyncio.to_thread(_run, build_probe_cmd(src), 120)
        probe = parse_probe_output(probe_raw)

        ass_path = os.path.join(tmp, "captions.ass")
        with open(ass_path, "w", encoding="utf-8") as f:
            f.write(
                build_ass(
                    transcript,
                    theme=job.get("caption_theme"),
                    hook_text=job.get("hook_text"),
                    trim_start_sec=float(trim_start or 0.0),
                    trim_end_sec=float(trim_end) if trim_end is not None else None,
                )
            )

        out_path = os.path.join(tmp, "output.mp4")
        render_cmd = build_render_cmd(
            source_path=src,
            ass_path=ass_path,
            output_path=out_path,
            layout=job.get("layout") or "blur_pad",
            trim_start_sec=float(trim_start) if trim_start is not None else None,
            trim_end_sec=float(trim_end) if trim_end is not None else None,
            music_path=music,
            has_audio=probe["has_audio"],
        )
        await asyncio.to_thread(_run, render_cmd)

        thumb_path = os.path.join(tmp, "thumb.jpg")
        await asyncio.to_thread(_run, build_thumbnail_cmd(out_path, thumb_path), 120)

        out_key = storage.object_key(job["user_id"], job["id"], "output.mp4")
        thumb_key = storage.object_key(job["user_id"], job["id"], "thumb.jpg")
        output_url = await storage.upload_file(out_key, out_path, "video/mp4")
        thumbnail_url = await storage.upload_file(thumb_key, thumb_path, "image/jpeg")

    return {"output_url": output_url, "thumbnail_url": thumbnail_url, "error": None}

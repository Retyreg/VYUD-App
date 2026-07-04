"""Assemble ffmpeg/ffprobe argument lists for the Reels pipeline.

Pure argv builders (no subprocess here) so unit tests can assert the exact
commands. Execution lives in pipeline.py.
"""

import json
import os
from typing import Any, Dict, List, Optional

from services.reels.theme import CANVAS_H, CANVAS_W

OUTPUT_FPS = 30


def ffmpeg_bin() -> str:
    """Binary override — some local builds lack libass; prod uses apt ffmpeg."""
    return os.getenv("FFMPEG_BIN", "ffmpeg")


def ffprobe_bin() -> str:
    return os.getenv("FFPROBE_BIN", "ffprobe")


def _escape_filter_path(path: str) -> str:
    r"""Escape a filename for use inside a filtergraph (ass=...).

    ffmpeg filter args treat \ : ' as special; our temp paths are plain POSIX
    but escape defensively anyway.
    """
    return path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def build_video_filter(layout: str, ass_path: str) -> str:
    """9:16 layout chain + burned-in ASS subtitles.

    blur_pad: source scaled to fit, centered over a blurred cover-scaled copy.
    crop:     source cover-scaled and center-cropped to 1080x1920.
    """
    ass = f"ass={_escape_filter_path(ass_path)}"
    if layout == "crop":
        return (
            f"[0:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=increase,"
            f"crop={CANVAS_W}:{CANVAS_H},fps={OUTPUT_FPS},{ass}[v]"
        )
    if layout == "blur_pad":
        return (
            "[0:v]split=2[bg][fg];"
            f"[bg]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=increase,"
            f"crop={CANVAS_W}:{CANVAS_H},boxblur=luma_radius=24:luma_power=2:chroma_radius=12:chroma_power=2[bgb];"
            f"[fg]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease[fgs];"
            f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,fps={OUTPUT_FPS},{ass}[v]"
        )
    raise ValueError(f"Unknown layout: {layout!r}")


def build_render_cmd(
    source_path: str,
    ass_path: str,
    output_path: str,
    layout: str = "blur_pad",
    trim_start_sec: Optional[float] = None,
    trim_end_sec: Optional[float] = None,
    music_path: Optional[str] = None,
    has_audio: bool = True,
) -> List[str]:
    """Full render command: trim -> 9:16 -> subtitles -> H.264/AAC MP4."""
    cmd: List[str] = [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error"]

    # Input-side trim: fast seek, and ASS timings are already trim-relative.
    if trim_start_sec is not None and trim_start_sec > 0:
        cmd += ["-ss", f"{trim_start_sec:.3f}"]
    if trim_end_sec is not None:
        cmd += ["-to", f"{trim_end_sec:.3f}"]
    cmd += ["-i", source_path]

    if music_path:
        # Background track loops under the voice at reduced volume.
        cmd += ["-stream_loop", "-1", "-i", music_path]

    filters = [build_video_filter(layout, ass_path)]
    if music_path and has_audio:
        filters.append(
            "[1:a]volume=0.25[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]"
        )
        audio_map = "[a]"
    elif music_path:
        filters.append("[1:a]volume=0.6[a]")
        audio_map = "[a]"
    else:
        audio_map = "0:a?"

    cmd += ["-filter_complex", ";".join(filters)]
    cmd += ["-map", "[v]", "-map", audio_map]
    cmd += [
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        "-shortest",
        output_path,
    ]
    return cmd


def build_thumbnail_cmd(video_path: str, thumb_path: str, at_sec: float = 1.0) -> List[str]:
    return [
        ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0.0, at_sec):.3f}",
        "-i", video_path,
        "-frames:v", "1",
        "-vf", f"scale={CANVAS_W // 2}:{CANVAS_H // 2}",
        thumb_path,
    ]


def build_probe_cmd(video_path: str) -> List[str]:
    return [
        ffprobe_bin(), "-v", "error",
        "-show_streams", "-show_format",
        "-of", "json",
        video_path,
    ]


def parse_probe_output(raw: str) -> Dict[str, Any]:
    """Extract duration/width/height/has_audio from `ffprobe -of json` output."""
    data = json.loads(raw)
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None and streams:
        video = streams[0]
    duration = float((data.get("format") or {}).get("duration") or 0.0)
    return {
        "duration_sec": duration,
        "width": int(video.get("width") or 0) if video else 0,
        "height": int(video.get("height") or 0) if video else 0,
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
    }

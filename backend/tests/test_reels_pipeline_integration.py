"""Integration: render_stage produces a real 1080x1920 MP4 from a tiny sample.

Runs actual ffmpeg (skipped when not installed). Storage is faked with local
file copies; the transcript is synthetic — transcription itself is covered by
unit tests and exercised on the VPS.
"""

import asyncio
import json
import os
import shutil
import subprocess

import pytest


def _has_ass_filter(binary: str) -> bool:
    try:
        out = subprocess.run(
            [binary, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=30
        ).stdout
    except Exception:
        return False
    return any(line.split()[1:2] == ["ass"] for line in out.splitlines())


def _find_ass_capable_ffmpeg():
    """Some local builds (e.g. slim homebrew bottles) lack libass; fall back to
    the static binary bundled with imageio_ffmpeg if present."""
    candidates = [os.getenv("FFMPEG_BIN"), shutil.which("ffmpeg")]
    try:
        import imageio_ffmpeg

        candidates.append(imageio_ffmpeg.get_ffmpeg_exe())
    except ImportError:
        candidates.append(
            "/opt/miniconda3/lib/python3.13/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1"
        )
    for c in candidates:
        if c and os.path.exists(c) and _has_ass_filter(c):
            return c
    return None


FFMPEG = _find_ass_capable_ffmpeg()
FFPROBE = shutil.which("ffprobe")
pytestmark = pytest.mark.skipif(
    FFMPEG is None or FFPROBE is None,
    reason="no ffmpeg with libass (ass filter) available",
)


@pytest.fixture(autouse=True)
def _ffmpeg_env(monkeypatch):
    if FFMPEG:
        monkeypatch.setenv("FFMPEG_BIN", FFMPEG)
    if FFPROBE:
        monkeypatch.setenv("FFPROBE_BIN", FFPROBE)


@pytest.fixture()
def sample_video(tmp_path):
    """3s 640x360 test clip with a tone — landscape, like a screen recording."""
    path = tmp_path / "sample.mp4"
    subprocess.run(
        [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=3",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(path),
        ],
        check=True,
    )
    return path


def _fake_storage(monkeypatch, tmp_path, source):
    uploads = {}

    async def download_to(key, dest):
        shutil.copy(source, dest)

    async def upload_file(key, path, content_type):
        dest = tmp_path / os.path.basename(key)
        shutil.copy(path, dest)
        uploads[key] = str(dest)
        return f"https://cdn.example/{key}"

    from services.reels import pipeline

    monkeypatch.setattr(pipeline.storage, "download_to", download_to)
    monkeypatch.setattr(pipeline.storage, "upload_file", upload_file)
    return uploads


TRANSCRIPT = {
    "language": "ru",
    "segments": [
        {
            "start": 0.2, "end": 2.6, "text": "привет мир это тест",
            "words": [
                {"start": 0.2, "end": 0.6, "word": "привет"},
                {"start": 0.7, "end": 1.1, "word": "мир"},
                {"start": 1.4, "end": 1.8, "word": "это"},
                {"start": 2.0, "end": 2.6, "word": "тест"},
            ],
        }
    ],
}


def test_render_stage_outputs_vertical_mp4(monkeypatch, tmp_path, sample_video):
    from services.reels.pipeline import render_stage

    uploads = _fake_storage(monkeypatch, tmp_path, sample_video)

    job = {
        "id": "job-int",
        "user_id": "u1",
        "source_url": "reels/u1/job-int/source.mp4",
        "transcript": TRANSCRIPT,
        "hook_text": "Смотри!",
        "layout": "blur_pad",
        "caption_theme": None,
        "trim_start_sec": None,
        "trim_end_sec": None,
        "music_url": None,
    }

    fields = asyncio.run(render_stage(job))

    assert fields["output_url"].endswith("output.mp4")
    assert fields["thumbnail_url"].endswith("thumb.jpg")

    out_local = uploads["reels/u1/job-int/output.mp4"]
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", out_local],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(probe.stdout)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"]) == (1080, 1920)
    assert video["codec_name"] == "h264"
    assert any(s["codec_type"] == "audio" for s in data["streams"])
    assert os.path.exists(uploads["reels/u1/job-int/thumb.jpg"])


def test_render_stage_respects_trim(monkeypatch, tmp_path, sample_video):
    from services.reels.pipeline import render_stage

    uploads = _fake_storage(monkeypatch, tmp_path, sample_video)

    job = {
        "id": "job-trim",
        "user_id": "u1",
        "source_url": "reels/u1/job-trim/source.mp4",
        "transcript": TRANSCRIPT,
        "hook_text": None,
        "layout": "crop",
        "caption_theme": None,
        "trim_start_sec": 1.0,
        "trim_end_sec": 2.5,
        "music_url": None,
    }

    asyncio.run(render_stage(job))

    out_local = uploads["reels/u1/job-trim/output.mp4"]
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-of", "json", out_local],
        capture_output=True, text=True, check=True,
    )
    duration = float(json.loads(probe.stdout)["format"]["duration"])
    assert 1.0 <= duration <= 2.2  # ~1.5s ± container overhead

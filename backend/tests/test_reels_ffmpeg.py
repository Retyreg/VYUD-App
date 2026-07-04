"""Unit tests: ffmpeg/ffprobe argv builders."""

import json

import pytest

from services.reels.ffmpeg_cmd import (
    build_render_cmd,
    build_thumbnail_cmd,
    build_video_filter,
    parse_probe_output,
)


def test_blur_pad_filter_scales_and_overlays():
    f = build_video_filter("blur_pad", "/tmp/c.ass")
    assert "force_original_aspect_ratio=increase" in f
    assert "force_original_aspect_ratio=decrease" in f
    assert "boxblur" in f
    assert "overlay=(W-w)/2:(H-h)/2" in f
    assert "1080:1920" in f
    assert "ass=/tmp/c.ass" in f


def test_crop_filter_center_crops():
    f = build_video_filter("crop", "/tmp/c.ass")
    assert "crop=1080:1920" in f
    assert "boxblur" not in f


def test_unknown_layout_raises():
    with pytest.raises(ValueError):
        build_video_filter("zoom", "/tmp/c.ass")


def test_render_cmd_defaults():
    cmd = build_render_cmd("/tmp/in.mp4", "/tmp/c.ass", "/tmp/out.mp4")
    assert cmd[0] == "ffmpeg"
    assert "-ss" not in cmd and "-to" not in cmd
    # H.264 + AAC + streamable MP4 at 30fps.
    for flag in ("libx264", "aac", "+faststart", "yuv420p"):
        assert flag in cmd
    assert "fps=30" in cmd[cmd.index("-filter_complex") + 1]
    # No music: map source audio if present.
    assert cmd[cmd.index("-map", cmd.index("-map") + 1) + 1] == "0:a?"


def test_render_cmd_trim_is_input_side():
    cmd = build_render_cmd(
        "/tmp/in.mp4", "/tmp/c.ass", "/tmp/out.mp4",
        trim_start_sec=12.5, trim_end_sec=42.0,
    )
    i = cmd.index("-i")
    assert cmd.index("-ss") < i and cmd[cmd.index("-ss") + 1] == "12.500"
    assert cmd.index("-to") < i and cmd[cmd.index("-to") + 1] == "42.000"


def test_render_cmd_with_music_mixes_audio():
    cmd = build_render_cmd(
        "/tmp/in.mp4", "/tmp/c.ass", "/tmp/out.mp4",
        music_path="/tmp/track.mp3", has_audio=True,
    )
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "amix=inputs=2" in graph
    assert "-stream_loop" in cmd
    assert "[a]" in cmd  # mixed audio is mapped


def test_render_cmd_music_only_when_source_silent():
    cmd = build_render_cmd(
        "/tmp/in.mp4", "/tmp/c.ass", "/tmp/out.mp4",
        music_path="/tmp/track.mp3", has_audio=False,
    )
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "amix" not in graph
    assert "volume=0.6" in graph


def test_thumbnail_cmd_single_frame():
    cmd = build_thumbnail_cmd("/tmp/out.mp4", "/tmp/t.jpg", at_sec=1.0)
    assert "-frames:v" in cmd
    assert cmd[-1] == "/tmp/t.jpg"


def test_parse_probe_output():
    raw = json.dumps(
        {
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080},
                {"codec_type": "audio"},
            ],
            "format": {"duration": "63.4"},
        }
    )
    probe = parse_probe_output(raw)
    assert probe == {
        "duration_sec": 63.4,
        "width": 1920,
        "height": 1080,
        "has_audio": True,
    }

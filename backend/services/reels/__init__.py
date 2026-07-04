"""Reels Studio — self-hosted vertical video pipeline.

faster-whisper (word timestamps) + FFmpeg/libass (karaoke subtitles, 9:16
layout, hook plate). Heavy work runs in the standalone worker process
(backend/reels_worker.py), never in HTTP handlers.
"""

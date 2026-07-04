"""Reels Studio worker — standalone process for transcription and rendering.

Run alongside the API (separate systemd unit) so whisper/ffmpeg never block
HTTP handlers:

    cd backend && python reels_worker.py

Polls reel_jobs and drives the two heavy stages:

    uploaded      -> transcribing -> range
    render_queued -> rendering    -> done

Failures retry up to jobs.MAX_RETRIES, then land in `failed`. A periodic
sweep resets jobs orphaned in an in-flight status by a dead worker, so
nothing hangs forever.

Env: SUPABASE_URL, SUPABASE_SERVICE_KEY, WHISPER_MODEL (small|medium|large-v3),
     REELS_POLL_SEC, REELS_STALE_MINUTES.
"""

import asyncio
import logging
import os

from dotenv import load_dotenv

load_dotenv()

from services.reels import jobs, pipeline  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("reels_worker")

POLL_SEC = float(os.getenv("REELS_POLL_SEC", "5"))
# The sweep must never reset a job whose ffmpeg is still legitimately running,
# so keep it comfortably above the render timeout.
_RENDER_TIMEOUT_MIN = int(os.getenv("REELS_RENDER_TIMEOUT_SEC", "1800")) // 60
STALE_MINUTES = max(int(os.getenv("REELS_STALE_MINUTES", "45")), _RENDER_TIMEOUT_MIN + 15)
SWEEP_EVERY_LOOPS = 12  # sweep roughly once a minute at the default poll


async def _run_stage(job, stage, done_status: str, back_to: str) -> None:
    try:
        fields = await stage(job)
        await jobs.update_job(job["id"], {**fields, "status": done_status, "error": None})
        logger.info("Reel job %s -> %s", job["id"], done_status)
    except Exception as e:  # noqa: BLE001 — any stage failure goes to retry/failed
        await jobs.fail_or_retry(job, back_to, str(e))


async def process_once() -> bool:
    """Claim and run at most one stage; True if any work was done."""
    job = await jobs.claim_next("uploaded", "transcribing")
    if job:
        logger.info("Transcribing reel job %s", job["id"])
        await _run_stage(job, pipeline.transcribe_stage, "range", "uploaded")
        return True

    job = await jobs.claim_next("render_queued", "rendering")
    if job:
        logger.info("Rendering reel job %s", job["id"])
        await _run_stage(job, pipeline.render_stage, "done", "render_queued")
        return True

    return False


async def main() -> None:
    if not os.getenv("SUPABASE_URL") or not os.getenv("SUPABASE_SERVICE_KEY"):
        raise SystemExit("SUPABASE_URL and SUPABASE_SERVICE_KEY are required")

    logger.info("Reels worker started (poll=%ss, stale=%smin)", POLL_SEC, STALE_MINUTES)
    loops = 0
    while True:
        try:
            if loops % SWEEP_EVERY_LOOPS == 0:
                reset = await jobs.sweep_stale(STALE_MINUTES)
                if reset:
                    logger.warning("Reset %d stale reel jobs: %s", len(reset), reset)
            worked = await process_once()
        except Exception as e:  # noqa: BLE001 — the loop must survive anything
            logger.error("Worker loop error: %s", e)
            worked = False
        loops += 1
        if not worked:
            await asyncio.sleep(POLL_SEC)


if __name__ == "__main__":
    asyncio.run(main())

"""
AI TV Studio — Worker process.

Polls the backend for pending VideoJobs, submits each to the configured
video generation service via browser automation, downloads the result,
and reports success/failure back to the backend.
"""
import asyncio
import logging
import os
from pathlib import Path

import httpx

from worker.config import settings
from worker.services.service_factory import get_video_service

logging.basicConfig(level=settings.log_level.upper())
logger = logging.getLogger("worker")

POLL_URL = f"{settings.backend_url}/jobs/pending"
COMPLETE_URL = f"{settings.backend_url}/jobs/{{job_id}}/complete"
FAIL_URL = f"{settings.backend_url}/jobs/{{job_id}}/fail"
SCENE_URL = f"{settings.backend_url}/scenes/{{scene_id}}"

# Maximum attempts to poll a single generation before giving up
MAX_POLL_ATTEMPTS = 60
POLL_DELAY = 15  # seconds between status polls


async def process_job(client: httpx.AsyncClient, job: dict, svc) -> None:
    job_id = job["id"]
    scene_id = job["scene_id"]

    # Fetch scene to get the video prompt
    resp = await client.get(SCENE_URL.format(scene_id=scene_id))
    if resp.status_code != 200:
        logger.error("Could not fetch scene %s: %s", scene_id, resp.text)
        return
    scene = resp.json()
    prompt = scene.get("video_prompt", "")
    if not prompt:
        await _fail(client, job_id, "Scene has no video_prompt")
        return

    logger.info("Processing job %s for scene %s", job_id, scene_id)

    try:
        external_id = await svc.submit_prompt(prompt, duration_seconds=10)
    except Exception as exc:
        await _fail(client, job_id, f"submit_prompt error: {exc}")
        return

    # Poll until done
    for attempt in range(MAX_POLL_ATTEMPTS):
        await asyncio.sleep(POLL_DELAY)
        try:
            result = await svc.poll_status(external_id)
        except Exception as exc:
            logger.warning("Poll attempt %d failed for job %s: %s", attempt + 1, job_id, exc)
            continue

        if result.status == "done":
            output_path = str(
                Path(settings.media_dir) / "clips" / f"scene_{scene_id}_{external_id}.mp4"
            )
            try:
                clip_path = await svc.download(result.download_url, output_path)
            except Exception as exc:
                await _fail(client, job_id, f"download error: {exc}")
                return

            await client.post(
                COMPLETE_URL.format(job_id=job_id),
                json={"clip_path": clip_path},
            )
            logger.info("Job %s complete → %s", job_id, clip_path)
            return

        if result.status == "error":
            await _fail(client, job_id, result.error or "generation error")
            return

        logger.info("Job %s still processing (attempt %d/%d)", job_id, attempt + 1, MAX_POLL_ATTEMPTS)

    await _fail(client, job_id, f"Timed out after {MAX_POLL_ATTEMPTS} polling attempts")


async def _fail(client: httpx.AsyncClient, job_id: int, reason: str) -> None:
    logger.error("Job %s failed: %s", job_id, reason)
    await client.post(FAIL_URL.format(job_id=job_id), json={"error_message": reason})


async def run_worker() -> None:
    logger.info("Worker starting — service: %s  backend: %s", settings.video_service, settings.backend_url)

    svc = get_video_service()
    await svc.login()
    logger.info("Logged in to %s", settings.video_service)

    async with httpx.AsyncClient(timeout=30) as client:
        while True:
            try:
                resp = await client.get(POLL_URL)
                if resp.status_code == 200:
                    pending = resp.json()
                    if pending:
                        logger.info("Found %d pending job(s)", len(pending))
                        # Process jobs sequentially to avoid flooding the service
                        for job in pending:
                            await process_job(client, job, svc)
                    else:
                        logger.debug("No pending jobs, sleeping %ds", settings.poll_interval_seconds)
                else:
                    logger.warning("Backend poll returned %s", resp.status_code)
            except Exception as exc:
                logger.exception("Worker loop error: %s", exc)

            await asyncio.sleep(settings.poll_interval_seconds)


if __name__ == "__main__":
    asyncio.run(run_worker())

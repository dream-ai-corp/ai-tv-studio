"""
Episodes router.

GET  /episodes/season/{season_id}   → list episodes for a season
GET  /episodes/{id}                 → episode detail with scenes
POST /episodes/{id}/queue-all       → queue all scenes with prompts for video generation
POST /episodes/{id}/compile         → compile all downloaded clips into episode file
"""
import logging
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.config import settings
from app.database import get_session
from app.models import Episode, EpisodeRead, JobStatus, Scene, Season, VideoJob
from app.services.video_compiler import VideoCompiler


class QueueAllResult(BaseModel):
    queued: int
    skipped: int

router = APIRouter(prefix="/episodes", tags=["episodes"])
logger = logging.getLogger(__name__)


@router.get("/season/{season_id}", response_model=list[EpisodeRead])
def list_episodes(season_id: int, session: Session = Depends(get_session)):
    season = session.get(Season, season_id)
    if not season:
        raise HTTPException(status_code=404, detail="Season not found")
    return session.exec(select(Episode).where(Episode.season_id == season_id)).all()


@router.get("/{episode_id}", response_model=EpisodeRead)
def get_episode(episode_id: int, session: Session = Depends(get_session)):
    ep = session.get(Episode, episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found")
    return ep


@router.post("/{episode_id}/queue-all", response_model=QueueAllResult)
def queue_all_scenes(episode_id: int, session: Session = Depends(get_session)):
    """Queue all scenes with video prompts for video generation. Skips already-queued scenes."""
    ep = session.get(Episode, episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found")

    scenes = session.exec(
        select(Scene).where(Scene.episode_id == episode_id).order_by(Scene.number)
    ).all()

    queued = 0
    skipped = 0

    for scene in scenes:
        if not scene.video_prompt:
            skipped += 1
            continue

        existing = session.exec(
            select(VideoJob).where(VideoJob.scene_id == scene.id)
        ).first()

        if existing and existing.status not in (JobStatus.done, JobStatus.error):
            skipped += 1
            continue

        job = VideoJob(scene_id=scene.id, status=JobStatus.pending)
        session.add(job)
        scene.status = JobStatus.queued_video
        session.add(scene)
        queued += 1

    session.commit()
    return QueueAllResult(queued=queued, skipped=skipped)


@router.post("/{episode_id}/compile", response_model=EpisodeRead)
async def compile_episode(
    episode_id: int,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    ep = session.get(Episode, episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found")

    scenes = session.exec(
        select(Scene).where(Scene.episode_id == episode_id).order_by(Scene.number)
    ).all()
    clips = [s.clip_path for s in scenes if s.clip_path]
    if not clips:
        raise HTTPException(status_code=400, detail="No downloaded clips available for this episode")

    ep.status = JobStatus.compiling
    session.add(ep)
    session.commit()
    session.refresh(ep)

    background_tasks.add_task(_do_compile, episode_id, clips)
    return ep


async def _do_compile(episode_id: int, clip_paths: list[str]) -> None:
    from app.database import engine
    from sqlmodel import Session

    with Session(engine) as session:
        ep = session.get(Episode, episode_id)
        if not ep:
            return

        output_path = str(Path(settings.media_dir) / "episodes" / f"episode_{episode_id}.mp4")
        compiler = VideoCompiler()
        try:
            await compiler.compile_episode(clip_paths, output_path)
            ep.output_path = output_path
            ep.status = JobStatus.done
        except Exception as exc:
            logger.exception("Compile failed for episode %s: %s", episode_id, exc)
            ep.status = JobStatus.error

        session.add(ep)
        session.commit()

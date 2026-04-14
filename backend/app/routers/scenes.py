"""
Scenes router.

GET  /scenes/episode/{episode_id}   → list scenes for an episode
GET  /scenes/{id}                   → scene detail
PUT  /scenes/{id}/prompt            → update video prompt
POST /scenes/{id}/queue-video       → manually queue a scene for video generation
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.models import Episode, JobStatus, Scene, SceneRead, VideoJob

router = APIRouter(prefix="/scenes", tags=["scenes"])


class PromptUpdate(BaseModel):
    video_prompt: str


@router.get("/episode/{episode_id}", response_model=list[SceneRead])
def list_scenes(episode_id: int, session: Session = Depends(get_session)):
    ep = session.get(Episode, episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found")
    return session.exec(
        select(Scene).where(Scene.episode_id == episode_id).order_by(Scene.number)
    ).all()


@router.get("/{scene_id}", response_model=SceneRead)
def get_scene(scene_id: int, session: Session = Depends(get_session)):
    scene = session.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    return scene


@router.put("/{scene_id}/prompt", response_model=SceneRead)
def update_prompt(
    scene_id: int,
    body: PromptUpdate,
    session: Session = Depends(get_session),
):
    scene = session.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    scene.video_prompt = body.video_prompt
    session.add(scene)
    session.commit()
    session.refresh(scene)
    return scene


@router.post("/{scene_id}/queue-video", response_model=SceneRead)
def queue_video(scene_id: int, session: Session = Depends(get_session)):
    scene = session.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    if not scene.video_prompt:
        raise HTTPException(status_code=400, detail="Scene has no video prompt — generate one first")

    existing = session.exec(
        select(VideoJob).where(VideoJob.scene_id == scene_id)
    ).first()
    if existing and existing.status not in (JobStatus.done, JobStatus.error):
        raise HTTPException(status_code=409, detail=f"Video job already {existing.status}")

    job = VideoJob(scene_id=scene_id, status=JobStatus.pending)
    session.add(job)
    scene.status = JobStatus.queued_video
    session.add(scene)
    session.commit()
    session.refresh(scene)
    return scene

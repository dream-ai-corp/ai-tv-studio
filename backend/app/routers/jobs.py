"""
Jobs router — video generation job tracking.

GET  /jobs/                         → list all video jobs
GET  /jobs/{id}                     → job detail
GET  /jobs/pending                  → list pending jobs (polled by worker)
POST /jobs/{id}/complete            → worker reports success (with clip path)
POST /jobs/{id}/fail                → worker reports failure
POST /episodes/{episode_id}/queue-all → queue all pending scenes in an episode
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.models import Episode, JobStatus, Scene, VideoJob, VideoJobRead

router = APIRouter(tags=["jobs"])


class CompletePayload(BaseModel):
    clip_path: str


class FailPayload(BaseModel):
    error_message: str


# ── Job management ─────────────────────────────────────────────────────────


@router.get("/jobs/", response_model=list[VideoJobRead])
def list_jobs(session: Session = Depends(get_session)):
    return session.exec(select(VideoJob)).all()


@router.get("/jobs/pending", response_model=list[VideoJobRead])
def pending_jobs(session: Session = Depends(get_session)):
    return session.exec(
        select(VideoJob).where(VideoJob.status == JobStatus.pending)
    ).all()


@router.get("/jobs/{job_id}", response_model=VideoJobRead)
def get_job(job_id: int, session: Session = Depends(get_session)):
    job = session.get(VideoJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/jobs/{job_id}/complete", response_model=VideoJobRead)
def complete_job(
    job_id: int,
    body: CompletePayload,
    session: Session = Depends(get_session),
):
    job = session.get(VideoJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.status = JobStatus.done
    session.add(job)

    scene = session.get(Scene, job.scene_id)
    if scene:
        scene.clip_path = body.clip_path
        scene.status = JobStatus.done
        session.add(scene)

    session.commit()
    session.refresh(job)
    return job


@router.post("/jobs/{job_id}/fail", response_model=VideoJobRead)
def fail_job(
    job_id: int,
    body: FailPayload,
    session: Session = Depends(get_session),
):
    job = session.get(VideoJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.status = JobStatus.error
    job.error_message = body.error_message
    session.add(job)

    scene = session.get(Scene, job.scene_id)
    if scene:
        scene.status = JobStatus.error
        session.add(scene)

    session.commit()
    session.refresh(job)
    return job


# ── Bulk queue ─────────────────────────────────────────────────────────────


@router.post("/episodes/{episode_id}/queue-all")
def queue_all_scenes(episode_id: int, session: Session = Depends(get_session)):
    ep = session.get(Episode, episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found")

    scenes = session.exec(
        select(Scene)
        .where(Scene.episode_id == episode_id)
        .where(Scene.status == JobStatus.pending)
    ).all()

    created = 0
    for scene in scenes:
        if not scene.video_prompt:
            continue
        existing = session.exec(
            select(VideoJob).where(VideoJob.scene_id == scene.id)
        ).first()
        if existing:
            continue
        job = VideoJob(scene_id=scene.id, status=JobStatus.pending)
        session.add(job)
        scene.status = JobStatus.queued_video
        session.add(scene)
        created += 1

    session.commit()
    return {"queued": created, "episode_id": episode_id}

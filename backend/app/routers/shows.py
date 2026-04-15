"""
Shows router — CRUD + story generation trigger.

POST /shows/          → create show + kick off story generation
GET  /shows/          → list all shows
GET  /shows/{id}      → show detail with seasons
DELETE /shows/{id}    → delete show and all children
"""
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlmodel import Session, select

from app.database import get_session
from app.models import (
    Episode,
    GenerationStatus,
    JobStatus,
    Scene,
    Season,
    Show,
    ShowCreate,
    ShowRead,
)
from app.services.story_generator import StoryGenerator

router = APIRouter(prefix="/shows", tags=["shows"])
logger = logging.getLogger(__name__)


@router.post("/", response_model=ShowRead)
async def create_show(
    payload: ShowCreate,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    show = Show(**payload.model_dump(), generation_status=GenerationStatus.generating)
    session.add(show)
    session.commit()
    session.refresh(show)
    background_tasks.add_task(_generate_story, show.id)
    logger.info("Show %s created, story generation queued", show.id)
    return show


@router.get("/", response_model=list[ShowRead])
def list_shows(session: Session = Depends(get_session)):
    return session.exec(select(Show)).all()


@router.get("/{show_id}", response_model=ShowRead)
def get_show(show_id: int, session: Session = Depends(get_session)):
    show = session.get(Show, show_id)
    if not show:
        raise HTTPException(status_code=404, detail="Show not found")
    return show


@router.delete("/{show_id}", status_code=204)
def delete_show(show_id: int, session: Session = Depends(get_session)):
    show = session.get(Show, show_id)
    if not show:
        raise HTTPException(status_code=404, detail="Show not found")
    session.delete(show)
    session.commit()


# ── Background: story generation ──────────────────────────────────────────


async def _generate_story(show_id: int) -> None:
    from app.database import engine
    from sqlmodel import Session

    with Session(engine) as session:
        show = session.get(Show, show_id)
        if not show:
            logger.error("Story generation: show %s not found", show_id)
            return

        logger.info("Generating story for show %s: %s", show_id, show.title)
        generator = StoryGenerator()
        try:
            outline = await generator.generate_show(
                title=show.title,
                genre=show.genre,
                description=show.description,
                target_seasons=show.target_seasons,
                episodes_per_season=show.episodes_per_season,
                scenes_per_episode=show.scenes_per_episode,
            )
        except Exception as exc:
            logger.exception("Story generation failed for show %s: %s", show_id, exc)
            show.generation_status = GenerationStatus.error
            session.add(show)
            session.commit()
            return

        # Persist seasons / episodes / scenes
        for season_outline in outline.seasons:
            season = Season(
                show_id=show_id,
                number=season_outline.number,
                synopsis=season_outline.synopsis,
            )
            session.add(season)
            session.flush()

            for ep_outline in season_outline.episodes:
                episode = Episode(
                    season_id=season.id,
                    number=ep_outline.number,
                    title=ep_outline.title,
                    synopsis=ep_outline.synopsis,
                    status=JobStatus.pending,
                )
                session.add(episode)
                session.flush()

                for scene_outline in ep_outline.scenes:
                    scene = Scene(
                        episode_id=episode.id,
                        number=scene_outline.number,
                        description=scene_outline.description,
                        video_prompt=scene_outline.video_prompt,
                        status=JobStatus.pending,
                    )
                    session.add(scene)

        show.generation_status = GenerationStatus.done
        session.add(show)
        session.commit()
        logger.info("Story generation complete for show %s — %d seasons created", show_id, len(outline.seasons))

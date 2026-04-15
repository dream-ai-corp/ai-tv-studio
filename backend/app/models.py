"""
Database models for AI TV Studio.

Hierarchy: Show → Season → Episode → Scene → VideoJob
"""
from datetime import datetime
from enum import Enum
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel


# ── Enums ──────────────────────────────────────────────────────────────────


class JobStatus(str, Enum):
    pending = "pending"
    generating_story = "generating_story"
    generating_prompts = "generating_prompts"
    queued_video = "queued_video"
    generating_video = "generating_video"
    downloading = "downloading"
    compiling = "compiling"
    done = "done"
    error = "error"


class Genre(str, Enum):
    sci_fi = "sci_fi"
    fantasy = "fantasy"
    drama = "drama"
    comedy = "comedy"
    thriller = "thriller"
    horror = "horror"
    romance = "romance"
    action = "action"
    documentary = "documentary"


class GenerationStatus(str, Enum):
    pending = "pending"
    generating = "generating"
    done = "done"
    error = "error"


# ── Show ───────────────────────────────────────────────────────────────────


class ShowBase(SQLModel):
    title: str = Field(index=True)
    genre: Genre = Genre.sci_fi
    description: str = ""
    target_seasons: int = Field(default=1, ge=1, le=10)
    episodes_per_season: int = Field(default=6, ge=1, le=26)
    scenes_per_episode: int = Field(default=6, ge=1, le=20)


class Show(ShowBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    generation_status: GenerationStatus = Field(default=GenerationStatus.pending)

    seasons: list["Season"] = Relationship(back_populates="show")


class ShowCreate(ShowBase):
    pass


class ShowRead(ShowBase):
    id: int
    created_at: datetime
    generation_status: GenerationStatus


# ── Season ─────────────────────────────────────────────────────────────────


class SeasonBase(SQLModel):
    show_id: int = Field(foreign_key="show.id")
    number: int
    synopsis: str = ""


class Season(SeasonBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    show: Optional[Show] = Relationship(back_populates="seasons")
    episodes: list["Episode"] = Relationship(back_populates="season")


class SeasonRead(SeasonBase):
    id: int
    created_at: datetime


# ── Episode ────────────────────────────────────────────────────────────────


class EpisodeBase(SQLModel):
    season_id: int = Field(foreign_key="season.id")
    number: int
    title: str
    synopsis: str = ""
    status: JobStatus = JobStatus.pending


class Episode(EpisodeBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    output_path: Optional[str] = None  # final compiled episode file

    season: Optional[Season] = Relationship(back_populates="episodes")
    scenes: list["Scene"] = Relationship(back_populates="episode")


class EpisodeRead(EpisodeBase):
    id: int
    created_at: datetime
    output_path: Optional[str]


# ── Scene ──────────────────────────────────────────────────────────────────


class SceneBase(SQLModel):
    episode_id: int = Field(foreign_key="episode.id")
    number: int
    description: str
    video_prompt: str = ""
    duration_seconds: int = Field(default=10)
    status: JobStatus = JobStatus.pending


class Scene(SceneBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    clip_path: Optional[str] = None  # downloaded 10s clip file

    episode: Optional[Episode] = Relationship(back_populates="scenes")
    video_job: Optional["VideoJob"] = Relationship(back_populates="scene")


class SceneRead(SceneBase):
    id: int
    created_at: datetime
    clip_path: Optional[str]


# ── VideoJob ───────────────────────────────────────────────────────────────


class VideoJob(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    scene_id: int = Field(foreign_key="scene.id", unique=True)
    service: str = "kling"       # which video service was used
    external_id: Optional[str] = None  # ID returned by the external service
    status: JobStatus = JobStatus.pending
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    scene: Optional[Scene] = Relationship(back_populates="video_job")


class VideoJobRead(SQLModel):
    id: int
    scene_id: int
    service: str
    external_id: Optional[str]
    status: JobStatus
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime

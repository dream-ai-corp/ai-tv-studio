"""
Integration tests for the Episodes API endpoints.

Covers:
- List episodes by season
- Get episode detail
- POST /episodes/{id}/queue-all — queue all scenes for video generation
"""
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.database import get_session
from app.main import app
from app.models import Episode, JobStatus, Scene, Season, Show


# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session):
    def get_session_override():
        return session

    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture(name="episode_with_scenes")
def episode_with_scenes_fixture(session):
    """Create a show → season → episode → 3 scenes for testing."""
    show = Show(
        title="Test Show",
        genre="sci_fi",
        description="A test show",
        target_seasons=1,
        episodes_per_season=1,
        scenes_per_episode=3,
    )
    session.add(show)
    session.flush()

    season = Season(show_id=show.id, number=1, synopsis="Season one")
    session.add(season)
    session.flush()

    episode = Episode(
        season_id=season.id,
        number=1,
        title="Pilot",
        synopsis="The first episode",
        status=JobStatus.pending,
    )
    session.add(episode)
    session.flush()

    scenes = [
        Scene(
            episode_id=episode.id,
            number=i + 1,
            description=f"Scene {i + 1} description",
            video_prompt=f"Cinematic shot of scene {i + 1}, dramatic lighting",
            status=JobStatus.pending,
        )
        for i in range(3)
    ]
    for scene in scenes:
        session.add(scene)

    # One scene with NO prompt — should be skipped by queue-all
    scene_no_prompt = Scene(
        episode_id=episode.id,
        number=4,
        description="Scene without prompt",
        video_prompt="",
        status=JobStatus.pending,
    )
    session.add(scene_no_prompt)
    session.commit()

    return {"show": show, "season": season, "episode": episode, "scenes": scenes}


# ── Tests: episode list and detail ───────────────────────────────────────────


def test_list_episodes_by_season(client, episode_with_scenes):
    season_id = episode_with_scenes["season"].id
    resp = client.get(f"/episodes/season/{season_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["title"] == "Pilot"


def test_list_episodes_season_not_found(client):
    resp = client.get("/episodes/season/9999")
    assert resp.status_code == 404


def test_get_episode(client, episode_with_scenes):
    ep_id = episode_with_scenes["episode"].id
    resp = client.get(f"/episodes/{ep_id}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "Pilot"


def test_get_episode_not_found(client):
    resp = client.get("/episodes/9999")
    assert resp.status_code == 404


# ── Tests: queue-all ─────────────────────────────────────────────────────────


def test_queue_all_queues_scenes_with_prompts(client, episode_with_scenes):
    ep_id = episode_with_scenes["episode"].id
    resp = client.post(f"/episodes/{ep_id}/queue-all")
    assert resp.status_code == 200
    data = resp.json()
    # 3 scenes have prompts, 1 does not — expect 3 queued
    assert data["queued"] == 3
    assert data["skipped"] == 1


def test_queue_all_episode_not_found(client):
    resp = client.post("/episodes/9999/queue-all")
    assert resp.status_code == 404


def test_queue_all_idempotent(client, episode_with_scenes):
    """Calling queue-all twice should not create duplicate jobs."""
    ep_id = episode_with_scenes["episode"].id
    first = client.post(f"/episodes/{ep_id}/queue-all")
    assert first.status_code == 200
    assert first.json()["queued"] == 3

    second = client.post(f"/episodes/{ep_id}/queue-all")
    assert second.status_code == 200
    # Already queued — nothing new
    assert second.json()["queued"] == 0
    assert second.json()["skipped"] == 4  # all 4 skipped (3 already queued + 1 no prompt)

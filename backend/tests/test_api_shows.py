"""
Integration tests for the Shows API endpoints.

Uses an in-memory SQLite database — no external dependencies.
Background story generation is patched out so tests don't hit real LLM APIs.
"""
import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.database import get_session
from app.main import app

# ── Fixtures ────────────────────────────────────────────────────────────────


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
    # Patch story generation to avoid real LLM calls and background DB access
    with patch("app.routers.shows._generate_story", new=AsyncMock(return_value=None)):
        client = TestClient(app)
        yield client
    app.dependency_overrides.clear()


# ── Tests ─────────────────────────────────────────────────────────────────


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_create_show(client):
    payload = {
        "title": "Test Show",
        "genre": "sci_fi",
        "description": "A test show",
        "target_seasons": 1,
        "episodes_per_season": 3,
        "scenes_per_episode": 4,
    }
    resp = client.post("/shows/", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Test Show"
    assert data["id"] is not None


def test_list_shows_empty(client):
    resp = client.get("/shows/")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_shows_after_create(client):
    client.post("/shows/", json={
        "title": "S1", "genre": "fantasy", "description": "d",
        "target_seasons": 1, "episodes_per_season": 2, "scenes_per_episode": 3,
    })
    resp = client.get("/shows/")
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_get_show_not_found(client):
    resp = client.get("/shows/9999")
    assert resp.status_code == 404


def test_delete_show(client):
    create_resp = client.post("/shows/", json={
        "title": "To Delete", "genre": "drama", "description": "d",
        "target_seasons": 1, "episodes_per_season": 1, "scenes_per_episode": 1,
    })
    show_id = create_resp.json()["id"]
    del_resp = client.delete(f"/shows/{show_id}")
    assert del_resp.status_code == 204

    get_resp = client.get(f"/shows/{show_id}")
    assert get_resp.status_code == 404


def test_create_show_invalid_genre(client):
    payload = {
        "title": "Bad Genre Show",
        "genre": "nonexistent_genre",
        "description": "test",
        "target_seasons": 1,
        "episodes_per_season": 1,
        "scenes_per_episode": 1,
    }
    resp = client.post("/shows/", json=payload)
    assert resp.status_code == 422


def test_create_show_has_generation_status(client):
    """Newly created show must expose generation_status field set to 'generating'."""
    payload = {
        "title": "Status Show",
        "genre": "drama",
        "description": "A show with status",
        "target_seasons": 1,
        "episodes_per_season": 2,
        "scenes_per_episode": 3,
    }
    resp = client.post("/shows/", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "generation_status" in data
    assert data["generation_status"] == "generating"


def test_list_shows_includes_generation_status(client):
    """Show list must include generation_status on each item."""
    client.post("/shows/", json={
        "title": "Listed Show", "genre": "comedy", "description": "d",
        "target_seasons": 1, "episodes_per_season": 1, "scenes_per_episode": 1,
    })
    resp = client.get("/shows/")
    assert resp.status_code == 200
    shows = resp.json()
    assert len(shows) == 1
    assert "generation_status" in shows[0]

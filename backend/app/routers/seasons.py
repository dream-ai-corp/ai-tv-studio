"""
Seasons router.

GET  /seasons/show/{show_id}   → list seasons for a show
GET  /seasons/{id}             → season detail
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.database import get_session
from app.models import Season, SeasonRead, Show

router = APIRouter(prefix="/seasons", tags=["seasons"])


@router.get("/show/{show_id}", response_model=list[SeasonRead])
def list_seasons(show_id: int, session: Session = Depends(get_session)):
    show = session.get(Show, show_id)
    if not show:
        raise HTTPException(status_code=404, detail="Show not found")
    return session.exec(select(Season).where(Season.show_id == show_id)).all()


@router.get("/{season_id}", response_model=SeasonRead)
def get_season(season_id: int, session: Session = Depends(get_session)):
    season = session.get(Season, season_id)
    if not season:
        raise HTTPException(status_code=404, detail="Season not found")
    return season

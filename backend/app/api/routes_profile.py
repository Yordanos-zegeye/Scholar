from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools import _profile_to_dict
from app.api.auth import get_current_user, get_or_create_profile
from app.db.models import User
from app.db.session import get_db

router = APIRouter(prefix="/api/profile", tags=["profile"])


class ProfileUpdate(BaseModel):
    display_name: str | None = None
    nationalities: list[str] = Field(default_factory=list)
    residence_country: str = ""
    current_degree: str = ""
    target_degrees: list[str] = Field(default_factory=list)
    fields_of_study: list[str] = Field(default_factory=list)
    gpa_4scale: float | None = None
    age: int | None = None
    work_experience_years: float | None = None
    ielts_score: float | None = None
    toefl_ibt_score: int | None = None
    duolingo_score: int | None = None
    preferred_countries: list[str] = Field(default_factory=list)


@router.get("")
async def get_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    profile = await get_or_create_profile(db, current_user.id)
    data = _profile_to_dict(profile) or {}
    data["user_id"] = str(current_user.id)
    data["display_name"] = current_user.display_name
    return data


@router.put("")
async def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    profile = await get_or_create_profile(db, current_user.id)

    if payload.display_name is not None:
        current_user.display_name = payload.display_name.strip()[:120]

    profile.nationalities = [c.strip().upper() for c in payload.nationalities if c.strip()]
    profile.residence_country = payload.residence_country.strip().upper()
    profile.current_degree = payload.current_degree.strip().lower()
    profile.target_degrees = [d.strip().lower() for d in payload.target_degrees if d.strip()]
    profile.fields_of_study = [f.strip() for f in payload.fields_of_study if f.strip()]
    profile.gpa_4scale = payload.gpa_4scale
    profile.age = payload.age
    profile.work_experience_years = payload.work_experience_years
    profile.ielts_score = payload.ielts_score
    profile.toefl_ibt_score = payload.toefl_ibt_score
    profile.duolingo_score = payload.duolingo_score
    profile.preferred_countries = [c.strip().upper() for c in payload.preferred_countries if c.strip()]

    await db.commit()
    await db.refresh(profile)
    data = _profile_to_dict(profile) or {}
    data["user_id"] = str(current_user.id)
    data["display_name"] = current_user.display_name
    return data

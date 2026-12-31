from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools import _profile_to_dict, _scholarship_to_dict
from app.api.auth import get_current_user, get_or_create_profile
from app.db.models import SavedScholarship, Scholarship, User
from app.db.session import get_db
from app.eligibility.engine import evaluate_eligibility

router = APIRouter(prefix="/api/saved", tags=["saved"])


class SaveRequest(BaseModel):
    scholarship_id: UUID
    stage: str = "interested"  # interested | preparing | applied | archived
    notes: str = ""


@router.get("")
async def list_saved(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    profile = await get_or_create_profile(db, current_user.id)
    profile_dict = _profile_to_dict(profile)
    stmt = (
        select(SavedScholarship, Scholarship)
        .join(Scholarship, Scholarship.id == SavedScholarship.scholarship_id)
        .where(SavedScholarship.user_id == current_user.id)
    )
    rows = (await db.execute(stmt)).all()
    items = []
    for saved, s in rows:
        d = _scholarship_to_dict(s)
        d["eligibility"] = evaluate_eligibility(d, profile_dict).to_dict()
        d["saved_stage"] = saved.stage
        d["saved_notes"] = saved.notes
        d["saved_updated_at"] = saved.updated_at.isoformat()
        items.append(d)
    return {"items": items}


@router.put("")
async def upsert_saved(
    payload: SaveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    s = await db.get(Scholarship, payload.scholarship_id)
    if not s:
        raise HTTPException(status_code=404, detail="Scholarship not found.")
    existing = (
        await db.execute(
            select(SavedScholarship).where(
                SavedScholarship.user_id == current_user.id,
                SavedScholarship.scholarship_id == payload.scholarship_id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = SavedScholarship(
            user_id=current_user.id,
            scholarship_id=payload.scholarship_id,
            stage=payload.stage,
            notes=payload.notes,
        )
        db.add(existing)
    else:
        existing.stage = payload.stage
        existing.notes = payload.notes
    await db.commit()
    return {"ok": True, "scholarship_id": str(payload.scholarship_id), "stage": existing.stage}


@router.delete("/{scholarship_id}")
async def delete_saved(
    scholarship_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    existing = (
        await db.execute(
            select(SavedScholarship).where(
                SavedScholarship.user_id == current_user.id,
                SavedScholarship.scholarship_id == scholarship_id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        await db.delete(existing)
        await db.commit()
    return {"ok": True}

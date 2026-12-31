from __future__ import annotations

import csv
import io
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools import _profile_to_dict, _scholarship_to_dict
from app.api.auth import get_current_user, get_or_create_profile
from app.db.models import SavedScholarship, Scholarship, User
from app.db.session import get_db
from app.eligibility.engine import evaluate_eligibility

router = APIRouter(prefix="/api/scholarships", tags=["scholarships"])


def _enrich(s: Scholarship, profile_dict: dict[str, Any] | None, saved_map: dict[UUID, SavedScholarship]) -> dict[str, Any]:
    d = _scholarship_to_dict(s)
    elig = evaluate_eligibility(d, profile_dict)
    d["eligibility"] = elig.to_dict()
    if s.deadline_date:
        d["days_left"] = (s.deadline_date - date.today()).days
    else:
        d["days_left"] = None
    saved = saved_map.get(s.id)
    d["saved_stage"] = saved.stage if saved else None
    d["saved_notes"] = saved.notes if saved else ""
    return d


@router.get("")
async def list_scholarships(
    q: str = "",
    countries: str = Query("", description="Comma-separated ISO codes"),
    degrees: str = Query("", description="Comma-separated degree levels"),
    funding: str = Query("", description="Comma-separated funding types"),
    eligibility: str = Query("", description="eligible | check_details | not_eligible"),
    applicable_only: bool = False,
    deadline_window: str = Query("", description="14d | 30d | 90d | open | rolling"),
    include_closed: bool = False,
    verified_only: bool = False,
    sort: str = Query("deadline", description="deadline | confidence | updated | title"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    profile = await get_or_create_profile(db, current_user.id)
    profile_dict = _profile_to_dict(profile)

    rows = (await db.execute(select(Scholarship))).scalars().all()
    saved_rows = (
        await db.execute(
            select(SavedScholarship).where(SavedScholarship.user_id == current_user.id)
        )
    ).scalars().all()
    saved_map = {r.scholarship_id: r for r in saved_rows}

    country_filter = {c.strip().upper() for c in countries.split(",") if c.strip()}
    degree_filter = {d.strip().lower() for d in degrees.split(",") if d.strip()}
    funding_filter = {f.strip().lower() for f in funding.split(",") if f.strip()}
    elig_filter = {e.strip().lower() for e in eligibility.split(",") if e.strip()}
    q_lower = q.strip().lower()
    today = date.today()

    items: list[dict[str, Any]] = []
    available_countries: set[str] = set()

    for s in rows:
        for c in (s.host_countries or []):
            available_countries.add(c.upper())

        d = _enrich(s, profile_dict, saved_map)

        if not include_closed and s.status == "closed":
            continue
        if verified_only and s.confidence_score < 0.6:
            continue
        if country_filter and not country_filter.intersection({c.upper() for c in (s.host_countries or [])}):
            continue
        if degree_filter and not degree_filter.intersection({x.lower() for x in (s.degree_levels or [])}):
            continue
        if funding_filter and s.funding_type not in funding_filter:
            continue
        if applicable_only and d["eligibility"]["overall"] == "not_eligible":
            continue
        if elig_filter and d["eligibility"]["overall"] not in elig_filter:
            continue
        if deadline_window == "rolling" and s.deadline_type != "rolling":
            continue
        if deadline_window == "open" and s.status != "open":
            continue
        if deadline_window in ("14d", "30d", "90d"):
            days_max = int(deadline_window[:-1])
            if not s.deadline_date or not (today <= s.deadline_date <= today + timedelta(days=days_max)):
                continue
        if q_lower:
            hay = (
                f"{s.title} {s.provider} {s.summary} "
                f"{' '.join(s.host_countries or [])} {' '.join(s.fields_of_study or [])} "
                f"{' '.join(s.degree_levels or [])}"
            ).lower()
            if q_lower not in hay and not all(tok in hay for tok in q_lower.split()):
                continue

        items.append(d)

    if sort == "confidence":
        items.sort(key=lambda x: x["confidence_score"], reverse=True)
    elif sort == "updated":
        items.sort(key=lambda x: x["last_verified_at"] or "", reverse=True)
    elif sort == "title":
        items.sort(key=lambda x: x["title"].lower())
    else:
        items.sort(
            key=lambda x: (
                x["deadline_date"] is None,
                x["deadline_date"] or "9999-99-99",
                -x["confidence_score"],
            )
        )

    counts = {
        "total": len(items),
        "eligible": sum(1 for x in items if x["eligibility"]["overall"] == "eligible"),
        "check_details": sum(1 for x in items if x["eligibility"]["overall"] == "check_details"),
        "not_eligible": sum(1 for x in items if x["eligibility"]["overall"] == "not_eligible"),
        "full_funding": sum(1 for x in items if x["funding_type"] == "full"),
    }

    return {
        "items": items,
        "counts": counts,
        "available_countries": sorted(available_countries),
    }


@router.get("/export.csv")
async def export_scholarships_csv(
    applicable_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    profile = await get_or_create_profile(db, current_user.id)
    profile_dict = _profile_to_dict(profile)
    rows = (await db.execute(select(Scholarship).order_by(Scholarship.deadline_date.asc().nulls_last()))).scalars().all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Title",
            "Provider",
            "Host Countries",
            "Degrees",
            "Funding",
            "Deadline",
            "Deadline Type",
            "Eligibility",
            "Confidence",
            "Application URL",
            "Official URL",
            "Last Verified",
        ]
    )
    for s in rows:
        d = _scholarship_to_dict(s)
        elig = evaluate_eligibility(d, profile_dict)
        if applicable_only and elig.overall == "not_eligible":
            continue
        writer.writerow(
            [
                s.title,
                s.provider,
                ", ".join(s.host_countries or []),
                ", ".join(s.degree_levels or []),
                s.funding_type,
                s.deadline_date.isoformat() if s.deadline_date else "",
                s.deadline_type,
                elig.overall,
                s.confidence_score,
                s.application_url,
                s.official_url,
                s.last_verified_at.isoformat() if s.last_verified_at else "",
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=scholarships.csv"},
    )


@router.get("/{scholarship_id}")
async def get_scholarship(
    scholarship_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    s = await db.get(Scholarship, scholarship_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Scholarship not found.")
    profile = await get_or_create_profile(db, current_user.id)
    saved = (
        await db.execute(
            select(SavedScholarship).where(
                SavedScholarship.user_id == current_user.id,
                SavedScholarship.scholarship_id == s.id,
            )
        )
    ).scalar_one_or_none()
    saved_map = {s.id: saved} if saved else {}
    return _enrich(s, _profile_to_dict(profile), saved_map)

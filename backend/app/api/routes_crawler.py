from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import require_admin
from app.config import get_settings
from app.crawler.discovery import infer_authority_tier, run_searxng_discovery, sync_seeds_and_enqueue
from app.db.models import CrawlJob, CrawlSeed, Scholarship
from app.db.session import get_db
from app.pipeline.dedup import canonicalize_url
from app.pipeline.ingest import ingest_url

router = APIRouter(prefix="/api/crawler", tags=["crawler"])


class SubmitUrlRequest(BaseModel):
    url: str
    authority_tier: str | None = None
    country_hint: str = ""
    run_immediately: bool = False
    force: bool = False


class DiscoveryRequest(BaseModel):
    max_queries: int = 4
    results_per_query: int = 10


@router.get("/status")
async def crawler_status(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    status_rows = (
        await db.execute(select(CrawlJob.status, func.count(CrawlJob.id)).group_by(CrawlJob.status))
    ).all()
    counts = {st: cnt for st, cnt in status_rows}
    total_scholarships = (await db.execute(select(func.count(Scholarship.id)))).scalar_one()
    total_seeds = (await db.execute(select(func.count(CrawlSeed.id)))).scalar_one()

    recent_jobs = (
        await db.execute(select(CrawlJob).order_by(CrawlJob.created_at.desc()).limit(40))
    ).scalars().all()

    return {
        "total_scholarships": total_scholarships,
        "total_seeds": total_seeds,
        "admin_protected": bool((get_settings().admin_token or "").strip()),
        "queue_counts": counts,
        "recent_jobs": [
            {
                "id": str(j.id),
                "url": j.url,
                "source": j.source,
                "authority_tier": j.authority_tier,
                "status": j.status,
                "attempts": j.attempts,
                "error_message": j.error_message,
                "result_scholarship_id": str(j.result_scholarship_id) if j.result_scholarship_id else None,
                "created_at": j.created_at.isoformat(),
                "finished_at": j.finished_at.isoformat() if j.finished_at else None,
            }
            for j in recent_jobs
        ],
    }


@router.post("/sync-seeds", dependencies=[Depends(require_admin)])
async def sync_seeds(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    enqueued = await sync_seeds_and_enqueue(db)
    return {"ok": True, "enqueued": enqueued}


@router.post("/discover", dependencies=[Depends(require_admin)])
async def trigger_discovery(payload: DiscoveryRequest, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    res = await run_searxng_discovery(
        db,
        max_queries=max(1, min(payload.max_queries, 15)),
        results_per_query=max(1, min(payload.results_per_query, 20)),
    )
    return {"ok": True, **res}


@router.post("/submit", dependencies=[Depends(require_admin)])
async def submit_url(payload: SubmitUrlRequest, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    raw_url = payload.url.strip()
    if not raw_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    canon = canonicalize_url(raw_url)
    tier = payload.authority_tier or infer_authority_tier(canon)

    if payload.run_immediately:
        res = await ingest_url(
            session=db,
            url=raw_url,
            authority_tier=tier,
            country_hint=payload.country_hint,
            force=payload.force,
        )
        return {"ok": True, "mode": "immediate", "result": res}

    job = CrawlJob(
        url=canon,
        source="recrawl" if payload.force else "manual",
        authority_tier=tier,
        priority=100,
    )
    db.add(job)
    await db.commit()
    return {"ok": True, "mode": "queued", "job_id": str(job.id), "url": canon}

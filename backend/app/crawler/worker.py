from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from app.config import get_settings
from app.crawler.discovery import (
    enqueue_adaptive_recrawls,
    run_searxng_discovery,
    sync_seeds_and_enqueue,
)
from app.db.init_db import init_db
from app.db.models import CrawlJob
from app.db.session import AsyncSessionLocal
from app.pipeline.ingest import ingest_url

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("scholar.worker")


async def claim_next_job() -> CrawlJob | None:
    async with AsyncSessionLocal() as session:
        now = datetime.now(timezone.utc)
        stmt = (
            select(CrawlJob)
            .where(CrawlJob.status == "pending", CrawlJob.scheduled_at <= now)
            .order_by(CrawlJob.priority.desc(), CrawlJob.created_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        job = (await session.execute(stmt)).scalar_one_or_none()
        if job is None:
            return None
        job.status = "running"
        job.started_at = now
        job.attempts += 1
        await session.commit()
        await session.refresh(job)
        return job


async def process_job(job: CrawlJob) -> None:
    logger.info("Processing [%s] %s (attempt %d/%d)", job.source, job.url, job.attempts, job.max_attempts)
    try:
        async with AsyncSessionLocal() as session:
            result = await ingest_url(
                session=session,
                url=job.url,
                authority_tier=job.authority_tier,
                force=(job.source == "recrawl"),
                depth=job.depth,
            )
            db_job = await session.get(CrawlJob, job.id)
            if db_job is None:
                return
            status = result.get("status", "failed")
            if status in ("done", "skipped_unchanged", "skipped_not_scholarship", "blocked_manual_review"):
                db_job.status = status
            elif db_job.attempts < db_job.max_attempts:
                db_job.status = "pending"
            else:
                db_job.status = "failed"
            db_job.error_message = str(result.get("error") or "")[:1000]
            if result.get("scholarship_id"):
                import uuid
                db_job.result_scholarship_id = uuid.UUID(result["scholarship_id"])
            db_job.finished_at = datetime.now(timezone.utc)
            await session.commit()
            logger.info("Job finished [%s]: %s (%s)", db_job.status, job.url, result.get("title", ""))
    except Exception as exc:
        logger.exception("Unhandled error processing %s: %s", job.url, exc)
        async with AsyncSessionLocal() as session:
            db_job = await session.get(CrawlJob, job.id)
            if db_job:
                db_job.status = "pending" if db_job.attempts < db_job.max_attempts else "failed"
                db_job.error_message = str(exc)[:1000]
                db_job.finished_at = datetime.now(timezone.utc)
                await session.commit()


async def worker_slot(slot_id: int) -> None:
    while True:
        job = await claim_next_job()
        if job is None:
            await asyncio.sleep(3.0)
            continue
        await process_job(job)


async def discovery_loop() -> None:
    cfg = get_settings()
    interval = max(1, cfg.discovery_interval_hours) * 3600
    while True:
        if cfg.enable_scheduled_discovery:
            try:
                async with AsyncSessionLocal() as session:
                    res = await run_searxng_discovery(
                        session,
                        max_queries=cfg.discovery_queries_per_run,
                        results_per_query=12,
                    )
                    logger.info(
                        "Scheduled SearXNG discovery: ran %d/%d queries, enqueued %d URLs (next_cursor=%s)",
                        res.get("queries_run", 0),
                        res.get("total_queries_pool", 0),
                        res.get("enqueued", 0),
                        res.get("next_cursor", 0),
                    )
                    recrawled = await enqueue_adaptive_recrawls(session)
                    if recrawled:
                        logger.info("Adaptive re-crawl scheduler queued %d stale program(s).", recrawled)
            except Exception as exc:
                logger.warning("Scheduled discovery failed: %s", exc)
        await asyncio.sleep(interval)


async def main() -> None:
    cfg = get_settings()
    await init_db()
    async with AsyncSessionLocal() as session:
        enq = await sync_seeds_and_enqueue(session)
        logger.info("Synced seeds; enqueued %d new seed jobs.", enq)

    tasks = [asyncio.create_task(worker_slot(i)) for i in range(max(1, cfg.max_crawl_concurrency))]
    tasks.append(asyncio.create_task(discovery_loop()))
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())

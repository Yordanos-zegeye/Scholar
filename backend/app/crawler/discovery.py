from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
import yaml
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import CrawlerState, CrawlJob, CrawlSeed, Scholarship
from app.pipeline.dedup import canonicalize_url

logger = logging.getLogger(__name__)

_SKIP_URL_SUBSTRINGS = (
    "youtube.com",
    "youtu.be",
    "facebook.com",
    "instagram.com",
    "tiktok.com",
    "reddit.com",
    "linkedin.com",
    "x.com/",
    "twitter.com/",
    "pinterest.com",
    "/login",
    "/signin",
    "/signup",
    "/register",
    "/wp-admin",
    "/tag/",
    "/author/",
)


def load_seeds_file(path: str | None = None) -> dict[str, Any]:
    cfg = get_settings()
    p = Path(path or cfg.seeds_path)
    if not p.exists():
        logger.warning("Seeds file not found at %s", p)
        return {"seeds": [], "discovery_queries": []}
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def infer_authority_tier(url: str) -> str:
    lower = url.lower()
    gov_markers = (
        ".gov/",
        ".gov.",
        ".gob.",
        ".gouv.",
        ".govt.",
        "europa.eu/",
        "daad.de/",
        "si.se/",
        "admin.ch/",
        "esteri.it/",
        "studyinfinland.fi",
        "studyindenmark.dk",
        "studyinnorway.no",
        "studyinnl.org",
        "studyinflanders.be",
        "ares-ac.be",
        "grants.at",
        "nawa.gov.pl",
        "msmt.gov.cz",
        "dzs.cz",
        "campusfrance.org",
        "campuschina.org",
        "studyinkorea.go.kr",
        "studyinjapan.go.jp",
        "stipendiumhungaricum.hu",
        "turkiyeburslari.gov.tr",
        "a-star.edu.sg",
        "ugc.edu.hk",
        "icdf.org.tw",
        "iccr.gov.in",
        "mohe.gov.my",
        "kemdiktisaintek.go.id",
        "mfa.gov.bn",
        "education-in-russia.com",
        "hea.ie",
        "cscuk.fcdo.gov.uk",
        "fulbrightonline.org",
        "chevening.org",
    )
    if any(t in lower for t in gov_markers):
        return "official_gov"

    uni_markers = (
        ".edu/",
        ".edu.",
        ".ac.uk/",
        ".ac.jp/",
        ".ac.kr/",
        ".ac.ae/",
        ".edu.au/",
        ".edu.sa/",
        ".edu.sg/",
        ".edu.qa/",
        ".edu.hk/",
        "ethz.ch/",
        "epfl.ch/",
        "tudelft.nl/",
        "ox.ac.uk/",
        "cam.ac.uk/",
        "utoronto.ca/",
        "mcgill.ca/",
        "oist.jp/",
        "hku.hk/",
        "nus.edu.sg/",
        "kaist.ac.kr/",
        "kaust.edu.sa/",
        "mbzuai.ac.ae/",
        "ku.ac.ae/",
        "qu.edu.qa/",
    )
    if any(t in lower for t in uni_markers):
        return "university"

    foundation_markers = (
        "foundation",
        "worldbank.org",
        "gatescambridge",
        "rhodeshouse",
        "schwarzman",
        "mastercardfdn",
        "mccallmacbain",
        "the.akdn",
        "akdn.org",
        "rotary.org",
    )
    if any(t in lower for t in foundation_markers):
        return "foundation"

    return "aggregator"


def should_skip_url(url: str) -> bool:
    lower = (url or "").lower()
    if not lower.startswith(("http://", "https://")):
        return True
    return any(tok in lower for tok in _SKIP_URL_SUBSTRINGS)


def select_rotating_queries(
    queries: list[str], cursor: int, batch_size: int
) -> tuple[list[str], int]:
    """Return a round-robin slice of queries and the next persisted cursor."""
    if not queries or batch_size <= 0:
        return [], 0
    total = len(queries)
    start = cursor % total
    count = min(batch_size, total)
    chosen = [queries[(start + i) % total] for i in range(count)]
    next_cursor = (start + count) % total
    return chosen, next_cursor


async def sync_seeds_and_enqueue(session: AsyncSession) -> int:
    """Sync YAML seeds into crawl_seeds and enqueue any seed that isn't already queued/done."""
    data = load_seeds_file()
    seeds = data.get("seeds") or []
    enqueued = 0

    for item in seeds:
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        canon = canonicalize_url(url)
        existing_seed = (
            await session.execute(select(CrawlSeed).where(CrawlSeed.url == canon))
        ).scalar_one_or_none()
        if existing_seed is None:
            session.add(
                CrawlSeed(
                    name=str(item.get("name") or canon)[:300],
                    url=canon,
                    authority_tier=str(item.get("authority_tier") or infer_authority_tier(canon)),
                    country_hint=str(item.get("country_hint") or ""),
                    priority=int(item.get("priority") or 80),
                    notes=str(item.get("notes") or ""),
                )
            )
        existing_job = (
            await session.execute(
                select(CrawlJob).where(
                    CrawlJob.url == canon,
                    CrawlJob.status.in_(("pending", "running", "done", "skipped_unchanged")),
                )
            )
        ).scalars().first()
        if existing_job is None:
            session.add(
                CrawlJob(
                    url=canon,
                    source="seed",
                    authority_tier=str(item.get("authority_tier") or infer_authority_tier(canon)),
                    priority=int(item.get("priority") or 80),
                    depth=0,
                )
            )
            enqueued += 1

    await session.commit()
    return enqueued


async def enqueue_discovered_links(
    session: AsyncSession,
    links: list[str],
    parent_depth: int,
    parent_tier: str,
    max_links: int = 12,
    source_label: str = "link",
) -> int:
    """Enqueue newly discovered same-domain scholarship/PDF links up to max_crawl_depth."""
    cfg = get_settings()
    next_depth = parent_depth + 1
    if next_depth > cfg.max_crawl_depth or not links:
        return 0

    enqueued = 0
    seen: set[str] = set()
    for raw_url in links:
        if enqueued >= max_links:
            break
        if should_skip_url(raw_url):
            continue
        canon = canonicalize_url(raw_url)
        if canon in seen:
            continue
        seen.add(canon)

        exists = (
            await session.execute(select(CrawlJob.id).where(CrawlJob.url == canon).limit(1))
        ).scalar_one_or_none()
        if exists is not None:
            continue

        inferred = infer_authority_tier(canon)
        tier = inferred if inferred != "aggregator" else parent_tier
        priority = 70 if canon.lower().endswith(".pdf") else (62 if tier in ("official_gov", "university") else 45)
        session.add(
            CrawlJob(
                url=canon,
                source=source_label,
                authority_tier=tier,
                priority=max(20, priority - next_depth * 5),
                depth=next_depth,
            )
        )
        enqueued += 1

    return enqueued


async def enqueue_adaptive_recrawls(session: AsyncSession) -> int:
    """
    Adaptive freshness scheduler:
      - deadline within 30 days -> re-check every 3 days
      - open / rolling -> re-check every 14 days
      - closed / upcoming -> re-check every 30 days
    """
    now = datetime.now(timezone.utc)
    today = date.today()
    rows = (await session.execute(select(Scholarship))).scalars().all()
    enqueued = 0

    for s in rows:
        if s.last_verified_at is None:
            age_days = 999
        else:
            age_days = (now - s.last_verified_at).days

        if s.deadline_date and 0 <= (s.deadline_date - today).days <= 30:
            threshold = 3
            priority = 85
        elif s.status == "open":
            threshold = 14
            priority = 60
        else:
            threshold = 30
            priority = 40

        if age_days < threshold:
            continue

        canon = canonicalize_url(s.official_url)
        active = (
            await session.execute(
                select(CrawlJob.id).where(
                    CrawlJob.url == canon,
                    CrawlJob.status.in_(("pending", "running")),
                ).limit(1)
            )
        ).scalar_one_or_none()
        if active is not None:
            continue

        session.add(
            CrawlJob(
                url=canon,
                source="recrawl",
                authority_tier=s.authority_tier,
                priority=priority,
                depth=0,
            )
        )
        enqueued += 1

    if enqueued:
        await session.commit()
    return enqueued


async def run_searxng_discovery(
    session: AsyncSession,
    max_queries: int | None = None,
    results_per_query: int = 12,
) -> dict[str, Any]:
    """Query self-hosted SearXNG using a persistent round-robin cursor across ALL discovery_queries."""
    cfg = get_settings()
    data = load_seeds_file()
    all_queries = data.get("discovery_queries") or []
    batch_size = max_queries or cfg.discovery_queries_per_run

    state_row = await session.get(CrawlerState, "discovery_query_cursor")
    cursor = int(state_row.value) if state_row and state_row.value.isdigit() else 0

    queries, next_cursor = select_rotating_queries(all_queries, cursor, batch_size)
    if not queries:
        return {"queries_run": 0, "enqueued": 0, "errors": [], "next_cursor": 0}

    enqueued = 0
    errors: list[str] = []
    seen_urls: set[str] = set()

    async with httpx.AsyncClient(timeout=20.0) as client:
        for q in queries:
            try:
                resp = await client.get(
                    f"{cfg.searxng_url.rstrip('/')}/search",
                    params={"q": q, "format": "json", "language": "en"},
                )
                resp.raise_for_status()
                results = (resp.json().get("results") or [])[:results_per_query]
                for r in results:
                    url = str(r.get("url") or "").strip()
                    if should_skip_url(url):
                        continue
                    canon = canonicalize_url(url)
                    if canon in seen_urls:
                        continue
                    seen_urls.add(canon)
                    exists = (
                        await session.execute(select(CrawlJob.id).where(CrawlJob.url == canon).limit(1))
                    ).scalar_one_or_none()
                    if exists is not None:
                        continue
                    tier = infer_authority_tier(canon)
                    priority = (
                        75 if tier == "official_gov"
                        else 65 if tier == "university"
                        else 55 if tier == "foundation"
                        else 35
                    )
                    session.add(
                        CrawlJob(
                            url=canon,
                            source="searxng",
                            authority_tier=tier,
                            priority=priority,
                            depth=0,
                        )
                    )
                    enqueued += 1
            except Exception as exc:
                logger.warning("SearXNG discovery error for '%s': %s", q, exc)
                errors.append(f"{q}: {exc}")

    if state_row is None:
        session.add(CrawlerState(key="discovery_query_cursor", value=str(next_cursor)))
    else:
        state_row.value = str(next_cursor)

    await session.commit()
    return {
        "queries_run": len(queries),
        "queries_used": queries,
        "total_queries_pool": len(all_queries),
        "next_cursor": next_cursor,
        "enqueued": enqueued,
        "errors": errors,
    }

from __future__ import annotations

import ipaddress
import socket
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.retrieval import hybrid_search_chunks
from app.config import get_settings
from app.crawler.discovery import infer_authority_tier, should_skip_url
from app.db.models import CrawlJob, DEFAULT_USER_ID, Scholarship, UserProfile
from app.eligibility.engine import evaluate_eligibility
from app.pipeline.dedup import authority_score, canonicalize_url
from app.pipeline.ingest import ingest_url


AGENT_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_scholarships",
            "description": "Search indexed scholarships by country, degree level, funding type, keyword, and optional eligibility against the user's profile.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Keyword or semantic query"},
                    "country": {"type": "string", "description": "ISO 2-letter host country code, e.g. GB, DE, US, JP"},
                    "degree_level": {
                        "type": "string",
                        "enum": ["undergraduate", "masters", "phd", "postdoc", "vocational", "short_course"],
                    },
                    "funding_type": {"type": "string", "enum": ["full", "tuition_only", "partial", "stipend_only"]},
                    "only_applicable": {"type": "boolean", "description": "If true, exclude programs where user is not eligible"},
                    "limit": {"type": "integer", "description": "Max results (default 6)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_scholarship_details",
            "description": "Get full structured requirements, funding, deadlines, application URL, verified quotes, and matching source chunks for one scholarship ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "scholarship_id": {"type": "string"},
                    "question": {"type": "string", "description": "Specific detail to retrieve chunks for"},
                },
                "required": ["scholarship_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_my_eligibility",
            "description": "Run deterministic rule-by-rule eligibility check comparing the user's saved profile against a scholarship.",
            "parameters": {
                "type": "object",
                "properties": {
                    "scholarship_id": {"type": "string"},
                },
                "required": ["scholarship_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_scholarships",
            "description": "Compare two or more scholarships side by side on funding, deadline, host country, degree, and requirements.",
            "parameters": {
                "type": "object",
                "properties": {
                    "scholarship_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["scholarship_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_upcoming_deadlines",
            "description": "List scholarships with deadlines within the next N days.",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "Days ahead to check (default 60)"},
                    "only_applicable": {"type": "boolean"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "request_recrawl",
            "description": "Queue a background refresh of an official scholarship URL for later processing.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_live_web",
            "description": "FALLBACK: Search the live web via self-hosted SearXNG when a scholarship or resource is NOT found in the indexed database. Returns ranked results preferring official government, university, and foundation websites.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query targeting the official program website"},
                    "max_results": {"type": "integer", "description": "Max results to return (default 6, max 10)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_and_ingest_url",
            "description": "FALLBACK: Crawl, extract, quote-verify, and index an official scholarship webpage or PDF RIGHT NOW, saving it into PostgreSQL+pgvector and returning the fresh verified details and excerpts so you can answer immediately.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Public http(s) URL of the official scholarship page or PDF"},
                    "force": {"type": "boolean", "description": "Force re-fetch/re-extract even if already cached (default false)"},
                },
                "required": ["url"],
            },
        },
    },
]


def is_safe_public_url(url: str) -> bool:
    """Reject non-HTTP schemes, localhost, internal hostnames, and private/link-local IPs."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower().rstrip(".")
    if host in ("localhost", "host.docker.internal", "metadata.google.internal") or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
        return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved)
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
        for info in infos:
            resolved = ipaddress.ip_address(info[4][0])
            if resolved.is_private or resolved.is_loopback or resolved.is_link_local or resolved.is_reserved:
                return False
    except OSError:
        # DNS lookup failure handled by HTTP fetcher
        return True
    return True


def _profile_to_dict(p: UserProfile | None) -> dict[str, Any] | None:
    if p is None:
        return None
    return {
        "nationalities": p.nationalities,
        "residence_country": p.residence_country,
        "current_degree": p.current_degree,
        "target_degrees": p.target_degrees,
        "fields_of_study": p.fields_of_study,
        "gpa_4scale": p.gpa_4scale,
        "age": p.age,
        "work_experience_years": p.work_experience_years,
        "ielts_score": p.ielts_score,
        "toefl_ibt_score": p.toefl_ibt_score,
        "duolingo_score": p.duolingo_score,
        "preferred_countries": p.preferred_countries,
    }


def _scholarship_to_dict(s: Scholarship) -> dict[str, Any]:
    return {
        "id": str(s.id),
        "title": s.title,
        "provider": s.provider,
        "authority_tier": s.authority_tier,
        "summary": s.summary,
        "host_countries": s.host_countries,
        "eligible_nationalities": s.eligible_nationalities,
        "excluded_nationalities": s.excluded_nationalities,
        "all_nationalities_eligible": s.all_nationalities_eligible,
        "degree_levels": s.degree_levels,
        "fields_of_study": s.fields_of_study,
        "all_fields_eligible": s.all_fields_eligible,
        "funding_type": s.funding_type,
        "funding_details": s.funding_details,
        "requirements": s.requirements,
        "deadline_date": s.deadline_date.isoformat() if s.deadline_date else None,
        "deadline_type": s.deadline_type,
        "deadline_note": s.deadline_note,
        "cycle_year": s.cycle_year,
        "application_url": s.application_url,
        "official_url": s.official_url,
        "status": s.status,
        "confidence_score": s.confidence_score,
        "field_evidence": s.field_evidence,
        "last_verified_at": s.last_verified_at.isoformat() if s.last_verified_at else None,
    }


async def execute_tool(
    session: AsyncSession,
    name: str,
    args: dict[str, Any],
    user_id: UUID | None = None,
) -> dict[str, Any]:
    uid = user_id or DEFAULT_USER_ID
    profile = (
        await session.execute(select(UserProfile).where(UserProfile.user_id == uid))
    ).scalar_one_or_none()
    profile_dict = _profile_to_dict(profile)

    if name == "search_scholarships":
        rows = (await session.execute(select(Scholarship).limit(200))).scalars().all()
        country = str(args.get("country") or "").strip().upper()
        degree = str(args.get("degree_level") or "").strip().lower()
        funding = str(args.get("funding_type") or "").strip().lower()
        query = str(args.get("query") or "").strip().lower()
        only_app = bool(args.get("only_applicable", False))
        limit = max(1, min(int(args.get("limit") or 6), 15))

        results = []
        for s in rows:
            if country and country not in [c.upper() for c in (s.host_countries or [])]:
                continue
            if degree and degree not in [d.lower() for d in (s.degree_levels or [])]:
                continue
            if funding and s.funding_type != funding:
                continue
            if query:
                hay = f"{s.title} {s.provider} {s.summary} {' '.join(s.fields_of_study or [])}".lower()
                if not any(tok in hay for tok in query.split()):
                    continue
            d = _scholarship_to_dict(s)
            elig = evaluate_eligibility(d, profile_dict)
            if only_app and elig.overall == "not_eligible":
                continue
            d["eligibility"] = elig.overall
            d["eligibility_summary"] = elig.summary
            results.append(d)

        results.sort(key=lambda x: (x["eligibility"] == "not_eligible", x["deadline_date"] or "9999-99-99"))
        return {"count": len(results), "scholarships": results[:limit]}

    if name == "get_scholarship_details":
        sid = UUID(str(args["scholarship_id"]))
        s = await session.get(Scholarship, sid)
        if not s:
            return {"error": "Scholarship not found."}
        d = _scholarship_to_dict(s)
        d["eligibility"] = evaluate_eligibility(d, profile_dict).to_dict()
        q = str(args.get("question") or s.title)
        d["source_excerpts"] = await hybrid_search_chunks(session, q, scholarship_id=sid, top_k=5)
        return d

    if name == "check_my_eligibility":
        sid = UUID(str(args["scholarship_id"]))
        s = await session.get(Scholarship, sid)
        if not s:
            return {"error": "Scholarship not found."}
        return {
            "title": s.title,
            "official_url": s.official_url,
            "last_verified_at": s.last_verified_at.isoformat() if s.last_verified_at else None,
            "eligibility": evaluate_eligibility(_scholarship_to_dict(s), profile_dict).to_dict(),
        }

    if name == "compare_scholarships":
        ids = [UUID(str(x)) for x in (args.get("scholarship_ids") or [])[:5]]
        compared = []
        for sid in ids:
            s = await session.get(Scholarship, sid)
            if s:
                d = _scholarship_to_dict(s)
                d["eligibility"] = evaluate_eligibility(d, profile_dict).overall
                compared.append(d)
        return {"compared": compared}

    if name == "get_upcoming_deadlines":
        days = max(1, min(int(args.get("days") or 60), 365))
        only_app = bool(args.get("only_applicable", False))
        today = date.today()
        end = today + timedelta(days=days)
        rows = (
            await session.execute(
                select(Scholarship)
                .where(Scholarship.deadline_date >= today, Scholarship.deadline_date <= end)
                .order_by(Scholarship.deadline_date.asc())
            )
        ).scalars().all()
        items = []
        for s in rows:
            d = _scholarship_to_dict(s)
            elig = evaluate_eligibility(d, profile_dict)
            if only_app and elig.overall == "not_eligible":
                continue
            d["days_left"] = (s.deadline_date - today).days if s.deadline_date else None
            d["eligibility"] = elig.overall
            items.append(d)
        return {"window_days": days, "scholarships": items[:15]}

    if name == "request_recrawl":
        url = canonicalize_url(str(args["url"]))
        if not is_safe_public_url(url):
            return {"queued": False, "error": "URL must be a public http(s) address."}
        job = CrawlJob(url=url, source="recrawl", priority=100)
        session.add(job)
        await session.commit()
        return {"queued": True, "job_id": str(job.id), "url": url}

    if name == "search_live_web":
        cfg = get_settings()
        query = str(args.get("query") or "").strip()
        if not query:
            return {"error": "Query cannot be empty."}
        max_results = max(1, min(int(args.get("max_results") or 6), 10))
        async with httpx.AsyncClient(timeout=18.0) as client:
            resp = await client.get(
                f"{cfg.searxng_url.rstrip('/')}/search",
                params={"q": query, "format": "json", "language": "en"},
            )
            resp.raise_for_status()
            raw_results = resp.json().get("results") or []

        candidates = []
        seen: set[str] = set()
        for r in raw_results:
            url = str(r.get("url") or "").strip()
            if not url or should_skip_url(url) or not is_safe_public_url(url):
                continue
            canon = canonicalize_url(url)
            if canon in seen:
                continue
            seen.add(canon)
            tier = infer_authority_tier(canon)
            candidates.append(
                {
                    "title": str(r.get("title") or canon)[:200],
                    "url": canon,
                    "snippet": str(r.get("content") or "")[:300],
                    "authority_tier": tier,
                    "_rank": authority_score(tier),
                }
            )
        candidates.sort(key=lambda x: x["_rank"], reverse=True)
        for c in candidates:
            c.pop("_rank", None)
        return {"query": query, "results": candidates[:max_results]}

    if name == "fetch_and_ingest_url":
        from app.api.auth import check_rate_limit

        live_limit = get_settings().live_fetch_rate_limit_per_hour
        if not check_rate_limit(f"live_fetch:{uid}", live_limit, window_seconds=3600):
            return {
                "error": f"Live fetch rate limit reached ({live_limit} pages/hour). Try again shortly."
            }
        raw_url = str(args.get("url") or "").strip()
        if not is_safe_public_url(raw_url):
            return {"error": "Blocked: URL must be a public http(s) scholarship webpage or PDF."}
        force = bool(args.get("force", False))
        tier = infer_authority_tier(raw_url)
        res = await ingest_url(
            session=session,
            url=raw_url,
            authority_tier=tier,
            force=force,
            depth=0,
        )
        sid = res.get("scholarship_id")
        if sid:
            s = await session.get(Scholarship, UUID(sid))
            if s:
                d = _scholarship_to_dict(s)
                d["eligibility"] = evaluate_eligibility(d, profile_dict).to_dict()
                d["live_ingest_status"] = res.get("status")
                d["source_excerpts"] = await hybrid_search_chunks(session, s.title, scholarship_id=s.id, top_k=5)
                return d
        return {"live_ingest_status": res.get("status"), "url": res.get("url", raw_url), "error": res.get("error", "")}

    return {"error": f"Unknown tool: {name}"}

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.crawler.discovery import enqueue_discovered_links
from app.crawler.fetcher import PoliteFetcher
from app.crawler.parser import parse_html, parse_pdf_text
from app.db.models import Scholarship, ScholarshipChunk, ScholarshipSource
from app.llm.ollama import ollama_client
from app.pipeline.chunker import chunk_markdown
from app.pipeline.dedup import authority_score, canonicalize_url, normalized_key
from app.pipeline.extractor import extract_scholarship

logger = logging.getLogger(__name__)
_fetcher = PoliteFetcher()


def _compute_status(deadline_date: date | None, deadline_type: str, confidence: float) -> str:
    if confidence < 0.45:
        return "needs_review"
    if deadline_type == "closed":
        return "closed"
    if deadline_date:
        days = (deadline_date - date.today()).days
        if days < 0:
            return "closed"
        return "open"
    if deadline_type in ("rolling", "varies_by_uni"):
        return "open"
    return "upcoming"


async def ingest_url(
    session: AsyncSession,
    url: str,
    authority_tier: str = "aggregator",
    country_hint: str = "",
    force: bool = False,
    depth: int = 0,
) -> dict:
    """
    End-to-end ingestion for a single URL:
      fetch -> parse/prune -> hash check -> qwen3 extract -> quote verify -> dedup -> chunk & bge-m3 embed.
    """
    settings = get_settings()
    canon_url = canonicalize_url(url)

    existing_source = (
        await session.execute(select(ScholarshipSource).where(ScholarshipSource.url == canon_url))
    ).scalar_one_or_none()

    fetch_res = await _fetcher.fetch(
        url,
        etag=None if force else (existing_source.etag if existing_source else None),
        last_modified=None if force else (existing_source.last_modified if existing_source else None),
    )

    if fetch_res.status == "unchanged":
        return {"status": "skipped_unchanged", "url": canon_url}
    if fetch_res.status in ("blocked", "disallowed"):
        return {"status": "blocked_manual_review", "url": canon_url, "error": fetch_res.error}
    if fetch_res.status != "ok":
        return {"status": "failed", "url": canon_url, "error": fetch_res.error}

    final_canon = canonicalize_url(fetch_res.final_url)
    if fetch_res.content_type == "application/pdf":
        parsed = parse_pdf_text(fetch_res.pdf_text, fetch_res.final_url)
    else:
        parsed = parse_html(fetch_res.html, fetch_res.final_url)

    if len(parsed.markdown.strip()) < 100:
        return {
            "status": "failed",
            "url": final_canon,
            "error": "Insufficient readable text extracted from page.",
        }

    # Recursively enqueue discovered same-domain scholarship pages and guideline PDFs
    links_enqueued = 0
    if depth < settings.max_crawl_depth:
        discovered = list(parsed.pdf_links) + list(parsed.scholarship_links)
        if discovered:
            links_enqueued = await enqueue_discovered_links(
                session=session,
                links=discovered,
                parent_depth=depth,
                parent_tier=authority_tier,
                max_links=settings.max_links_per_page,
            )

    # Skip expensive LLM extraction if content hash matches existing snapshot
    if existing_source and not force and existing_source.content_hash == parsed.content_hash:
        existing_source.fetched_at = datetime.now(timezone.utc)
        await session.commit()
        return {
            "status": "skipped_unchanged",
            "url": final_canon,
            "scholarship_id": str(existing_source.scholarship_id),
            "links_enqueued": links_enqueued,
        }

    # Run structured extraction via local Ollama (qwen3:4b) + quote verification
    extracted, deadline_dt, evidence, confidence, reasons = await extract_scholarship(
        pruned_markdown=parsed.pruned_markdown,
        full_markdown=parsed.markdown,
        page_url=fetch_res.final_url,
        page_title=parsed.title,
        country_hint=country_hint,
    )

    if not extracted.is_scholarship_page and confidence < 0.7:
        return {
            "status": "skipped_not_scholarship",
            "url": final_canon,
            "error": "Classifier determined page is not a scholarship program.",
        }

    norm_key = normalized_key(extracted.title, extracted.provider, extracted.cycle_year)
    now = datetime.now(timezone.utc)

    # Deduplicate: match by official URL, existing source, or normalized_key
    scholarship: Scholarship | None = None
    if existing_source:
        scholarship = await session.get(Scholarship, existing_source.scholarship_id)
    if scholarship is None:
        scholarship = (
            await session.execute(select(Scholarship).where(Scholarship.official_url == final_canon))
        ).scalar_one_or_none()
    if scholarship is None:
        scholarship = (
            await session.execute(select(Scholarship).where(Scholarship.normalized_key == norm_key))
        ).scalar_one_or_none()

    # Build summary embedding for semantic dedup/search
    embed_text = (
        f"{extracted.title} | {extracted.provider} | {', '.join(extracted.host_countries)} | "
        f"{', '.join(extracted.degree_levels)} | {extracted.funding_type} | {extracted.summary}"
    )
    summary_emb = (await ollama_client.embed([embed_text]))[0]

    new_tier_rank = authority_score(authority_tier)
    computed_status = _compute_status(deadline_dt, extracted.deadline_type, confidence)

    if scholarship is None:
        scholarship = Scholarship(
            id=uuid.uuid4(),
            title=extracted.title[:400],
            normalized_key=norm_key,
            provider=(extracted.provider or "Unknown")[:300],
            authority_tier=authority_tier,
            summary=extracted.summary,
            host_countries=extracted.host_countries,
            eligible_nationalities=extracted.eligible_nationalities,
            excluded_nationalities=extracted.excluded_nationalities,
            all_nationalities_eligible=extracted.all_nationalities_eligible,
            degree_levels=extracted.degree_levels,
            fields_of_study=extracted.fields_of_study,
            all_fields_eligible=extracted.all_fields_eligible,
            funding_type=extracted.funding_type,
            funding_details=extracted.funding_details.model_dump(),
            requirements=extracted.requirements.model_dump(),
            deadline_date=deadline_dt,
            deadline_type=extracted.deadline_type,
            deadline_note=extracted.deadline_note[:400],
            cycle_year=extracted.cycle_year,
            application_url=extracted.application_url,
            official_url=final_canon,
            status=computed_status,
            field_evidence=evidence,
            confidence_score=confidence,
            needs_review_reasons=reasons,
            embedding=summary_emb,
            last_verified_at=now,
        )
        session.add(scholarship)
        await session.flush()
    else:
        # Update only if incoming source has >= authority tier (official > aggregator)
        existing_rank = authority_score(scholarship.authority_tier)
        if new_tier_rank >= existing_rank:
            scholarship.title = extracted.title[:400] or scholarship.title
            scholarship.provider = (extracted.provider or scholarship.provider)[:300]
            scholarship.authority_tier = authority_tier
            scholarship.summary = extracted.summary or scholarship.summary
            scholarship.host_countries = extracted.host_countries or scholarship.host_countries
            scholarship.eligible_nationalities = extracted.eligible_nationalities or scholarship.eligible_nationalities
            scholarship.excluded_nationalities = extracted.excluded_nationalities or scholarship.excluded_nationalities
            scholarship.all_nationalities_eligible = extracted.all_nationalities_eligible or scholarship.all_nationalities_eligible
            scholarship.degree_levels = extracted.degree_levels or scholarship.degree_levels
            scholarship.fields_of_study = extracted.fields_of_study or scholarship.fields_of_study
            scholarship.all_fields_eligible = extracted.all_fields_eligible or scholarship.all_fields_eligible
            if extracted.funding_type != "unknown":
                scholarship.funding_type = extracted.funding_type
            scholarship.funding_details = extracted.funding_details.model_dump()
            scholarship.requirements = extracted.requirements.model_dump()
            if deadline_dt is not None:
                scholarship.deadline_date = deadline_dt
            scholarship.deadline_type = extracted.deadline_type
            scholarship.deadline_note = extracted.deadline_note[:400]
            if extracted.cycle_year:
                scholarship.cycle_year = extracted.cycle_year
            if extracted.application_url:
                scholarship.application_url = extracted.application_url
            if new_tier_rank > existing_rank:
                scholarship.official_url = final_canon
            scholarship.status = computed_status
            scholarship.field_evidence = evidence
            scholarship.confidence_score = confidence
            scholarship.needs_review_reasons = reasons
            scholarship.embedding = summary_emb
            scholarship.last_verified_at = now

    # Upsert source snapshot
    source_row = existing_source or (
        await session.execute(select(ScholarshipSource).where(ScholarshipSource.url == final_canon))
    ).scalar_one_or_none()
    domain = urlparse(fetch_res.final_url).netloc.lower()
    if source_row is None:
        source_row = ScholarshipSource(
            id=uuid.uuid4(),
            scholarship_id=scholarship.id,
            url=final_canon,
            domain=domain,
            authority_tier=authority_tier,
            content_type=fetch_res.content_type,
            content_hash=parsed.content_hash,
            raw_markdown=parsed.markdown[:200000],
            http_status=fetch_res.http_status,
            etag=fetch_res.etag,
            last_modified=fetch_res.last_modified,
            fetch_method=fetch_res.fetch_method,
            fetched_at=now,
        )
        session.add(source_row)
        await session.flush()
    else:
        source_row.scholarship_id = scholarship.id
        source_row.content_type = fetch_res.content_type
        source_row.content_hash = parsed.content_hash
        source_row.raw_markdown = parsed.markdown[:200000]
        source_row.http_status = fetch_res.http_status
        source_row.etag = fetch_res.etag
        source_row.last_modified = fetch_res.last_modified
        source_row.fetch_method = fetch_res.fetch_method
        source_row.fetched_at = now

    # Replace chunks for this source and embed with bge-m3:latest
    await session.execute(
        delete(ScholarshipChunk).where(ScholarshipChunk.source_id == source_row.id)
    )
    chunks = chunk_markdown(parsed.markdown)
    if chunks:
        chunk_texts = [c.text for c in chunks]
        embeddings = await ollama_client.embed(chunk_texts)
        for ch, emb in zip(chunks, embeddings):
            session.add(
                ScholarshipChunk(
                    scholarship_id=scholarship.id,
                    source_id=source_row.id,
                    chunk_index=ch.chunk_index,
                    section_heading=ch.section_heading,
                    chunk_text=ch.text,
                    embedding=emb,
                    embedding_model=settings.ollama_embed_model,
                    tsv=func.to_tsvector("english", ch.text),
                )
            )

    await session.commit()
    return {
        "status": "done",
        "url": final_canon,
        "scholarship_id": str(scholarship.id),
        "title": scholarship.title,
        "confidence": confidence,
        "chunks_indexed": len(chunks),
        "links_enqueued": links_enqueued,
    }

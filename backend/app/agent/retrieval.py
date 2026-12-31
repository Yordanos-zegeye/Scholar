from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import desc, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Scholarship, ScholarshipChunk, ScholarshipSource
from app.llm.ollama import ollama_client


async def hybrid_search_chunks(
    session: AsyncSession,
    query: str,
    scholarship_id: UUID | None = None,
    top_k: int = 8,
) -> list[dict[str, Any]]:
    """
    Hybrid retrieval combining:
      1. pgvector cosine similarity (bge-m3 1024-dim)
      2. PostgreSQL full-text search (tsvector / plainto_tsquery)
    Fused via Reciprocal Rank Fusion (RRF), boosting official sources.
    """
    if not query.strip():
        return []

    query_emb = (await ollama_client.embed([query]))[0]
    candidate_limit = max(top_k * 3, 20)

    # Vector search
    vec_dist = ScholarshipChunk.embedding.cosine_distance(query_emb).label("dist")
    vec_stmt = (
        select(
            ScholarshipChunk.id,
            ScholarshipChunk.scholarship_id,
            ScholarshipChunk.section_heading,
            ScholarshipChunk.chunk_text,
            Scholarship.title,
            Scholarship.official_url,
            Scholarship.application_url,
            Scholarship.authority_tier,
            Scholarship.last_verified_at,
            ScholarshipSource.url.label("source_url"),
            vec_dist,
        )
        .join(Scholarship, Scholarship.id == ScholarshipChunk.scholarship_id)
        .join(ScholarshipSource, ScholarshipSource.id == ScholarshipChunk.source_id)
        .where(ScholarshipChunk.embedding.isnot(None))
    )
    if scholarship_id is not None:
        vec_stmt = vec_stmt.where(ScholarshipChunk.scholarship_id == scholarship_id)
    vec_rows = (await session.execute(vec_stmt.order_by(vec_dist).limit(candidate_limit))).all()

    # Keyword FTS search
    ts_query = func.plainto_tsquery("english", query)
    rank = func.ts_rank_cd(ScholarshipChunk.tsv, ts_query).label("rank")
    fts_stmt = (
        select(
            ScholarshipChunk.id,
            ScholarshipChunk.scholarship_id,
            ScholarshipChunk.section_heading,
            ScholarshipChunk.chunk_text,
            Scholarship.title,
            Scholarship.official_url,
            Scholarship.application_url,
            Scholarship.authority_tier,
            Scholarship.last_verified_at,
            ScholarshipSource.url.label("source_url"),
            rank,
        )
        .join(Scholarship, Scholarship.id == ScholarshipChunk.scholarship_id)
        .join(ScholarshipSource, ScholarshipSource.id == ScholarshipChunk.source_id)
        .where(ScholarshipChunk.tsv.op("@@")(ts_query))
    )
    if scholarship_id is not None:
        fts_stmt = fts_stmt.where(ScholarshipChunk.scholarship_id == scholarship_id)
    fts_rows = (await session.execute(fts_stmt.order_by(desc(rank)).limit(candidate_limit))).all()

    # Reciprocal Rank Fusion (k=60) + small authority boost
    rrf_k = 60.0
    tier_boost = {"official_gov": 0.008, "university": 0.006, "foundation": 0.004, "aggregator": 0.0}
    scores: dict[str, float] = {}
    items: dict[str, dict[str, Any]] = {}

    def _register(row: Any, rank_idx: int) -> None:
        cid = str(row.id)
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank_idx + 1)
        if cid not in items:
            scores[cid] += tier_boost.get(row.authority_tier, 0.0)
            items[cid] = {
                "chunk_id": cid,
                "scholarship_id": str(row.scholarship_id),
                "title": row.title,
                "section": row.section_heading,
                "text": row.chunk_text,
                "source_url": row.source_url,
                "official_url": row.official_url,
                "application_url": row.application_url,
                "authority_tier": row.authority_tier,
                "last_verified_at": row.last_verified_at.isoformat() if row.last_verified_at else None,
            }

    for i, r in enumerate(vec_rows):
        _register(r, i)
    for i, r in enumerate(fts_rows):
        _register(r, i)

    ranked_ids = sorted(scores.keys(), key=lambda k: scores[k], reverse=True)[:top_k]
    out = []
    for cid in ranked_ids:
        entry = items[cid]
        entry["score"] = round(scores[cid], 5)
        out.append(entry)
    return out

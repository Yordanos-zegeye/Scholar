from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Scholarship(Base):
    __tablename__ = "scholarships"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(400), nullable=False, index=True)
    normalized_key: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(300), nullable=False, default="Unknown")
    authority_tier: Mapped[str] = mapped_column(
        String(40), nullable=False, default="aggregator", index=True
    )  # official_gov | university | foundation | aggregator

    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Geographic & eligibility filters (JSONB arrays of ISO codes or normalized tags)
    host_countries: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    eligible_nationalities: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    excluded_nationalities: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    all_nationalities_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    degree_levels: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    fields_of_study: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    all_fields_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    funding_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="unknown", index=True
    )  # full | tuition_only | partial | stipend_only | unknown
    funding_details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    requirements: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    deadline_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    deadline_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="tba"
    )  # fixed | rolling | varies_by_uni | closed | tba
    deadline_note: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    cycle_year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    application_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    official_url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="needs_review", index=True
    )  # open | upcoming | closed | needs_review

    # Programmatic quote verification + confidence
    field_evidence: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    needs_review_reasons: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)

    # Full-text search vector over title/provider/summary/fields
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)

    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    sources: Mapped[list[ScholarshipSource]] = relationship(
        back_populates="scholarship", cascade="all, delete-orphan"
    )
    chunks: Mapped[list[ScholarshipChunk]] = relationship(
        back_populates="scholarship", cascade="all, delete-orphan"
    )
    saved_entries: Mapped[list[SavedScholarship]] = relationship(
        back_populates="scholarship", cascade="all, delete-orphan"
    )


class ScholarshipSource(Base):
    __tablename__ = "scholarship_sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scholarship_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    authority_tier: Mapped[str] = mapped_column(String(40), nullable=False, default="aggregator")
    content_type: Mapped[str] = mapped_column(String(80), nullable=False, default="text/html")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    raw_markdown: Mapped[str] = mapped_column(Text, nullable=False, default="")
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    etag: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_modified: Mapped[str | None] = mapped_column(String(255), nullable=True)
    fetch_method: Mapped[str] = mapped_column(String(40), nullable=False, default="httpx")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    scholarship: Mapped[Scholarship] = relationship(back_populates="sources")


class ScholarshipChunk(Base):
    __tablename__ = "scholarship_chunks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scholarship_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    section_heading: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)
    embedding_model: Mapped[str] = mapped_column(String(100), nullable=False, default="bge-m3:latest")
    tsv: Mapped[Any] = mapped_column(TSVECTOR, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    scholarship: Mapped[Scholarship] = relationship(back_populates="chunks")

    __table_args__ = (
        Index("ix_scholarship_chunks_tsv", "tsv", postgresql_using="gin"),
    )


class CrawlSeed(Base):
    __tablename__ = "crawl_seeds"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    authority_tier: Mapped[str] = mapped_column(String(40), nullable=False, default="aggregator")
    country_hint: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class CrawlJob(Base):
    __tablename__ = "crawl_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    url: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    source: Mapped[str] = mapped_column(
        String(40), nullable=False, default="manual"
    )  # seed | searxng | manual | recrawl | link
    authority_tier: Mapped[str] = mapped_column(String(40), nullable=False, default="aggregator")
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    depth: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="pending", index=True
    )  # pending | running | done | skipped_unchanged | failed | blocked_manual_review
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    error_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    result_scholarship_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


DEFAULT_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class User(Base):
    """
    Lightweight user identity supporting zero-signup anonymous browser profiles now
    and seamless upgrade to email/OAuth accounts later (same UUID foreign keys).
    """
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    auth_type: Mapped[str] = mapped_column(String(32), nullable=False, default="anonymous")  # anonymous | email | oauth
    email: Mapped[str | None] = mapped_column(String(320), nullable=True, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="user")  # user | admin
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class UserProfile(Base):
    __tablename__ = "user_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
        default=DEFAULT_USER_ID,
    )
    nationalities: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    residence_country: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    current_degree: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    target_degrees: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    fields_of_study: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    gpa_4scale: Mapped[float | None] = mapped_column(Float, nullable=True)
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    work_experience_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    ielts_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    toefl_ibt_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duolingo_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    preferred_countries: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class SavedScholarship(Base):
    __tablename__ = "saved_scholarships"
    __table_args__ = (
        UniqueConstraint("user_id", "scholarship_id", name="uq_user_saved_scholarship"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        default=DEFAULT_USER_ID,
    )
    scholarship_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarships.id", ondelete="CASCADE"), nullable=False
    )
    stage: Mapped[str] = mapped_column(
        String(40), nullable=False, default="interested"
    )  # interested | preparing | applied | archived
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    scholarship: Mapped[Scholarship] = relationship(back_populates="saved_entries")


class CrawlerState(Base):
    __tablename__ = "crawler_state"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

from __future__ import annotations

import hmac
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import DEFAULT_USER_ID, User, UserProfile
from app.db.session import get_db

# Simple per-user sliding-window rate limiter (single-process desktop deployment).
# Upgrade to Redis if running multiple nodes when scaling later.
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def parse_user_uuid(raw_id: str | None) -> uuid.UUID:
    if not raw_id or not raw_id.strip():
        return DEFAULT_USER_ID
    try:
        return uuid.UUID(raw_id.strip())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid X-User-Id UUID format.") from exc


async def get_current_user(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    user_id_query: str | None = Query(default=None, alias="user_id"),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Resolve the current user from X-User-Id header (or ?user_id= for CSV downloads).
    Auto-provisions an anonymous user + empty profile row on first visit.
    """
    uid = parse_user_uuid(x_user_id or user_id_query)
    user = await db.get(User, uid)
    now = datetime.now(timezone.utc)
    if user is None:
        user = User(id=uid, auth_type="anonymous", role="user", created_at=now, last_seen_at=now)
        db.add(user)
        await db.flush()
        db.add(UserProfile(user_id=uid))
        await db.commit()
        await db.refresh(user)
        return user

    # Touch last_seen_at sparingly
    if (now - user.last_seen_at).total_seconds() > 300:
        user.last_seen_at = now
        await db.commit()
    return user


async def get_or_create_profile(db: AsyncSession, user_id: uuid.UUID) -> UserProfile:
    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


def require_admin(
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> None:
    """
    Protect crawler mutations when ADMIN_TOKEN is configured in .env.
    When ADMIN_TOKEN is empty (local dev), access is allowed.
    """
    expected = (get_settings().admin_token or "").strip()
    if not expected:
        return
    provided = (x_admin_token or "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=403,
            detail="Admin token required. Unlock Admin Mode in Crawler Ops with your X-Admin-Token.",
        )


def check_rate_limit(bucket: str, limit: int, window_seconds: int = 3600) -> bool:
    """Return True if allowed, False if over quota."""
    if limit <= 0:
        return True
    now = time.monotonic()
    cutoff = now - window_seconds
    dq = _rate_buckets[bucket]
    while dq and dq[0] < cutoff:
        dq.popleft()
    if len(dq) >= limit:
        return False
    dq.append(now)
    return True

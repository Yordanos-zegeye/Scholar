from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.guide import run_guide_stream
from app.api.auth import check_rate_limit, get_current_user
from app.config import get_settings
from app.db.models import User
from app.db.session import get_db

router = APIRouter(prefix="/api/agent", tags=["agent"])


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(default_factory=list)
    scholarship_id: UUID | None = None


@router.post("/chat")
async def agent_chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    limit = get_settings().chat_rate_limit_per_hour
    if not check_rate_limit(f"chat:{current_user.id}", limit, window_seconds=3600):
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit reached ({limit} AI messages/hour). Please try again shortly.",
        )

    msgs = [{"role": m.role, "content": m.content} for m in payload.messages]
    return StreamingResponse(
        run_guide_stream(
            session=db,
            messages=msgs,
            scholarship_id=payload.scholarship_id,
            user_id=current_user.id,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

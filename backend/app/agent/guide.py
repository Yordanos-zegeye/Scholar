from __future__ import annotations

import json
import logging
from typing import Any, AsyncGenerator
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.retrieval import hybrid_search_chunks
from app.agent.tools import AGENT_TOOLS, _profile_to_dict, _scholarship_to_dict, execute_tool
from app.db.models import DEFAULT_USER_ID, Scholarship, UserProfile
from app.eligibility.engine import evaluate_eligibility
from app.llm import provider as llm_provider
from app.llm.ollama import strip_thinking

logger = logging.getLogger(__name__)

_GUIDE_SYSTEM_PROMPT = """You are Scholar Guide, a strict, citation-grounded scholarship advisor.
Rules you MUST follow:
1. FIRST check the provided database context and tools (`search_scholarships`, `get_scholarship_details`, `check_my_eligibility`, `get_upcoming_deadlines`).
2. FALLBACK TO LIVE CRAWL when information is NOT in the indexed database:
   - If the requested scholarship/resource is missing from the DB, call `search_live_web(query)` to locate the **official base resource site** (preferring `official_gov`, `university`, and `foundation` results over aggregators).
   - Then immediately call `fetch_and_ingest_url(url)` on the best official URL so it gets crawled, verified, saved to PostgreSQL+pgvector, and read right now.
   - If the user asks about a missing detail on a program already in the DB, call `fetch_and_ingest_url(official_url, force=true)` to refresh it live.
   - If a site is blocked (`blocked_manual_review` / `robots.txt` / 403) or fails, state that honestly and link the official URL.
3. NEVER invent, estimate, or recall deadlines, GPA minimums, stipends, word limits, document lists, or URLs that are not present in tool outputs or retrieved source excerpts.
4. If a detail is still missing after checking the crawled official source, explicitly write: "Not specified in the crawled official sources as of [last_verified_at]" and link the official URL.
5. Always cite sources inline using markdown links: [Program Title](official_url) and include the application link when relevant.
6. Be precise, concise, structured (bullet points or compact tables), and directly answer the user's question.
"""


async def run_guide_stream(
    session: AsyncSession,
    messages: list[dict[str, str]],
    scholarship_id: UUID | None = None,
    user_id: UUID | None = None,
) -> AsyncGenerator[str, None]:
    """
    Streams SSE events:
      data: {"type": "sources", "sources": [...]}
      data: {"type": "tool", "name": "...", "summary": "..."}
      data: {"type": "token", "text": "..."}
      data: {"type": "done"}
    """
    user_question = ""
    for m in reversed(messages):
        if m.get("role") == "user":
            user_question = m.get("content", "")
            break

    # Pre-fetch grounded context (scoped to one scholarship when opened from its drawer)
    context_blocks: list[str] = []
    sources_meta: list[dict[str, Any]] = []

    uid = user_id or DEFAULT_USER_ID
    profile = (
        await session.execute(select(UserProfile).where(UserProfile.user_id == uid))
    ).scalar_one_or_none()
    profile_dict = _profile_to_dict(profile)
    if profile_dict and any(profile_dict.values()):
        context_blocks.append(f"USER PROFILE:\n{json.dumps(profile_dict, ensure_ascii=False)}")

    if scholarship_id is not None:
        s = await session.get(Scholarship, scholarship_id)
        if s:
            sd = _scholarship_to_dict(s)
            elig = evaluate_eligibility(sd, profile_dict).to_dict()
            context_blocks.append(
                f"SCOPED SCHOLARSHIP RECORD:\n{json.dumps(sd, ensure_ascii=False)}\n"
                f"ELIGIBILITY EVALUATION:\n{json.dumps(elig, ensure_ascii=False)}"
            )
            sources_meta.append(
                {
                    "title": s.title,
                    "url": s.official_url,
                    "application_url": s.application_url,
                    "last_verified_at": s.last_verified_at.isoformat() if s.last_verified_at else None,
                }
            )

    try:
        chunks = await hybrid_search_chunks(
            session,
            query=user_question,
            scholarship_id=scholarship_id,
            top_k=6,
        )
    except Exception as exc:
        logger.warning("Hybrid retrieval skipped due to error: %s", exc)
        chunks = []

    if chunks:
        formatted = []
        seen_urls = {x["url"] for x in sources_meta}
        for i, c in enumerate(chunks, start=1):
            formatted.append(
                f"[Excerpt {i} | {c['title']} | {c['source_url']} | verified: {c['last_verified_at']}]\n{c['text']}"
            )
            if c["source_url"] not in seen_urls:
                seen_urls.add(c["source_url"])
                sources_meta.append(
                    {
                        "title": c["title"],
                        "url": c["source_url"],
                        "application_url": c["application_url"],
                        "last_verified_at": c["last_verified_at"],
                    }
                )
        context_blocks.append("RETRIEVED SOURCE EXCERPTS:\n\n" + "\n\n".join(formatted))

    yield f"data: {json.dumps({'type': 'sources', 'sources': sources_meta})}\n\n"

    llm_messages: list[dict[str, Any]] = [
        {"role": "system", "content": _GUIDE_SYSTEM_PROMPT},
    ]
    if context_blocks:
        llm_messages.append(
            {
                "role": "system",
                "content": "VERIFIED CONTEXT FROM DATABASE:\n\n" + "\n\n".join(context_blocks),
            }
        )
    llm_messages.extend(messages[-8:])

    # Up to 4 tool-calling rounds so the agent can do:
    #   DB lookup -> search_live_web -> fetch_and_ingest_url -> grounded answer
    seen_source_urls = {x["url"] for x in sources_meta if x.get("url")}
    for _ in range(4):
        try:
            reply = await llm_provider.chat_with_tools(llm_messages, tools=AGENT_TOOLS)
        except Exception as exc:
            logger.exception("LLM tool turn failed: %s", exc)
            yield f"data: {json.dumps({'type': 'token', 'text': f'AI error ({llm_provider.active_provider()}): {exc}. Check Ollama or GEMINI_API_KEY.'})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
            return

        tool_calls = reply.get("tool_calls") or []
        if not tool_calls:
            # Already got a direct grounded answer; emit cleanly
            content = strip_thinking(reply.get("content") or "")
            if content:
                yield f"data: {json.dumps({'type': 'token', 'text': content})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
            return

        llm_messages.append(reply)
        for tc in tool_calls:
            fn = tc.get("function") or {}
            t_name = fn.get("name", "")
            t_args = fn.get("arguments") or {}
            if isinstance(t_args, str):
                try:
                    t_args = json.loads(t_args)
                except json.JSONDecodeError:
                    t_args = {}
            yield f"data: {json.dumps({'type': 'tool', 'name': t_name, 'args': t_args})}\n\n"
            try:
                tool_result = await execute_tool(session, t_name, t_args, user_id=uid)
            except Exception as exc:
                tool_result = {"error": str(exc)}

            # Surface freshly crawled official source in the UI's Verified Sources chips
            if t_name == "fetch_and_ingest_url" and isinstance(tool_result, dict) and tool_result.get("official_url"):
                new_url = tool_result["official_url"]
                if new_url not in seen_source_urls:
                    seen_source_urls.add(new_url)
                    sources_meta.append(
                        {
                            "title": tool_result.get("title") or new_url,
                            "url": new_url,
                            "application_url": tool_result.get("application_url") or new_url,
                            "last_verified_at": tool_result.get("last_verified_at"),
                        }
                    )
                    yield f"data: {json.dumps({'type': 'sources', 'sources': sources_meta})}\n\n"

            llm_messages.append(
                {
                    "role": "tool",
                    "name": t_name,
                    "content": json.dumps(tool_result, ensure_ascii=False, default=str)[:10000],
                }
            )

    # Final streaming grounded synthesis after tool calls
    async for token in llm_provider.chat_stream(llm_messages):
        yield f"data: {json.dumps({'type': 'token', 'text': token})}\n\n"
    yield f"data: {json.dumps({'type': 'done'})}\n\n"

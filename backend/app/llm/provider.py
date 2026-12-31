from __future__ import annotations

from typing import Any, AsyncGenerator

from app.config import get_settings
from app.llm.gemini import gemini_client
from app.llm.ollama import ollama_client


def active_provider() -> str:
    """Resolve effective provider: falls back to 'ollama' if gemini key isn't set."""
    cfg = get_settings()
    mode = (cfg.llm_provider or "ollama").strip().lower()
    if mode in ("gemini", "hybrid") and not gemini_client.configured:
        return "ollama"
    return mode if mode in ("ollama", "gemini", "hybrid") else "ollama"


def use_gemini_for_chat() -> bool:
    return active_provider() in ("gemini", "hybrid")


def use_gemini_for_extraction() -> bool:
    return active_provider() == "gemini"


def should_escalate_to_gemini(confidence: float) -> bool:
    cfg = get_settings()
    return active_provider() == "hybrid" and confidence < cfg.hybrid_escalate_confidence


async def extract_json(
    messages: list[dict[str, Any]],
    json_schema: dict[str, Any],
    force_gemini: bool = False,
) -> dict[str, Any]:
    if force_gemini or use_gemini_for_extraction():
        return await gemini_client.chat_json(messages=messages, json_schema=json_schema, temperature=0.0)
    return await ollama_client.chat_json(messages=messages, json_schema=json_schema, temperature=0.0)


async def chat_with_tools(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if use_gemini_for_chat():
        return await gemini_client.chat_with_tools(messages=messages, tools=tools)
    return await ollama_client.chat_with_tools(messages=messages, tools=tools)


async def chat_stream(
    messages: list[dict[str, Any]],
) -> AsyncGenerator[str, None]:
    if use_gemini_for_chat():
        async for tok in gemini_client.chat_stream(messages=messages):
            yield tok
        return
    async for tok in ollama_client.chat_stream(messages=messages):
        yield tok

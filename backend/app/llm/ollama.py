from __future__ import annotations

import json
import logging
import re
from typing import Any, AsyncGenerator

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def strip_thinking(text: str) -> str:
    return _THINK_RE.sub("", text or "").strip()


class OllamaClient:
    """Async client for local Ollama GPU inference (chat, JSON schema, tools, embeddings)."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def base_url(self) -> str:
        return self.settings.ollama_base_url.rstrip("/")

    async def health(self) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                models = [m["name"] for m in resp.json().get("models", [])]
                return {
                    "ok": True,
                    "base_url": self.base_url,
                    "models": models,
                    "extract_model": self.settings.ollama_extract_model,
                    "chat_model": self.settings.ollama_chat_model,
                    "embed_model": self.settings.ollama_embed_model,
                }
        except Exception as exc:
            return {"ok": False, "base_url": self.base_url, "error": str(exc)}

    async def embed(self, texts: list[str], model: str | None = None) -> list[list[float]]:
        if not texts:
            return []
        embed_model = model or self.settings.ollama_embed_model
        payload = {
            "model": embed_model,
            "input": texts,
            "keep_alive": self.settings.ollama_keep_alive,
        }
        async with httpx.AsyncClient(timeout=self.settings.ollama_timeout_seconds) as client:
            resp = await client.post(f"{self.base_url}/api/embed", json=payload)
            resp.raise_for_status()
            data = resp.json()
            embeddings = data.get("embeddings") or []
            if embeddings and len(embeddings[0]) != self.settings.embedding_dim:
                raise ValueError(
                    f"Embedding dim mismatch for {embed_model}: got {len(embeddings[0])}, "
                    f"expected {self.settings.embedding_dim}."
                )
            return embeddings

    async def chat_json(
        self,
        messages: list[dict[str, Any]],
        json_schema: dict[str, Any],
        model: str | None = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        """Structured JSON extraction using Ollama native schema enforcement."""
        target_model = model or self.settings.ollama_extract_model
        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "stream": False,
            "think": False,
            "format": json_schema,
            "keep_alive": self.settings.ollama_keep_alive,
            "options": {
                "temperature": temperature,
                "num_ctx": 8192,
            },
        }
        async with httpx.AsyncClient(timeout=self.settings.ollama_timeout_seconds) as client:
            resp = await client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            raw = resp.json().get("message", {}).get("content", "")
            cleaned = strip_thinking(raw)
            return json.loads(cleaned)

    async def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        """Non-streaming chat turn supporting native Ollama tool calling."""
        target_model = model or self.settings.ollama_chat_model
        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": self.settings.ollama_keep_alive,
            "options": {
                "temperature": temperature,
                "num_ctx": 12288,
            },
        }
        if tools:
            payload["tools"] = tools
        async with httpx.AsyncClient(timeout=self.settings.ollama_timeout_seconds) as client:
            resp = await client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            return resp.json().get("message", {})

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        temperature: float = 0.15,
    ) -> AsyncGenerator[str, None]:
        """Stream final grounded response tokens from Ollama."""
        target_model = model or self.settings.ollama_chat_model
        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "stream": True,
            "think": False,
            "keep_alive": self.settings.ollama_keep_alive,
            "options": {
                "temperature": temperature,
                "num_ctx": 12288,
            },
        }
        async with httpx.AsyncClient(timeout=self.settings.ollama_timeout_seconds) as client:
            async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    token = chunk.get("message", {}).get("content", "")
                    if token:
                        yield token


ollama_client = OllamaClient()

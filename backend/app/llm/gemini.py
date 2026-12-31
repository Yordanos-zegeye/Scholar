from __future__ import annotations

import json
import logging
from typing import Any, AsyncGenerator

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

_GEMINI_API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"


def _to_gemini_contents(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Convert OpenAI/Ollama-style chat messages to Gemini (system_instruction, contents)."""
    system_parts: list[str] = []
    contents: list[dict[str, Any]] = []

    for m in messages:
        role = m.get("role", "user")
        content = str(m.get("content") or "")
        if role == "system":
            if content:
                system_parts.append(content)
            continue
        if role == "tool":
            t_name = str(m.get("name") or "tool")
            try:
                parsed = json.loads(content) if content.startswith(("{", "[")) else {"result": content}
            except json.JSONDecodeError:
                parsed = {"result": content}
            contents.append(
                {
                    "role": "user",
                    "parts": [
                        {
                            "functionResponse": {
                                "name": t_name,
                                "response": parsed if isinstance(parsed, dict) else {"items": parsed},
                            }
                        }
                    ],
                }
            )
            continue

        if role == "assistant" and m.get("tool_calls"):
            parts: list[dict[str, Any]] = []
            if content:
                parts.append({"text": content})
            for tc in m["tool_calls"]:
                fn = tc.get("function") or {}
                fc_part: dict[str, Any] = {
                    "functionCall": {
                        "name": fn.get("name", ""),
                        "args": fn.get("arguments") or {},
                    }
                }
                if tc.get("thought_signature"):
                    fc_part["thoughtSignature"] = tc["thought_signature"]
                parts.append(fc_part)
            contents.append({"role": "model", "parts": parts})
            continue

        gemini_role = "model" if role == "assistant" else "user"
        contents.append({"role": gemini_role, "parts": [{"text": content}]})

    return "\n\n".join(system_parts), contents


def _clean_schema_for_gemini(schema: Any) -> Any:
    """Convert JSON Schema union types like ['boolean', 'null'] to Gemini nullable format."""
    if isinstance(schema, list):
        return [_clean_schema_for_gemini(x) for x in schema]
    if not isinstance(schema, dict):
        return schema

    out: dict[str, Any] = {}
    t = schema.get("type")
    if isinstance(t, list):
        non_null = [x for x in t if x != "null"]
        out["type"] = (non_null[0] if non_null else "string").upper()
        if "null" in t:
            out["nullable"] = True
    elif isinstance(t, str):
        out["type"] = t.upper()

    for k, v in schema.items():
        if k == "type":
            continue
        if k == "properties" and isinstance(v, dict):
            out["properties"] = {pk: _clean_schema_for_gemini(pv) for pk, pv in v.items()}
        elif k == "items":
            out["items"] = _clean_schema_for_gemini(v)
        elif k in ("enum", "required", "description", "nullable"):
            out[k] = v
    return out


def _to_gemini_tools(tools: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
    if not tools:
        return None
    decls = []
    for t in tools:
        fn = t.get("function") or {}
        if not fn.get("name"):
            continue
        params = _clean_schema_for_gemini(fn.get("parameters") or {"type": "object", "properties": {}})
        decls.append(
            {
                "name": fn["name"],
                "description": fn.get("description", ""),
                "parameters": params,
            }
        )
    return [{"functionDeclarations": decls}] if decls else None


class GeminiClient:
    """Lightweight async Gemini REST client (zero extra SDK dependencies)."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def configured(self) -> bool:
        return bool((self.settings.gemini_api_key or "").strip())

    def health(self) -> dict[str, Any]:
        return {
            "configured": self.configured,
            "extract_model": self.settings.gemini_extract_model,
            "chat_model": self.settings.gemini_chat_model,
        }

    async def chat_json(
        self,
        messages: list[dict[str, Any]],
        json_schema: dict[str, Any],
        model: str | None = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        if not self.configured:
            raise RuntimeError("GEMINI_API_KEY is not configured in .env")
        target = model or self.settings.gemini_extract_model
        system_text, contents = _to_gemini_contents(messages)
        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
                "responseSchema": _clean_schema_for_gemini(json_schema),
            },
        }
        if system_text:
            body["systemInstruction"] = {"parts": [{"text": system_text}]}

        url = f"{_GEMINI_API_ROOT}/{target}:generateContent"
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, params={"key": self.settings.gemini_api_key}, json=body)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)

    async def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        if not self.configured:
            raise RuntimeError("GEMINI_API_KEY is not configured in .env")
        target = model or self.settings.gemini_chat_model
        system_text, contents = _to_gemini_contents(messages)
        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": temperature},
        }
        if system_text:
            body["systemInstruction"] = {"parts": [{"text": system_text}]}
        g_tools = _to_gemini_tools(tools)
        if g_tools:
            body["tools"] = g_tools

        url = f"{_GEMINI_API_ROOT}/{target}:generateContent"
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, params={"key": self.settings.gemini_api_key}, json=body)
            resp.raise_for_status()
            data = resp.json()

        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text_parts = [p.get("text", "") for p in parts if "text" in p]
        tool_calls = []
        for p in parts:
            if "functionCall" in p:
                fc = p["functionCall"]
                tc_item: dict[str, Any] = {
                    "function": {
                        "name": fc.get("name", ""),
                        "arguments": fc.get("args") or {},
                    }
                }
                if p.get("thoughtSignature"):
                    tc_item["thought_signature"] = p["thoughtSignature"]
                tool_calls.append(tc_item)
        msg: dict[str, Any] = {"role": "assistant", "content": "\n".join(text_parts).strip()}
        if tool_calls:
            msg["tool_calls"] = tool_calls
        return msg

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        temperature: float = 0.15,
    ) -> AsyncGenerator[str, None]:
        if not self.configured:
            raise RuntimeError("GEMINI_API_KEY is not configured in .env")
        target = model or self.settings.gemini_chat_model
        system_text, contents = _to_gemini_contents(messages)
        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": temperature},
        }
        if system_text:
            body["systemInstruction"] = {"parts": [{"text": system_text}]}

        url = f"{_GEMINI_API_ROOT}/{target}:streamGenerateContent"
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                url,
                params={"key": self.settings.gemini_api_key, "alt": "sse"},
                json=body,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw:
                        continue
                    try:
                        chunk = json.loads(raw)
                        parts = chunk.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                        for p in parts:
                            if p.get("text"):
                                yield p["text"]
                    except (json.JSONDecodeError, IndexError, KeyError):
                        continue


gemini_client = GeminiClient()

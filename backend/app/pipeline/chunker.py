from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class TextChunk:
    chunk_index: int
    section_heading: str
    text: str


def chunk_markdown(
    markdown: str,
    max_chars: int = 1200,
    overlap_chars: int = 180,
) -> list[TextChunk]:
    """Heading-aware chunker preserving section titles for precise RAG citations."""
    raw = (markdown or "").strip()
    if not raw:
        return []

    sections = re.split(r"(?m)^(?=#{1,4}\s+)", raw)
    chunks: list[TextChunk] = []
    idx = 0

    for sec in sections:
        sec = sec.strip()
        if len(sec) < 20:
            continue
        lines = sec.splitlines()
        heading = ""
        if lines and lines[0].startswith("#"):
            heading = lines[0].lstrip("#").strip()[:280]
            body = "\n".join(lines[1:]).strip()
        else:
            body = sec

        if not body:
            continue

        if len(body) <= max_chars:
            prefix = f"[{heading}]\n" if heading else ""
            chunks.append(TextChunk(idx, heading, prefix + body))
            idx += 1
            continue

        start = 0
        while start < len(body):
            end = min(start + max_chars, len(body))
            if end < len(body):
                # Snap to paragraph or sentence boundary
                snap = max(body.rfind("\n", start, end), body.rfind(". ", start, end))
                if snap > start + max_chars // 2:
                    end = snap + 1
            piece = body[start:end].strip()
            if len(piece) >= 20:
                prefix = f"[{heading}]\n" if heading else ""
                chunks.append(TextChunk(idx, heading, prefix + piece))
                idx += 1
            if end >= len(body):
                break
            start = max(start + 1, end - overlap_chars)

    return chunks[:40]  # Cap per-page chunks to keep embedding fast & focused

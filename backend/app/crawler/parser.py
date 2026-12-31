from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import trafilatura

_PRIORITY_HEADING_KEYWORDS = (
    "eligib",
    "requir",
    "deadline",
    "apply",
    "application",
    "fund",
    "benefit",
    "stipend",
    "tuition",
    "award",
    "grant",
    "document",
    "criteria",
    "qualif",
    "who can",
    "date",
    "timeline",
    "language",
    "ielts",
    "toefl",
    "gpa",
    "age",
    "nationality",
    "countries",
    "country",
    "overview",
    "about",
    "degree",
    "field",
    "how to",
    "select",
)

_APPLY_LINK_RE = re.compile(
    r"(apply|application|portal|submit|register|how-to-apply|admission)", re.IGNORECASE
)


@dataclass
class ParsedPage:
    title: str
    markdown: str
    pruned_markdown: str
    content_hash: str
    apply_links: list[str] = field(default_factory=list)
    pdf_links: list[str] = field(default_factory=list)
    scholarship_links: list[str] = field(default_factory=list)


def content_hash(text: str) -> str:
    normalized = re.sub(r"\s+", " ", (text or "").strip())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def parse_html(html: str, base_url: str, max_pruned_chars: int = 12000) -> ParsedPage:
    soup = BeautifulSoup(html, "lxml")

    # Page title
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    if not title:
        h1 = soup.find("h1")
        if h1:
            title = h1.get_text(" ", strip=True)

    # Extract high-signal links before stripping chrome
    apply_links: list[str] = []
    pdf_links: list[str] = []
    scholarship_links: list[str] = []
    base_domain = urlparse(base_url).netloc.lower()
    seen: set[str] = set()

    for a in soup.find_all("a", href=True):
        raw_href = a["href"].strip()
        if not raw_href or raw_href.startswith(("#", "mailto:", "javascript:", "tel:")):
            continue
        abs_url = urljoin(base_url, raw_href)
        if abs_url in seen:
            continue
        seen.add(abs_url)
        link_text = a.get_text(" ", strip=True)
        parsed = urlparse(abs_url)
        if parsed.scheme not in ("http", "https"):
            continue
        if parsed.path.lower().endswith(".pdf"):
            if _APPLY_LINK_RE.search(abs_url + " " + link_text) or "scholar" in (abs_url + link_text).lower() or "call" in link_text.lower():
                pdf_links.append(abs_url)
        elif _APPLY_LINK_RE.search(link_text) or _APPLY_LINK_RE.search(parsed.path):
            apply_links.append(f"{link_text[:80] or 'Apply'} -> {abs_url}")
        if (
            parsed.netloc.lower() == base_domain
            and any(k in (parsed.path + " " + link_text).lower() for k in ("scholarship", "fellowship", "grant", "bursary", "award"))
            and len(scholarship_links) < 25
        ):
            scholarship_links.append(abs_url)

    # Primary clean text extraction via trafilatura
    extracted = trafilatura.extract(
        html,
        output_format="markdown",
        include_links=True,
        include_tables=True,
        include_comments=False,
        favor_recall=True,
    ) or ""

    if len(extracted.strip()) < 250:
        # Fallback: strip boilerplate tags and dump readable text
        for tag in soup(["script", "style", "noscript", "svg", "footer", "nav"]):
            tag.decompose()
        lines = [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]
        extracted = "\n".join(lines)

    pruned = prune_for_extraction(extracted, apply_links[:10], max_chars=max_pruned_chars)
    return ParsedPage(
        title=title[:350],
        markdown=extracted,
        pruned_markdown=pruned,
        content_hash=content_hash(extracted),
        apply_links=apply_links[:15],
        pdf_links=pdf_links[:5],
        scholarship_links=scholarship_links[:20],
    )


def parse_pdf_text(pdf_text: str, url: str, max_pruned_chars: int = 12000) -> ParsedPage:
    first_line = next((ln.strip("# ").strip() for ln in pdf_text.splitlines() if ln.strip()), "")
    title = first_line[:200] or urlparse(url).path.split("/")[-1]
    pruned = prune_for_extraction(pdf_text, [], max_chars=max_pruned_chars)
    return ParsedPage(
        title=title,
        markdown=pdf_text,
        pruned_markdown=pruned,
        content_hash=content_hash(pdf_text),
    )


def prune_for_extraction(markdown: str, apply_links: list[str], max_chars: int = 12000) -> str:
    """Keep high-signal sections (eligibility, deadlines, funding, requirements) for compact 4B context."""
    text = (markdown or "").strip()
    if not text:
        return ""

    # Append top candidate application links so the extractor can pick the exact URL
    links_block = ""
    if apply_links:
        links_block = "\n\n## Detected Application Links\n" + "\n".join(f"- {lnk}" for lnk in apply_links)

    if len(text) + len(links_block) <= max_chars:
        return text + links_block

    # Split by markdown headings and score each section
    sections = re.split(r"(?m)^(?=#{1,4}\s+)", text)
    scored: list[tuple[int, int, str]] = []
    for idx, sec in enumerate(sections):
        lower = sec[:400].lower()
        score = 0
        if idx == 0:
            score += 5  # intro/overview
        for kw in _PRIORITY_HEADING_KEYWORDS:
            if kw in lower:
                score += 2
        if re.search(r"\b202[5-9]\b", sec):
            score += 1
        scored.append((score, idx, sec.strip()))

    # Select top-scoring sections while capping any single giant section (especially intro filler)
    scored_sorted = sorted(scored, key=lambda x: (-x[0], x[1]))
    budget = max(400, max_chars - len(links_block) - 200)
    per_section_cap = max(800, budget // 2)
    selected: dict[int, str] = {}
    used = 0
    for _, idx, sec in scored_sorted:
        if used >= budget:
            break
        remaining = budget - used
        # Keep intro/overview compact so eligibility & deadline sections aren't starved
        cap = min(per_section_cap, remaining)
        if idx == 0 and len(scored) > 1:
            cap = min(cap, max(500, budget // 3))
        if len(sec) > cap:
            piece = sec[:cap].rstrip()
        else:
            piece = sec
        if len(piece) >= 15:
            selected[idx] = piece
            used += len(piece)

    ordered = [selected[idx] for _, idx, _ in sorted(scored, key=lambda x: x[1]) if idx in selected]
    combined = "\n\n".join(ordered)
    if len(combined) > max_chars - len(links_block):
        combined = combined[: max_chars - len(links_block)]
    return combined + links_block

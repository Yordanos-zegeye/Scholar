from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any


def _normalize(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[*_`#>\[\]()\"'“”‘’]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def quote_exists_in_source(quote: str, source_text: str, threshold: float = 0.78) -> bool:
    """
    Programmatically verify that an LLM-supplied quote actually exists in the crawled source.
    Uses exact normalized substring first, then sliding token-window fuzzy check.
    """
    norm_q = _normalize(quote)
    if len(norm_q) < 12:
        return False
    norm_src = _normalize(source_text)
    if not norm_src:
        return False
    if norm_q in norm_src:
        return True

    q_words = norm_q.split()
    src_words = norm_src.split()
    if len(q_words) < 4 or len(src_words) < len(q_words):
        return False

    # Check token overlap first as a fast prefilter
    q_set = set(q_words)
    win_len = len(q_words)
    best = 0.0
    step = max(1, win_len // 4)
    for start in range(0, len(src_words) - win_len + 1, step):
        window = src_words[start : start + win_len]
        overlap = len(q_set.intersection(window)) / len(q_set)
        if overlap < 0.6:
            continue
        ratio = SequenceMatcher(None, norm_q, " ".join(window)).ratio()
        if ratio > best:
            best = ratio
        if best >= threshold:
            return True
    return False


def verify_extraction_evidence(
    extracted: dict[str, Any],
    source_markdown: str,
    page_url: str,
) -> tuple[dict[str, Any], float, list[str]]:
    """
    Returns (field_evidence_map, confidence_score_0_to_1, needs_review_reasons).
    Designed to keep 4B-model extraction honest and auditable.
    """
    quotes = extracted.get("evidence_quotes") or {}
    evidence: dict[str, Any] = {}
    reasons: list[str] = []

    checks_total = 0
    checks_passed = 0

    for field_name in ("deadline", "eligibility", "funding", "requirements", "application_url"):
        q = str(quotes.get(field_name) or "").strip()
        if not q:
            evidence[field_name] = {"quote": "", "verified_in_source": False}
            if field_name in ("deadline", "eligibility", "funding"):
                reasons.append(f"No verbatim source quote provided for '{field_name}'.")
            continue

        checks_total += 1
        verified = False
        if field_name == "application_url":
            verified = (q in source_markdown) or (q.rstrip("/") == page_url.rstrip("/")) or quote_exists_in_source(q, source_markdown)
        else:
            verified = quote_exists_in_source(q, source_markdown)

        evidence[field_name] = {"quote": q[:500], "verified_in_source": verified}
        if verified:
            checks_passed += 1
        else:
            reasons.append(f"Quote for '{field_name}' could not be verified verbatim in source.")

    # Completeness score combined with quote verification score
    completeness_hits = 0
    completeness_fields = [
        bool(extracted.get("title")),
        bool(extracted.get("host_countries")),
        bool(extracted.get("degree_levels")),
        extracted.get("funding_type") not in (None, "", "unknown"),
        bool(extracted.get("deadline_date")) or extracted.get("deadline_type") in ("rolling", "varies_by_uni"),
        bool(extracted.get("all_nationalities_eligible")) or bool(extracted.get("eligible_nationalities")),
    ]
    completeness_hits = sum(1 for x in completeness_fields if x)
    completeness_score = completeness_hits / len(completeness_fields)

    quote_score = (checks_passed / checks_total) if checks_total > 0 else 0.0
    confidence = round(0.55 * quote_score + 0.45 * completeness_score, 3)

    if not extracted.get("title"):
        reasons.append("Missing scholarship title.")
    if not extracted.get("host_countries"):
        reasons.append("Host country could not be determined.")
    if confidence < 0.55:
        reasons.append(f"Low extraction confidence ({confidence:.2f}).")

    return evidence, confidence, reasons

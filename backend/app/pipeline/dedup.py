from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

AUTHORITY_RANK = {
    "official_gov": 4,
    "university": 3,
    "foundation": 2,
    "aggregator": 1,
}

_STRIP_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
}


def canonicalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = re.sub(r"/{2,}", "/", parsed.path).rstrip("/") or "/"
    qs = [(k, v) for k, v in parse_qsl(parsed.query) if k.lower() not in _STRIP_PARAMS]
    query = urlencode(sorted(qs))
    return urlunparse((scheme, netloc, path, "", query, ""))


def normalized_key(title: str, provider: str = "", cycle_year: int | None = None) -> str:
    base = f"{provider} {title}".lower()
    base = re.sub(r"[^a-z0-9\s]", " ", base)
    base = re.sub(r"\b(scholarship|scholarships|program|programme|fellowship|grant|the|of|for|in|and)\b", " ", base)
    base = re.sub(r"\s+", "-", base.strip())[:450]
    if cycle_year:
        base = f"{base}-{cycle_year}"
    return base or "unknown"


def authority_score(tier: str) -> int:
    return AUTHORITY_RANK.get((tier or "aggregator").lower(), 1)

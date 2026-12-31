from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from urllib.parse import urlparse

import fitz  # PyMuPDF
import httpx

from app.config import get_settings
from app.crawler.robots import RobotsCache

logger = logging.getLogger(__name__)

_BLOCK_SIGNATURES = (
    "cf-browser-verification",
    "challenge-platform",
    "verify you are human",
    "checking your browser before accessing",
    "attention required! | cloudflare",
    "g-recaptcha",
    "hcaptcha",
    "access denied",
)


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: str  # ok | unchanged | blocked | disallowed | failed
    http_status: int | None = None
    content_type: str = "text/html"
    html: str = ""
    pdf_text: str = ""
    etag: str | None = None
    last_modified: str | None = None
    fetch_method: str = "httpx"
    error: str = ""
    discovered_pdf_urls: list[str] = field(default_factory=list)


def _looks_blocked(http_status: int | None, body: str) -> bool:
    if http_status in (401, 403, 429, 503):
        lower = body[:4000].lower()
        if any(sig in lower for sig in _BLOCK_SIGNATURES):
            return True
        if http_status == 403 and len(body) < 15000:
            return True
    lower = body[:8000].lower()
    if any(sig in lower for sig in ("cf-browser-verification", "challenge-platform", "verify you are human")):
        return True
    return False


def _extract_pdf_text(pdf_bytes: bytes, max_pages: int = 25) -> str:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        parts = []
        for idx, page in enumerate(doc):
            if idx >= max_pages:
                break
            text = page.get_text("text").strip()
            if text:
                parts.append(f"## Page {idx + 1}\n{text}")
        return "\n\n".join(parts)
    finally:
        doc.close()


class PoliteFetcher:
    """Async HTTP fetcher with robots.txt, per-domain rate limit, PDF parsing, and Playwright fallback."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.robots = RobotsCache(self.settings.user_agent)
        self._domain_last_hit: dict[str, float] = {}
        self._domain_locks: dict[str, asyncio.Lock] = {}

    async def _rate_limit(self, url: str) -> None:
        domain = urlparse(url).netloc.lower()
        lock = self._domain_locks.setdefault(domain, asyncio.Lock())
        async with lock:
            last = self._domain_last_hit.get(domain, 0.0)
            elapsed = time.monotonic() - last
            delay = self.settings.per_domain_delay_seconds - elapsed
            if delay > 0:
                await asyncio.sleep(delay)
            self._domain_last_hit[domain] = time.monotonic()

    async def fetch(
        self,
        url: str,
        etag: str | None = None,
        last_modified: str | None = None,
        allow_playwright: bool = True,
    ) -> FetchResult:
        if not await self.robots.can_fetch(url):
            return FetchResult(
                url=url,
                final_url=url,
                status="disallowed",
                error="Disallowed by robots.txt — skipped politely.",
            )

        await self._rate_limit(url)
        headers = {"User-Agent": self.settings.user_agent, "Accept-Language": "en-US,en;q=0.9"}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified

        try:
            async with httpx.AsyncClient(
                timeout=self.settings.request_timeout_seconds,
                follow_redirects=True,
                headers=headers,
            ) as client:
                resp = await client.get(url)
                final_url = str(resp.url)
                ct = (resp.headers.get("content-type") or "text/html").split(";")[0].strip().lower()

                if resp.status_code == 304:
                    return FetchResult(
                        url=url,
                        final_url=final_url,
                        status="unchanged",
                        http_status=304,
                        etag=etag,
                        last_modified=last_modified,
                    )

                if "pdf" in ct or final_url.lower().endswith(".pdf"):
                    if resp.status_code != 200:
                        return FetchResult(
                            url=url,
                            final_url=final_url,
                            status="blocked" if resp.status_code in (401, 403, 429) else "failed",
                            http_status=resp.status_code,
                            content_type=ct,
                            error=f"HTTP {resp.status_code} fetching PDF.",
                        )
                    pdf_text = await asyncio.to_thread(_extract_pdf_text, resp.content)
                    return FetchResult(
                        url=url,
                        final_url=final_url,
                        status="ok",
                        http_status=resp.status_code,
                        content_type="application/pdf",
                        pdf_text=pdf_text,
                        etag=resp.headers.get("etag"),
                        last_modified=resp.headers.get("last-modified"),
                        fetch_method="httpx_pdf",
                    )

                body = resp.text or ""
                if _looks_blocked(resp.status_code, body):
                    return FetchResult(
                        url=url,
                        final_url=final_url,
                        status="blocked",
                        http_status=resp.status_code,
                        content_type=ct,
                        error=f"Blocked / anti-bot challenge detected (HTTP {resp.status_code}) — marked for manual review.",
                    )

                if resp.status_code >= 400:
                    return FetchResult(
                        url=url,
                        final_url=final_url,
                        status="failed",
                        http_status=resp.status_code,
                        content_type=ct,
                        error=f"HTTP {resp.status_code}",
                    )

                # If HTML looks like a JS-rendered shell, try Playwright fallback
                if allow_playwright and self._needs_js_render(body):
                    pw_result = await self._fetch_playwright(final_url)
                    if pw_result.status == "ok":
                        return pw_result
                    if pw_result.status == "blocked":
                        return pw_result

                return FetchResult(
                    url=url,
                    final_url=final_url,
                    status="ok",
                    http_status=resp.status_code,
                    content_type=ct,
                    html=body,
                    etag=resp.headers.get("etag"),
                    last_modified=resp.headers.get("last-modified"),
                    fetch_method="httpx",
                )
        except Exception as exc:
            logger.warning("HTTP fetch error for %s: %s", url, exc)
            return FetchResult(url=url, final_url=url, status="failed", error=str(exc))

    def _needs_js_render(self, html: str) -> bool:
        stripped = html.strip()
        if len(stripped) < 1200:
            return True
        lower = stripped.lower()
        spa_markers = ('id="__next"', 'id="root"', 'id="app"', "enable javascript")
        text_estimate = len(lower.split("</"))
        return any(m in lower for m in spa_markers) and text_estimate < 30

    async def _fetch_playwright(self, url: str) -> FetchResult:
        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                try:
                    context = await browser.new_context(user_agent=self.settings.user_agent)
                    page = await context.new_page()
                    resp = await page.goto(
                        url,
                        wait_until="networkidle",
                        timeout=int(self.settings.request_timeout_seconds * 1000),
                    )
                    html = await page.content()
                    final_url = page.url
                    status_code = resp.status if resp else 200
                    if _looks_blocked(status_code, html):
                        return FetchResult(
                            url=url,
                            final_url=final_url,
                            status="blocked",
                            http_status=status_code,
                            fetch_method="playwright",
                            error="Anti-bot challenge detected in rendered page — marked for manual review.",
                        )
                    return FetchResult(
                        url=url,
                        final_url=final_url,
                        status="ok",
                        http_status=status_code,
                        html=html,
                        fetch_method="playwright",
                    )
                finally:
                    await browser.close()
        except Exception as exc:
            logger.debug("Playwright fallback failed for %s: %s", url, exc)
            return FetchResult(url=url, final_url=url, status="failed", fetch_method="playwright", error=str(exc))

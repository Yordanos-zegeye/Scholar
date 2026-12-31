from __future__ import annotations

import logging
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

logger = logging.getLogger(__name__)


class RobotsCache:
    """Polite robots.txt cache with TTL."""

    def __init__(self, user_agent: str, ttl_seconds: float = 3600.0) -> None:
        self.user_agent = user_agent
        self.ttl_seconds = ttl_seconds
        self._cache: dict[str, tuple[float, RobotFileParser | None]] = {}

    async def can_fetch(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False
        origin = f"{parsed.scheme}://{parsed.netloc}"
        now = time.monotonic()

        cached = self._cache.get(origin)
        if cached and (now - cached[0]) < self.ttl_seconds:
            parser = cached[1]
            return True if parser is None else parser.can_fetch(self.user_agent, url)

        robots_url = f"{origin}/robots.txt"
        parser: RobotFileParser | None = None
        try:
            async with httpx.AsyncClient(
                timeout=8.0,
                follow_redirects=True,
                headers={"User-Agent": self.user_agent},
            ) as client:
                resp = await client.get(robots_url)
                if resp.status_code == 200 and resp.text:
                    rp = RobotFileParser()
                    rp.parse(resp.text.splitlines())
                    parser = rp
        except Exception as exc:
            logger.debug("robots.txt fetch failed for %s: %s", origin, exc)

        self._cache[origin] = (now, parser)
        return True if parser is None else parser.can_fetch(self.user_agent, url)

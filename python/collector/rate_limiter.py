"""Simple async rate limiter + FloodWait helper."""

from __future__ import annotations

import asyncio
import logging
import time

logger = logging.getLogger("CRATOR-TG")


class RateLimiter:
    """Enforce a minimum delay between API calls."""

    def __init__(self, wait_seconds: float = 1.0):
        self.wait_seconds = max(0.0, float(wait_seconds))
        self._lock = asyncio.Lock()
        self._last_call = 0.0

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_call
            if elapsed < self.wait_seconds:
                delay = self.wait_seconds - elapsed
                await asyncio.sleep(delay)
            self._last_call = time.monotonic()

    async def handle_flood(self, seconds: int) -> None:
        """Sleep for Telegram FloodWait (+ small buffer)."""
        sleep_for = int(seconds) + 1
        logger.warning("CRATOR-TG rate limit — FloodWait %ss", sleep_for)
        await asyncio.sleep(sleep_for)

"""Async per-provider rate limiter to guard TradingView and public endpoints."""

from __future__ import annotations

import asyncio
import time


class AsyncRateLimiter:
    """Enforces a minimum interval between requests per provider bucket."""

    def __init__(self, min_interval: float = 0.15) -> None:
        self.min_interval = max(0.0, float(min_interval))
        self._locks: dict[str, asyncio.Lock] = {}
        self._last_call: dict[str, float] = {}

    async def acquire(self, bucket: str = "default") -> None:
        """Wait if necessary so successive requests in the same bucket respect min_interval."""
        if self.min_interval <= 0:
            return
        lock = self._locks.setdefault(bucket, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            last = self._last_call.get(bucket)
            if last is not None:
                elapsed = now - last
                if elapsed < self.min_interval:
                    await asyncio.sleep(self.min_interval - elapsed)
            self._last_call[bucket] = time.monotonic()

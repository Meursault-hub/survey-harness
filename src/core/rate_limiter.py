"""Global token bucket shared by every role's Intern-S2 calls, so N concurrent
Researcher/Writer sub-agents never collectively exceed the 30 rpm account limit.
See 设计框架.md §3.3 / §8.
"""
from __future__ import annotations

import asyncio
import time


class AsyncTokenBucket:
    def __init__(self, capacity: int = 25, refill_per_minute: int = 25) -> None:
        self.capacity = capacity
        self.refill_per_minute = refill_per_minute
        self._tokens = float(capacity)
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Blocks until one token is available. Called once per Intern-S2 request,
        never for Sciverse/MinerU calls (those have their own independent limits)."""
        rate_per_second = self.refill_per_minute / 60.0
        while True:
            async with self._lock:
                now = time.monotonic()
                elapsed = now - self._last_refill
                if elapsed > 0:
                    self._tokens = min(self.capacity, self._tokens + elapsed * rate_per_second)
                    self._last_refill = now
                if self._tokens >= 1:
                    self._tokens -= 1
                    return
                deficit = 1 - self._tokens
            # Sleep outside the lock so other waiters can re-check/refill concurrently
            # instead of all queuing behind one sleeping coroutine.
            await asyncio.sleep(max(deficit / rate_per_second, 0.01))

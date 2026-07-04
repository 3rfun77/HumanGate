from __future__ import annotations

import math
import time
from collections import defaultdict, deque
from collections.abc import Callable

from humangate_core.domain.enums import RateLimitAlgorithm
from humangate_core.rate_limits.types import RateLimitDecision


class InMemoryRateLimitBackend:
    """Development-only rate limit backend."""

    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self.clock = clock or time.time
        self._windows: dict[str, tuple[int, int]] = {}
        self._logs: dict[str, deque[float]] = defaultdict(deque)
        self._buckets: dict[str, tuple[float, float]] = {}

    async def check_and_consume(
        self,
        *,
        key: str,
        limit: int,
        window_seconds: int,
        algorithm: str,
        burst_size: int | None = None,
    ) -> RateLimitDecision:
        algorithm_value = algorithm.value if hasattr(algorithm, "value") else str(algorithm)
        if algorithm_value == RateLimitAlgorithm.sliding_window_log.value:
            return self._sliding_window_log(key, limit, window_seconds)
        if algorithm_value == RateLimitAlgorithm.token_bucket.value:
            return self._token_bucket(key, limit, window_seconds, burst_size)
        if algorithm_value == RateLimitAlgorithm.leaky_bucket.value:
            return self._token_bucket(key, limit, window_seconds, burst_size or limit)
        return self._fixed_window(key, limit, window_seconds)

    def _fixed_window(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        now = self.clock()
        window_id = int(now // window_seconds)
        stored_window_id, count = self._windows.get(key, (window_id, 0))
        if stored_window_id != window_id:
            stored_window_id = window_id
            count = 0
        count += 1
        self._windows[key] = (stored_window_id, count)
        allowed = count <= limit
        retry_after = None if allowed else int((window_id + 1) * window_seconds - now) + 1
        return RateLimitDecision(
            allowed=allowed,
            key=key,
            limit=limit,
            remaining=max(limit - count, 0),
            retry_after_seconds=retry_after,
        )

    def _sliding_window_log(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        now = self.clock()
        events = self._logs[key]
        cutoff = now - window_seconds
        while events and events[0] <= cutoff:
            events.popleft()
        allowed = len(events) < limit
        retry_after = None
        if allowed:
            events.append(now)
        elif events:
            retry_after = math.ceil(events[0] + window_seconds - now)
        return RateLimitDecision(
            allowed=allowed,
            key=key,
            limit=limit,
            remaining=max(limit - len(events), 0),
            retry_after_seconds=retry_after,
        )

    def _token_bucket(
        self,
        key: str,
        limit: int,
        window_seconds: int,
        burst_size: int | None,
    ) -> RateLimitDecision:
        now = self.clock()
        capacity = float(burst_size or limit)
        refill_rate = float(limit) / float(window_seconds)
        tokens, last_seen = self._buckets.get(key, (capacity, now))
        tokens = min(capacity, tokens + ((now - last_seen) * refill_rate))
        allowed = tokens >= 1
        if allowed:
            tokens -= 1
            retry_after = None
        else:
            retry_after = math.ceil((1 - tokens) / refill_rate)
        self._buckets[key] = (tokens, now)
        return RateLimitDecision(
            allowed=allowed,
            key=key,
            limit=limit,
            remaining=max(int(tokens), 0),
            retry_after_seconds=retry_after,
        )

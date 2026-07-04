from __future__ import annotations

from humangate_core.domain.enums import RateLimitAlgorithm
from humangate_core.rate_limits.types import RateLimitDecision


class RedisRateLimitBackend:
    """Production rate limit backend.

    The implementation intentionally uses basic Redis primitives so it can work
    with redis-py compatible async clients. A Lua implementation can replace
    this later for stricter atomic token bucket semantics.
    """

    def __init__(self, redis_client) -> None:
        self.redis = redis_client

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
        if algorithm_value == RateLimitAlgorithm.token_bucket.value:
            limit = burst_size or limit
        count = await self.redis.incr(key)
        if count == 1:
            await self.redis.expire(key, window_seconds)
        ttl = await self.redis.ttl(key)
        allowed = count <= limit
        return RateLimitDecision(
            allowed=allowed,
            key=key,
            limit=limit,
            remaining=max(limit - int(count), 0),
            retry_after_seconds=None if allowed else max(int(ttl), 1),
        )

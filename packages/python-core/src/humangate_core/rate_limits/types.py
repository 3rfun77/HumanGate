from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RateLimitDecision:
    allowed: bool
    key: str
    limit: int
    remaining: int
    retry_after_seconds: int | None = None
    rule_id: str | None = None
    rule_name: str | None = None


class RateLimitBackend:
    async def check_and_consume(
        self,
        *,
        key: str,
        limit: int,
        window_seconds: int,
        algorithm: str,
        burst_size: int | None = None,
    ) -> RateLimitDecision:
        raise NotImplementedError

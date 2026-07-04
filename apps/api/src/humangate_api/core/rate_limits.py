from humangate_core.rate_limits.backends.memory import InMemoryRateLimitBackend
from humangate_core.rate_limits.types import RateLimitBackend

_backend = InMemoryRateLimitBackend()


def get_rate_limit_backend() -> RateLimitBackend:
    return _backend

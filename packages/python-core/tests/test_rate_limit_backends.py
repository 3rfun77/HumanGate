import unittest

from humangate_core.rate_limits.backends.memory import InMemoryRateLimitBackend


class MutableClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class InMemoryRateLimitBackendTests(unittest.IsolatedAsyncioTestCase):
    async def test_fixed_window_blocks_after_limit(self) -> None:
        clock = MutableClock()
        backend = InMemoryRateLimitBackend(clock=clock)

        first = await backend.check_and_consume(
            key="k",
            limit=2,
            window_seconds=60,
            algorithm="fixed_window",
        )
        second = await backend.check_and_consume(
            key="k",
            limit=2,
            window_seconds=60,
            algorithm="fixed_window",
        )
        third = await backend.check_and_consume(
            key="k",
            limit=2,
            window_seconds=60,
            algorithm="fixed_window",
        )

        self.assertTrue(first.allowed)
        self.assertTrue(second.allowed)
        self.assertFalse(third.allowed)
        self.assertGreaterEqual(third.retry_after_seconds or 0, 1)

    async def test_sliding_window_log_expires_old_events(self) -> None:
        clock = MutableClock()
        backend = InMemoryRateLimitBackend(clock=clock)

        first = await backend.check_and_consume(
            key="k",
            limit=1,
            window_seconds=10,
            algorithm="sliding_window_log",
        )
        blocked = await backend.check_and_consume(
            key="k",
            limit=1,
            window_seconds=10,
            algorithm="sliding_window_log",
        )
        clock.now = 11
        allowed_again = await backend.check_and_consume(
            key="k",
            limit=1,
            window_seconds=10,
            algorithm="sliding_window_log",
        )

        self.assertTrue(first.allowed)
        self.assertFalse(blocked.allowed)
        self.assertTrue(allowed_again.allowed)

    async def test_token_bucket_refills(self) -> None:
        clock = MutableClock()
        backend = InMemoryRateLimitBackend(clock=clock)

        first = await backend.check_and_consume(
            key="k",
            limit=1,
            window_seconds=10,
            algorithm="token_bucket",
            burst_size=1,
        )
        blocked = await backend.check_and_consume(
            key="k",
            limit=1,
            window_seconds=10,
            algorithm="token_bucket",
            burst_size=1,
        )
        clock.now = 10
        allowed_again = await backend.check_and_consume(
            key="k",
            limit=1,
            window_seconds=10,
            algorithm="token_bucket",
            burst_size=1,
        )

        self.assertTrue(first.allowed)
        self.assertFalse(blocked.allowed)
        self.assertTrue(allowed_again.allowed)


if __name__ == "__main__":
    unittest.main()

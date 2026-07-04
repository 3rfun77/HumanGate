from types import SimpleNamespace
import unittest

from humangate_core.services.analytics import AnalyticsService


class AnalyticsSecurityClassificationTests(unittest.TestCase):
    def test_replay_is_high_severity(self) -> None:
        attempt = SimpleNamespace(
            error_codes=["duplicate_token"],
            replay_detected=False,
            rate_limited=False,
            bypassed=False,
        )

        event_type, severity = AnalyticsService.classify_security_attempt(attempt)

        self.assertEqual(event_type, "token_replay")
        self.assertEqual(severity, "high")

    def test_rate_limit_is_medium_severity(self) -> None:
        attempt = SimpleNamespace(
            error_codes=[],
            replay_detected=False,
            rate_limited=True,
            bypassed=False,
        )

        event_type, severity = AnalyticsService.classify_security_attempt(attempt)

        self.assertEqual(event_type, "rate_limited")
        self.assertEqual(severity, "medium")


if __name__ == "__main__":
    unittest.main()

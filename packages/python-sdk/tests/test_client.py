import json
import unittest
from unittest.mock import MagicMock, patch

from humangate import CaptchaClient


class CaptchaClientTests(unittest.TestCase):
    def test_verify_parses_success_response(self) -> None:
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {
                "success": True,
                "score": 0.9,
                "action": "login",
                "domain": "example.com",
                "challenge_type": "math",
                "error_codes": [],
                "metadata": {},
            }
        ).encode("utf-8")

        with patch("humangate.client.urlopen", return_value=response):
            client = CaptchaClient(secret_key="secret_xxx", api_base_url="https://captcha.example.com")
            result = client.verify(
                response_token="token",
                expected_action="login",
                domain="example.com",
            )

        self.assertTrue(result.success)
        self.assertEqual(result.action, "login")
        self.assertEqual(result.domain, "example.com")


if __name__ == "__main__":
    unittest.main()

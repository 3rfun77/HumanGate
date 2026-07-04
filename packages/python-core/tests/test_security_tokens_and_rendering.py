import time
import unittest

from humangate_core.domain.enums import Difficulty
from humangate_core.rendering.generators import MathChallengeGenerator, TextImageChallengeGenerator
from humangate_core.security.tokens import TokenDecodeError, decode_token, sign_token


class SignedTokenTests(unittest.TestCase):
    def test_sign_and_decode_token(self) -> None:
        payload = {"sub": "project-1", "iat": int(time.time())}
        token = sign_token(payload, "secret")

        self.assertEqual(decode_token(token, "secret"), payload)

    def test_decode_rejects_wrong_secret(self) -> None:
        token = sign_token({"sub": "project-1"}, "secret")

        with self.assertRaises(TokenDecodeError):
            decode_token(token, "wrong")


class RenderingTests(unittest.TestCase):
    def test_math_generator_returns_prompt_and_answer(self) -> None:
        rendered = MathChallengeGenerator().create(Difficulty.easy)

        self.assertEqual(rendered.public_payload["kind"], "math")
        self.assertTrue(rendered.private_answer.lstrip("-").isdigit())

    def test_text_image_generator_returns_inline_svg(self) -> None:
        rendered = TextImageChallengeGenerator().create(Difficulty.medium)

        self.assertEqual(rendered.public_payload["kind"], "text_image")
        self.assertIn("<svg", rendered.public_payload["svg"])
        self.assertGreaterEqual(len(rendered.private_answer), 5)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets


class KeyService:
    """Site key generation and secret key verification.

    Secret keys are high-entropy random values. The database stores a salted
    PBKDF2 digest so leaked database rows are not usable as API credentials.
    """

    _hash_algorithm = "pbkdf2_sha256"
    _iterations = 200_000

    def generate_site_key(self) -> str:
        return f"site_{secrets.token_urlsafe(32)}"

    def generate_secret_key(self) -> str:
        return f"secret_{secrets.token_urlsafe(48)}"

    def hash_secret_key(self, secret_key: str) -> str:
        salt = secrets.token_urlsafe(24)
        digest = self._digest(secret_key=secret_key, salt=salt, iterations=self._iterations)
        return f"{self._hash_algorithm}${self._iterations}${salt}${digest}"

    def verify_secret_key(self, secret_key: str, secret_key_hash: str) -> bool:
        try:
            algorithm, iterations_raw, salt, expected_digest = secret_key_hash.split("$", 3)
            iterations = int(iterations_raw)
        except ValueError:
            return False

        if algorithm != self._hash_algorithm:
            return False

        actual_digest = self._digest(secret_key=secret_key, salt=salt, iterations=iterations)
        return hmac.compare_digest(actual_digest, expected_digest)

    def rotate_secret_key(self) -> tuple[str, str]:
        secret_key = self.generate_secret_key()
        return secret_key, self.hash_secret_key(secret_key)

    def _digest(self, *, secret_key: str, salt: str, iterations: int) -> str:
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            secret_key.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        )
        return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")

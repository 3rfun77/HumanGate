from __future__ import annotations

import hashlib
import hmac
import secrets

PASSWORD_HASH_ALGORITHM = "pbkdf2_sha256"
DEFAULT_PASSWORD_HASH_ITERATIONS = 210_000


def hash_password(password: str, *, iterations: int = DEFAULT_PASSWORD_HASH_ITERATIONS) -> str:
    salt = secrets.token_hex(16)
    digest = _password_digest(password=password, salt=salt, iterations=iterations)
    return f"{PASSWORD_HASH_ALGORITHM}${iterations}${salt}${digest}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iterations_raw, salt, expected_digest = password_hash.split("$", 3)
        iterations = int(iterations_raw)
    except ValueError:
        return False

    if algorithm != PASSWORD_HASH_ALGORITHM:
        return False

    actual_digest = _password_digest(password=password, salt=salt, iterations=iterations)
    return hmac.compare_digest(actual_digest, expected_digest)


def _password_digest(*, password: str, salt: str, iterations: int) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()

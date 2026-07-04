from __future__ import annotations

import hashlib
import hmac


def hash_sensitive_value(value: str, salt: str) -> str:
    digest = hmac.new(salt.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()
    return digest


def constant_time_equals(left: str, right: str) -> bool:
    return hmac.compare_digest(left, right)

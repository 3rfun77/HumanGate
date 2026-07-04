from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
from dataclasses import dataclass


@dataclass
class TokenDecodeError(Exception):
    code: str
    message: str

    def __post_init__(self) -> None:
        Exception.__init__(self, self.message)


def sign_token(payload: dict[str, object], secret: str) -> str:
    header = {"alg": "HS256", "typ": "HGT"}
    header_part = _b64encode(_json_bytes(header))
    payload_part = _b64encode(_json_bytes(payload))
    signing_input = f"{header_part}.{payload_part}".encode("ascii")
    signature = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_part}.{payload_part}.{_b64encode(signature)}"


def decode_token(token: str, secret: str) -> dict[str, object]:
    try:
        header_part, payload_part, signature_part = token.split(".", 2)
    except ValueError as exc:
        raise TokenDecodeError("invalid_token", "Token must have three parts.") from exc

    signing_input = f"{header_part}.{payload_part}".encode("ascii")
    expected = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    actual = _b64decode(signature_part)
    if not hmac.compare_digest(actual, expected):
        raise TokenDecodeError("invalid_token", "Token signature is invalid.")

    header = _json_loads(_b64decode(header_part))
    if header.get("alg") != "HS256" or header.get("typ") != "HGT":
        raise TokenDecodeError("invalid_token", "Token header is invalid.")
    payload = _json_loads(_b64decode(payload_part))
    if not isinstance(payload, dict):
        raise TokenDecodeError("invalid_token", "Token payload is invalid.")
    return payload


def token_fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _json_bytes(value: dict[str, object]) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _json_loads(value: bytes) -> object:
    try:
        return json.loads(value.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TokenDecodeError("invalid_token", "Token JSON is invalid.") from exc


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    try:
        return base64.urlsafe_b64decode(f"{value}{padding}")
    except (ValueError, binascii.Error) as exc:
        raise TokenDecodeError("invalid_token", "Token base64 is invalid.") from exc
